from datetime import timedelta

import pytest
from django.utils import timezone

from apps.assessments.models import Question, Quiz
from apps.courses.models import Subject, Topic
from apps.knowledge_engine import bkt
from apps.knowledge_engine.models import StudentKnowledgeState, StudentMistake
from apps.knowledge_engine.services import record_answer

pytestmark = pytest.mark.django_db


def test_bkt_math_known_values():
    # p=0.5 slip=0.1 guess=0.2 correct: .5*.9/(.5*.9+.5*.2)=.45/.55
    assert bkt.posterior(0.5, 1, 0.1, 0.2) == pytest.approx(0.45 / 0.55)
    # wrong: .5*.1/(.5*.1+.5*.8)=.05/.45
    assert bkt.posterior(0.5, 0, 0.1, 0.2) == pytest.approx(0.05 / 0.45)
    # transit adds on top
    assert bkt.update(0.5, 1, 0.1, 0.2, 0.15) == pytest.approx(0.45 / 0.55 + (1 - 0.45 / 0.55) * 0.15)


def test_bkt_monotonic_and_bounded():
    p = 0.2
    for _ in range(10):
        n = bkt.update(p, 1, 0.1, 0.25, 0.15)
        assert n > p and n < 1
        p = n
    assert p > 0.95
    for _ in range(10):
        p = bkt.update(p, 0, 0.1, 0.25, 0.15)
    assert 0 < p < 0.95
    assert bkt.update(0.4, 0.5, 0.1, 0.2, 0.1) > bkt.update(0.4, 0, 0.1, 0.2, 0.1)
    assert bkt.update(0.4, 0.5, 0.1, 0.2, 0.1) < bkt.update(0.4, 1, 0.1, 0.2, 0.1)


def test_retention_decays():
    assert bkt.retention(0.9, 0, 5) == 0.9
    assert bkt.retention(0.9, 10, 5) < bkt.retention(0.9, 2, 5)
    assert bkt.retention(0.9, 10, 50) > bkt.retention(0.9, 10, 5)


def test_levels_need_evidence():
    assert bkt.mastery_level(0.99, 2) == "unrated"
    assert bkt.mastery_level(0.99, 5) == "mastered"
    assert bkt.mastery_level(0.1, 5) == "struggling"


@pytest.fixture
def question(db, teacher):
    s = Subject.objects.create(name="M")
    t = Topic.objects.create(subject=s, name="Fractions")
    qz = Quiz.objects.create(title="q", created_by=teacher, topic=t)
    return Question.objects.create(quiz=qz, topic=t, qtype="mcq", prompt="1/2+1/2?", options=["1", "2", "3", "4"], correct_answer="1")


def test_record_answer_updates_state_and_mistakes(student, question):
    st = record_answer(student, question, 0.0, response_time_ms=3000, confidence=5, response_text="2")
    assert st.attempts == 1 and st.correct == 0 and st.p_known < 0.2
    assert StudentMistake.objects.get(student=student).occurrences == 1
    record_answer(student, question, 0.0, response_text="3")
    assert StudentMistake.objects.get(student=student).occurrences == 2
    st = record_answer(student, question, 1.0, response_time_ms=2000, confidence=4)
    assert st.attempts == 3 and st.correct == 1 and st.avg_response_ms == 2500 and st.avg_confidence == 4.5
    assert StudentMistake.objects.get(student=student).resolved


def test_question_without_topic_no_state(student, question):
    question.topic = None
    question.save()
    assert record_answer(student, question, 1.0) is None
    assert StudentKnowledgeState.objects.count() == 0


def test_profile_isolated_and_explains(auth, student, student2, question):
    now = timezone.now()
    for _ in range(3):
        record_answer(student, question, 1.0, now=now)
    r = auth(student).get("/api/knowledge/profile/")
    assert r.status_code == 200
    subj = r.data["subjects"][0]
    t = subj["topics"][0]
    assert t["measured"]["attempts"] == 3 and t["estimated"]["level"] in ("proficient", "mastered", "developing")
    assert "method" in r.data and subj["coverage"] == 1.0
    assert auth(student2).get("/api/knowledge/profile/").data["subjects"] == []
    assert auth(student2).get(f"/api/knowledge/topics/{question.topic_id}/").data["estimated"] is None
    assert auth(student2).post("/api/knowledge/mistakes/1/resolve/").status_code == 404


def test_teacher_cannot_use_student_profile(auth, teacher):
    assert auth(teacher).get("/api/knowledge/profile/").status_code == 403
