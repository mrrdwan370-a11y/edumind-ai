import pytest
from apps.core.models import ContactMessage


@pytest.mark.django_db
def test_contact_saves_and_validates(api):
    r = api.post("/api/contact/", {"name": "Ann", "email": "ann@x.com", "message": "Hello there"}, format="json")
    assert r.status_code in (200, 201)
    assert ContactMessage.objects.count() == 1
    assert api.post("/api/contact/", {"name": "", "email": "bad", "message": ""}, format="json").status_code == 400
    assert ContactMessage.objects.count() == 1


@pytest.mark.django_db
def test_bulk_requires_admin_and_creates(auth, student, sadmin):
    body = {"users": [{"email": "b1@x.com", "role": "student"}, {"email": "bad", "role": "student"}]}
    assert auth(student).post("/api/admin/users/bulk/", body, format="json").status_code == 403
    r = auth(sadmin).post("/api/admin/users/bulk/", body, format="json")
    assert r.status_code == 201
    assert len(r.data["created"]) == 1 and len(r.data["errors"]) == 1


@pytest.mark.django_db
def test_page_size_param(auth, sadmin):
    r = auth(sadmin).get("/api/admin/users/?page_size=2")
    assert len(r.data["results"]) <= 2
