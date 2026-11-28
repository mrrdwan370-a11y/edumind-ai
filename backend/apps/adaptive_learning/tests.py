from datetime import timedelta

import pytest
from django.utils import timezone

from apps.adaptive_learning import engine
from apps.adaptive_learning.models import LearningRecommendation, RevisionSchedule
from apps.adaptive_learning.scheduler import sm2_update
from apps.assessments.models import Question, Quiz
from apps.courses.models import Course, Enrollment, Subject, Topic, TopicPrerequisite
from apps.knowledge_engine.services import record_answer

pytestmark = pytest.mark.django_db


def test_sm2_progression():
    i, e, r, lapsed = sm2_update(1, 2.5, 0, 1.0)
    assert (i, r, lapsed) == (1.0, 1, False)
    i, e, r, _ = sm2_update(i, e, r, 1.0)
    assert i == 3.0 and r == 2
    i2, e2, r2, _ = sm2_update(i, e, r, 1.0)
    assert i2 > 6 and e2 > e
    i3, e3, r3, lapsed = sm2_update(i2, e2, r2, 0.2)
    assert (i3, r3, lapsed) == (1.0, 0, True) and e3 < e2
    # worse recall => shorter next interval than perfect recall
    assert sm2_update(10, 2.5, 3, 0.75)[0] <= sm2_update(10, 2.5, 3, 1.0)[0] * 1.01


@pytest.fixture
def world(teacher, student, univ):
    s = Subject.objects.create(name="Math")
    a = Topic.objects.create(subject=s, name="Arithmetic", order=1)
    b = Topic.objects.create(subject=s, name="Fractions", order=2)
    c = Topic.objects.create(subject=s, name="Algebra", order=3)
    TopicPrerequisite.objects.create(topic=b, prerequisite=a)
    TopicPrerequisite.objects.create(topic=c, prerequisite=b)
    course = Course.objects.create(title="M", teacher=teacher, university=univ, is_published=True)
    course.subjects.add(s)
    Enrollment.objects.create(student=student, course=course)
    qz = Quiz.objects.create(title="q", created_by=teacher, course=course, is_published=True)
    qs = {t.name: Question.objects.create(quiz=qz, topic=t, qtype="mcq", prompt=f"{t.name}?", options=["a", "b"], correct_answer="a") for t in (a, b, c)}
    return dict(a=a, b=b, c=c, qs=qs, s=s)


def test_new_student_plan_starts_at_root(auth, student, world):
    r = auth(student).get("/api/adaptive/today/")
    assert r.status_code == 200
    items = r.data["items"]
    assert items[0]["topic_name"] == "Arithmetic" and items[0]["kind"] == "study_next"
    # Fractions / Algebra are locked behind prerequisites so are not offered as 'study next'
    assert all(not (i["kind"] == "study_next" and i["topic_name"] != "Arithmetic") for i in items)


def test_weak_prerequisite_is_recommended_first(student, world):
    for _ in range(4):
        record_answer(student, world["qs"]["Arithmetic"], 1.0)
    for _ in range(3):
        record_answer(student, world["qs"]["Fractions"], 0.0)  # struggling
    cands = engine.build_candidates(student)
    top = cands[0]
    assert top["topic"].name in ("Fractions",) and top["kind"] == "practice"
    assert "mastery" in top["reason"] and top["evidence"]["attempts"] == 3
    path = {p["name"]: p for p in engine.learning_path(student)}
    assert path["Arithmetic"]["status"] == "done" and path["Algebra"]["status"] == "locked" and path["Fractions"]["status"] == "next"


def test_failed_prereq_triggers_prerequisite_item(student, world):
    for _ in range(3):
        record_answer(student, world["qs"]["Arithmetic"], 0.0)
    for _ in range(3):
        record_answer(student, world["qs"]["Fractions"], 0.0)
    top = engine.build_candidates(student)[0]
    assert top["kind"] in ("prerequisite", "practice") and top["topic"].name == "Arithmetic"


def test_revision_due_and_review_adapts(student, world):
    t0 = timezone.now() - timedelta(days=10)
    record_answer(student, world["qs"]["Arithmetic"], 1.0, now=t0)
    sch = RevisionSchedule.objects.get(student=student)
    assert sch.repetitions == 1 and sch.due_at < timezone.now()
    cands = engine.build_candidates(student)
    rev = [c for c in cands if c["kind"] == "revise"]
    assert rev and rev[0]["evidence"]["estimated_retention"] < rev[0]["evidence"]["p_known"]
    # a failed review is a lapse; interval resets
    record_answer(student, world["qs"]["Arithmetic"], 0.0)
    sch.refresh_from_db()
    assert sch.lapses == 1 and sch.repetitions == 0 and sch.retention_before_last == 0.0
    # a second answer in the same sitting does not inflate repetitions
    record_answer(student, world["qs"]["Arithmetic"], 1.0)
    sch.refresh_from_db()
    assert sch.repetitions == 0


def test_same_session_answers_count_once(student, world):
    for _ in range(5):
        record_answer(student, world["qs"]["Arithmetic"], 1.0)
    assert RevisionSchedule.objects.get(student=student).repetitions == 1


def test_plan_persists_and_status(auth, student, world):
    c = auth(student)
    r = c.get("/api/adaptive/today/").data
    rid = r["items"][0]["id"]
    assert c.post(f"/api/adaptive/recommendations/{rid}/status/", {"status": "done"}, format="json").status_code == 200
    again = c.get("/api/adaptive/today/").data
    assert next(i for i in again["items"] if i["id"] == rid)["status"] == "done"
    assert c.post(f"/api/adaptive/recommendations/{rid}/status/", {"status": "zzz"}, format="json").status_code == 400


def test_pro_gating(auth, student, world):
    c = auth(student)
    assert c.get("/api/adaptive/learning-path/").status_code == 402
    from apps.subscriptions.models import Plan, Subscription
    Subscription.objects.create(user=student, plan=Plan.objects.get(code="pro"))
    assert c.get("/api/adaptive/learning-path/").status_code == 200
    assert c.get("/api/adaptive/today/").data["limited_plan"] is False


def test_narrate_requires_ai(auth, student, world, settings):
    settings.AI_PROVIDER, settings.GEMINI_API_KEY = "gemini", ""
    assert auth(student).post("/api/adaptive/narrate/", {}, format="json").status_code == 503


def test_notifications_task(auth, student, world):
    from apps.adaptive_learning.tasks import notify_due_revisions
    record_answer(student, world["qs"]["Arithmetic"], 1.0, now=timezone.now() - timedelta(days=5))
    assert notify_due_revisions() == 1 and notify_due_revisions() == 0
    c = auth(student)
    assert c.get("/api/notifications/unread_count/").data["count"] == 1
    n = c.get("/api/notifications/").data["results"][0]
    assert c.post(f"/api/notifications/{n['id']}/read/").data["read_at"]
