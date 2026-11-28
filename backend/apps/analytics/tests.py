from datetime import timedelta

import pytest
from django.utils import timezone

from apps.accounts.models import Role
from apps.assessments.models import Answer, Question, Quiz, QuizAttempt
from apps.courses.models import Course, Enrollment, Subject, Topic
from apps.knowledge_engine.services import record_answer
from apps.subscriptions.models import Plan, Subscription
from conftest import make_user

pytestmark = pytest.mark.django_db


@pytest.fixture
def world(teacher, student, student2, univ):
    s = Subject.objects.create(name="Math")
    t = Topic.objects.create(subject=s, name="Fractions")
    course = Course.objects.create(title="M", teacher=teacher, university=univ, is_published=True)
    course.subjects.add(s)
    for st in (student, student2):
        Enrollment.objects.create(student=st, course=course)
    qz = Quiz.objects.create(title="q", created_by=teacher, course=course, is_published=True, topic=t)
    q = Question.objects.create(quiz=qz, topic=t, qtype="tf", prompt="p", correct_answer="true")
    return dict(t=t, q=q, course=course, quiz=qz)


def answer(student, w, score, when=None):
    att = QuizAttempt.objects.create(student=student, quiz=w["quiz"])
    a = Answer.objects.create(attempt=att, question=w["q"], response="x", score=score, is_correct=score >= 0.7)
    if when:
        Answer.objects.filter(pk=a.pk).update(answered_at=when)
    record_answer(student, w["q"], score, now=when)


def test_student_progress_basic_and_locked_advanced(auth, student, world):
    for sc in (1, 1, 0):
        answer(student, world, sc)
    r = auth(student).get("/api/analytics/student/progress/").data
    assert r["overall"]["answers_graded"] == 3 and r["overall"]["accuracy"] == pytest.approx(0.667, abs=1e-3)
    assert r["advanced"]["locked"] is True and len(r["weekly_activity"]) == 8
    assert sum(w["answers"] for w in r["weekly_activity"]) == 3


def test_advanced_and_improvement_needs_evidence(auth, student, world):
    Subscription.objects.create(user=student, plan=Plan.objects.get(code="pro"))
    now = timezone.now()
    for i in range(6):
        answer(student, world, 0.0, now - timedelta(days=20 + i))
    r = auth(student).get("/api/analytics/student/progress/").data["advanced"]
    assert r["locked"] is False and r["improvement"]["rate"] is None  # no recent data yet
    for i in range(6):
        answer(student, world, 1.0, now - timedelta(days=i))
    r = auth(student).get("/api/analytics/student/progress/").data["advanced"]
    assert r["improvement"]["rate"] == pytest.approx(1.0)
    assert r["topic_performance"][0]["attempts"] == 12


def test_teacher_course_analytics_and_isolation(auth, teacher, student, student2, world, univ):
    for _ in range(6):
        answer(student, world, 0.0)
        answer(student2, world, 1.0)
    d = auth(teacher).get(f"/api/analytics/courses/{world['course'].id}/").data
    risk = {s["email"]: s["at_risk"] for s in d["students"]}
    assert risk[student.email] is True and risk[student2.email] is False
    assert d["students"][0]["email"] == student.email  # at-risk first
    assert d["weak_topics"][0]["topic_name"] == "Fractions"
    other = make_user("t9@x.com", Role.TEACHER, university=univ)
    assert auth(other).get(f"/api/analytics/courses/{world['course'].id}/").status_code == 404
    assert auth(student).get(f"/api/analytics/courses/{world['course'].id}/").status_code == 403
    assert auth(teacher).get(f"/api/analytics/courses/{world['course'].id}/students/{student.id}/").status_code == 200
    stranger = make_user("s9@x.com", Role.STUDENT, university=univ)
    assert auth(teacher).get(f"/api/analytics/courses/{world['course'].id}/students/{stranger.id}/").status_code == 404


def test_university_dashboard_gated_and_scoped(auth, uadmin, student, world, univ):
    c = auth(uadmin)
    assert c.get("/api/analytics/university/").status_code == 402
    Subscription.objects.create(university=univ, plan=Plan.objects.get(code="university"))
    r = c.get("/api/analytics/university/").data
    assert r["totals"]["students"] == 2 and r["totals"]["courses"] == 1
    assert c.get("/api/analytics/university/report.csv").status_code == 200
    assert auth(student).get("/api/analytics/university/").status_code == 403


def test_platform_admin_views(auth, sadmin, student, teacher):
    c = auth(sadmin)
    r = c.get("/api/analytics/platform/").data
    assert r["users"]["by_role"]["student"] == 1
    assert c.get("/api/admin/ai-usage/").status_code == 200
    assert c.get("/api/admin/audit-logs/").status_code == 200
    assert c.post("/api/admin/settings/", {"key": "maintenance", "value": {"on": False}}, format="json").status_code == 201
    for u in (student, teacher):
        assert auth(u).get("/api/analytics/platform/").status_code == 403
        assert auth(u).get("/api/admin/settings/").status_code == 403
