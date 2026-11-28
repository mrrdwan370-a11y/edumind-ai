from django.utils import timezone
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import IsStudent
from apps.courses.models import Subject

from . import bkt
from .models import StudentKnowledgeState, StudentMistake
from .services import METHOD_DESCRIPTION, topic_summary


def student_profile_data(student, now=None):
    """Knowledge profile: per subject coverage-aware mastery plus per topic evidence."""
    now = now or timezone.now()
    states = list(StudentKnowledgeState.objects.filter(student=student).select_related("topic__subject"))
    by_subject = {}
    for s in states:
        by_subject.setdefault(s.topic.subject_id, []).append(s)
    subjects = []
    for subj in Subject.objects.filter(pk__in=by_subject.keys()).prefetch_related("topics"):
        sts = by_subject[subj.id]
        total = subj.topics.count()
        rated = [s for s in sts if s.attempts >= 3]
        subjects.append({
            "subject": subj.id, "name": subj.name,
            "topics_total": total, "topics_practiced": len(sts), "topics_rated": len(rated),
            "coverage": round(len(sts) / total, 3) if total else None,
            "mean_p_known_practiced": round(sum(s.p_known for s in sts) / len(sts), 4),
            "mastered_topics": sum(1 for s in sts if bkt.mastery_level(s.p_known, s.attempts) == "mastered"),
            "note": "Estimate over practiced topics only; unpracticed topics are not counted.",
            "topics": [topic_summary(s, now) for s in sorted(sts, key=lambda x: x.p_known)],
        })
    return {"generated_at": now, "subjects": subjects,
            "unresolved_mistakes": StudentMistake.objects.filter(student=student, resolved=False).count(),
            "method": METHOD_DESCRIPTION}


class KnowledgeProfileView(APIView):
    permission_classes = [IsStudent]

    def get(self, request):
        return Response(student_profile_data(request.user))


class TopicKnowledgeView(APIView):
    permission_classes = [IsStudent]

    def get(self, request, topic_id):
        try:
            st = StudentKnowledgeState.objects.select_related("topic").get(student=request.user, topic_id=topic_id)
        except StudentKnowledgeState.DoesNotExist:
            return Response({"topic": topic_id, "measured": {"attempts": 0}, "estimated": None,
                             "detail": "No evidence yet for this topic."})
        return Response(topic_summary(st))


class MethodView(APIView):
    def get(self, request):
        return Response(METHOD_DESCRIPTION)


class MistakeSerializerMixin:
    @staticmethod
    def ser(m):
        q = m.question
        return {"id": m.id, "topic": m.topic_id, "topic_name": m.topic.name if m.topic else None, "question_id": q.id,
                "prompt": q.prompt, "your_last_response": m.last_response, "correct_answer": q.correct_answer,
                "explanation": q.explanation, "occurrences": m.occurrences, "resolved": m.resolved,
                "analysis": m.analysis, "last_seen_at": m.last_seen_at}


class MistakeListView(MistakeSerializerMixin, generics.GenericAPIView):
    permission_classes = [IsStudent]
    queryset = StudentMistake.objects.none()

    def get(self, request):
        qs = StudentMistake.objects.filter(student=request.user).select_related("question", "topic").order_by("-last_seen_at")
        if request.query_params.get("resolved") in ("0", "1"):
            qs = qs.filter(resolved=request.query_params["resolved"] == "1")
        if request.query_params.get("topic"):
            qs = qs.filter(topic_id=request.query_params["topic"])
        return Response([self.ser(m) for m in qs[:200]])


class MistakeResolveView(APIView):
    permission_classes = [IsStudent]

    def post(self, request, pk):
        n = StudentMistake.objects.filter(student=request.user, pk=pk).update(resolved=True)
        if not n:
            return Response(status=status.HTTP_404_NOT_FOUND)
        return Response({"detail": "Marked resolved."})
