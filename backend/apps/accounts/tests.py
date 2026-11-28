import pytest
from rest_framework.test import APIClient

from apps.accounts.models import Role, User

pytestmark = pytest.mark.django_db


def test_register_login_refresh_logout(api):
    r = api.post("/api/auth/register/", {"email": "New@Example.com", "password": "Str0ng-pass-123", "first_name": "N"}, format="json")
    assert r.status_code == 201
    assert r.data["user"]["role"] == "student"
    assert User.objects.get(email="new@example.com").student_profile
    r = api.post("/api/auth/login/", {"email": "new@example.com", "password": "Str0ng-pass-123"}, format="json")
    assert r.status_code == 200 and "access" in r.data
    refresh = r.data["refresh"]
    r2 = api.post("/api/auth/refresh/", {"refresh": refresh}, format="json")
    assert r2.status_code == 200
    api.credentials(HTTP_AUTHORIZATION="Bearer " + r2.data["access"])
    assert api.get("/api/auth/me/").data["email"] == "new@example.com"
    r3 = api.post("/api/auth/logout/", {"refresh": r2.data["refresh"]}, format="json")
    assert r3.status_code == 204
    assert api.post("/api/auth/refresh/", {"refresh": r2.data["refresh"]}, format="json").status_code == 401


def test_register_cannot_choose_role(api):
    r = api.post("/api/auth/register/", {"email": "a@b.com", "password": "Str0ng-pass-123", "role": "super_admin"}, format="json")
    assert r.status_code == 201 and r.data["user"]["role"] == "student"


def test_weak_password_rejected(api):
    assert api.post("/api/auth/register/", {"email": "a@b.com", "password": "123"}, format="json").status_code == 400


def test_bad_login(api, student):
    assert api.post("/api/auth/login/", {"email": student.email, "password": "nope"}, format="json").status_code == 400


def test_requires_auth(api):
    assert api.get("/api/auth/me/").status_code == 401
    assert api.get("/api/courses/").status_code == 401


def test_admin_user_management_isolation(auth, uadmin, student, sadmin, univ):
    other = User.objects.create_user(email="o@o.com", password="x", role=Role.STUDENT)
    c = auth(uadmin)
    emails = [u["email"] for u in c.get("/api/admin/users/").data["results"]]
    assert student.email in emails and other.email not in emails
    # cannot create admins
    r = c.post("/api/admin/users/", {"email": "n@n.com", "password": "Str0ng-pass-123", "role": "super_admin"}, format="json")
    assert r.status_code == 400
    r = c.post("/api/admin/users/", {"email": "t@n.com", "password": "Str0ng-pass-123", "role": "teacher"}, format="json")
    assert r.status_code == 201 and r.data["university"] == univ.id
    assert auth(student).get("/api/admin/users/").status_code == 403
    assert len(auth(sadmin).get("/api/admin/users/").data["results"]) >= 5
