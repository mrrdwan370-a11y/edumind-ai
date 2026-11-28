import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.assessments.models import Question, Quiz
from apps.courses.models import Course, Enrollment, Subject, Topic
from apps.knowledge_engine.services import record_answer

pytestmark = pytest.mark.django_db


def make_conv(c):
    return c.post("/api/tutor/conversations/", {"title": "t"}, format="json").data["id"]


def test_not_configured_message_and_nothing_saved(auth, student, settings):
    settings.GEMINI_API_KEY = ""
    settings.AI_PROVIDER = "gemini"
    c = auth(student)
    st = c.get("/api/ai/status/").data
    assert st["configured"] is False and "GEMINI_API_KEY" in st["message"]
    cid = make_conv(c)
    r = c.post(f"/api/tutor/conversations/{cid}/messages/", {"content": "hi"}, format="json")
    assert r.status_code == 503 and "GEMINI_API_KEY" in str(r.data)
    assert c.get(f"/api/tutor/conversations/{cid}/").data["messages"] == []  # no fake answer


def test_tutor_uses_profile_and_materials(auth, student, teacher, univ, fake_ai):
    s = Subject.objects.create(name="Bio")
    t = Topic.objects.create(subject=s, name="Photosynthesis")
    q = Question.objects.create(quiz=Quiz.objects.create(title="q", created_by=teacher, topic=t), topic=t, qtype="mcq",
                                prompt="Where does the Calvin cycle occur?", options=["a", "b"], correct_answer="a")
    record_answer(student, q, 0.0, response_text="b")
    course = Course.objects.create(title="Bio", teacher=teacher, university=univ, is_published=True)
    Enrollment.objects.create(student=student, course=course)
    auth(teacher).post("/api/documents/", {"file": SimpleUploadedFile("b.txt", b"The Calvin cycle occurs in the stroma of the chloroplast where carbon dioxide is fixed."),
                                           "course": course.id}, format="multipart")
    c = auth(student)
    cid = make_conv(c)
    r = c.post(f"/api/tutor/conversations/{cid}/messages/", {"content": "Where does the Calvin cycle happen?"}, format="json")
    assert r.status_code == 201 and r.data["citations"][0]["source"] == "course_material"
    system = fake_ai.calls[-1]["system"]
    assert "Photosynthesis" in system and "stroma" in system and "0/1 correct measured" in system
    detail = c.get(f"/api/tutor/conversations/{cid}/").data
    assert [m["role"] for m in detail["messages"]] == ["user", "assistant"]
    assert c.get("/api/ai/status/").data["usage"]["ai_messages"]["used"] == 1


def test_conversation_isolation(auth, student, student2, fake_ai):
    cid = make_conv(auth(student))
    assert auth(student2).get(f"/api/tutor/conversations/{cid}/").status_code == 404
    assert auth(student2).post(f"/api/tutor/conversations/{cid}/messages/", {"content": "x"}, format="json").status_code == 404


def test_free_plan_message_limit(auth, student, fake_ai):
    c = auth(student)
    cid = make_conv(c)
    from apps.ai_tutor.models import AIUsageLog
    AIUsageLog.objects.bulk_create([AIUsageLog(user=student, feature="tutor", provider="fake") for _ in range(30)])
    r = c.post(f"/api/tutor/conversations/{cid}/messages/", {"content": "q"}, format="json")
    assert r.status_code == 402 and "limit" in str(r.data).lower()
