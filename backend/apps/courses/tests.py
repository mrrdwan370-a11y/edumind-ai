import pytest

from apps.courses.models import Course, Subject, Topic, TopicPrerequisite

pytestmark = pytest.mark.django_db


def test_teacher_course_crud_and_visibility(auth, teacher, student, student2):
    c = auth(teacher)
    s = Subject.objects.create(name="Math")
    r = c.post("/api/courses/", {"title": "Algebra", "subject_ids": [s.id], "is_published": True}, format="json")
    assert r.status_code == 201 and r.data["teacher"] == teacher.id
    cid = r.data["id"]
    # same-university published course is visible, can enroll
    assert auth(student).get(f"/api/courses/{cid}/").status_code == 200
    assert auth(student).post(f"/api/courses/{cid}/enroll/").status_code == 201
    assert auth(student).post(f"/api/courses/{cid}/enroll/").status_code == 200  # idempotent
    assert len(auth(student).get("/api/enrollments/").data["results"]) == 1
    assert len(auth(student2).get("/api/enrollments/").data["results"]) == 0
    # student cannot edit
    assert auth(student).patch(f"/api/courses/{cid}/", {"title": "x"}, format="json").status_code == 403
    # teacher sees roster
    assert len(c.get("/api/enrollments/").data["results"]) == 1


def test_unpublished_hidden_from_students(auth, teacher, student):
    course = Course.objects.create(title="Hidden", teacher=teacher, university=teacher.university, is_published=False)
    assert auth(student).get(f"/api/courses/{course.id}/").status_code == 404


def test_other_teacher_cannot_edit(auth, teacher, univ):
    from conftest import make_user
    from apps.accounts.models import Role
    t2 = make_user("t2@x.com", Role.TEACHER, university=univ)
    course = Course.objects.create(title="Mine", teacher=teacher, university=univ, is_published=True)
    assert auth(t2).patch(f"/api/courses/{course.id}/", {"title": "hack"}, format="json").status_code == 403


def test_prerequisite_cycle_rejected(auth, teacher):
    s = Subject.objects.create(name="M")
    a, b, c3 = (Topic.objects.create(subject=s, name=n) for n in "abc")
    cl = auth(teacher)
    assert cl.post("/api/topic-prerequisites/", {"topic": b.id, "prerequisite": a.id}, format="json").status_code == 201
    assert cl.post("/api/topic-prerequisites/", {"topic": c3.id, "prerequisite": b.id}, format="json").status_code == 201
    assert cl.post("/api/topic-prerequisites/", {"topic": a.id, "prerequisite": c3.id}, format="json").status_code == 400
    assert cl.post("/api/topic-prerequisites/", {"topic": a.id, "prerequisite": a.id}, format="json").status_code == 400
    assert TopicPrerequisite.objects.count() == 2


def test_student_profile(auth, student):
    c = auth(student)
    r = c.patch("/api/students/me/", {"daily_goal_minutes": 45, "preferred_style": "visual"}, format="json")
    assert r.status_code == 200 and r.data["daily_goal_minutes"] == 45
    assert c.patch("/api/students/me/", {"daily_goal_minutes": 1}, format="json").status_code == 400
    sess = c.post("/api/learning-sessions/", {"kind": "quiz"}, format="json")
    assert sess.status_code == 201
    assert c.post(f"/api/learning-sessions/{sess.data['id']}/end/").status_code == 200


def test_subject_write_requires_staff(auth, student, teacher):
    assert auth(student).post("/api/subjects/", {"name": "X"}, format="json").status_code == 403
    assert auth(teacher).post("/api/subjects/", {"name": "X"}, format="json").status_code == 201
