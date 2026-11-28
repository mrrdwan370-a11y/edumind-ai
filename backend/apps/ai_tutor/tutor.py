"""Personal AI tutor: builds a profile-aware, source-grounded prompt."""
from apps.documents.access import tutor_chunk_scopes
from apps.documents.processing import search_chunks
from apps.knowledge_engine import bkt
from apps.knowledge_engine.models import StudentKnowledgeState, StudentMistake

from . import gateway
from .models import AIMessage

SYSTEM_TEMPLATE = """You are EduMind, a patient private tutor for one student.

Teaching rules:
- Explain step by step, in plain language, using examples that fit the student's level.
- Prefer hints and guiding questions over giving final answers to practice or homework problems. Reveal the full answer only if the student has tried, or explicitly asks after a hint.
- Check for misunderstandings: if the student's message shows a misconception, name it kindly and correct it.
- End with one short follow-up question that checks understanding.
- Use the course material excerpts below when relevant and cite them as [1], [2]. Course material has priority over your general knowledge. If the excerpts do not cover the question, say so, then answer from general knowledge and mark it as such.
- Never invent citations, quotes or page numbers. Never claim to know the student's grades beyond the profile below.

Student profile (measured = from their answers, estimated = model output):
{profile}

{materials}"""


def knowledge_context(student):
    lines = []
    prof = getattr(student, "student_profile", None)
    if prof:
        if prof.grade_level:
            lines.append(f"- Level: {prof.grade_level}")
        if prof.preferred_style != "unspecified":
            lines.append(f"- Preferred learning style: {prof.preferred_style}")
        if prof.goals:
            lines.append(f"- Goals: {prof.goals[:200]}")
    states = list(StudentKnowledgeState.objects.filter(student=student, attempts__gt=0).select_related("topic__subject"))
    if not states:
        lines.append("- No quiz evidence yet. Do not assume a knowledge level; ask what they already know.")
    else:
        states.sort(key=lambda s: s.p_known)
        for label, group in (("Weakest topics", states[:4]), ("Strongest topics", states[-3:][::-1])):
            desc = ", ".join(
                f"{s.topic.name} ({s.correct}/{s.attempts} correct measured; estimated mastery {s.p_known:.0%}"
                f"{'' if s.attempts >= 3 else ', low evidence'})" for s in group)
            lines.append(f"- {label}: {desc}")
    mistakes = StudentMistake.objects.filter(student=student, resolved=False).select_related("topic", "question").order_by("-last_seen_at")[:4]
    for m in mistakes:
        lines.append(f"- Repeated/unresolved mistake in {m.topic.name if m.topic else 'unknown topic'}: "
                     f"'{m.question.prompt[:100]}' (seen {m.occurrences}x)")
    return "\n".join(lines)


def retrieve(student, query, course=None):
    course_chunks, personal = tutor_chunk_scopes(student, course)
    cres, cmethod = search_chunks(student, query, course_chunks, k=4)
    pres, _ = search_chunks(student, query, personal, k=2)
    out = [("course_material", s, c) for s, c in cres] + [("personal_upload", s, c) for s, c in pres]
    return out[:5]


def build_materials(sources):
    if not sources:
        return "Course material excerpts: none found for this question."
    parts = ["Course material excerpts (cite by number):"]
    for i, (kind, _, c) in enumerate(sources, 1):
        tag = "approved course material" if kind == "course_material" else "student's own upload"
        parts.append(f"[{i}] ({tag}: {c.document.title}{f', page {c.page}' if c.page else ''})\n{c.content[:1200]}")
    return "\n\n".join(parts)


def citations_for(sources):
    return [{"n": i, "document": c.document_id, "title": c.document.title, "page": c.page, "chunk": c.index,
             "source": kind, "snippet": c.content[:240]} for i, (kind, _, c) in enumerate(sources, 1)]


def reply(student, conversation, user_text):
    """Generate and persist the tutor reply. Raises AINotConfigured/AIProviderError before saving anything."""
    sources = retrieve(student, user_text, conversation.course)
    system = SYSTEM_TEMPLATE.format(profile=knowledge_context(student), materials=build_materials(sources))
    history = list(conversation.messages.order_by("-created_at", "-id")[:10])[::-1]
    msgs = [{"role": m.role, "content": m.content} for m in history] + [{"role": "user", "content": user_text}]
    res = gateway.chat(student, "tutor", msgs, system=system, temperature=0.5, max_tokens=1200)
    AIMessage.objects.create(conversation=conversation, role="user", content=user_text)
    return AIMessage.objects.create(conversation=conversation, role="assistant", content=res.text,
                                    citations=citations_for(sources), provider=gateway.get_provider().name, model=res.model)
