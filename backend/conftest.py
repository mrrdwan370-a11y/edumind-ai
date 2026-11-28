import pytest
from rest_framework.test import APIClient

from apps.accounts.models import Role, User
from apps.universities.models import Department, University


@pytest.fixture
def api():
    return APIClient()


@pytest.fixture
def univ(db):
    u = University.objects.create(name="Test U")
    Department.objects.create(university=u, name="CS")
    return u


def make_user(email, role, **kw):
    u = User.objects.create_user(email=email, password="Str0ng-pass-123", role=role, **kw)
    if role == Role.STUDENT:
        from apps.students.models import StudentProfile
        StudentProfile.objects.create(user=u)
    return u


@pytest.fixture
def student(db, univ):
    return make_user("s1@x.com", Role.STUDENT, university=univ)


@pytest.fixture
def student2(db, univ):
    return make_user("s2@x.com", Role.STUDENT, university=univ)


@pytest.fixture
def teacher(db, univ):
    return make_user("t1@x.com", Role.TEACHER, university=univ)


@pytest.fixture
def uadmin(db, univ):
    return make_user("ua@x.com", Role.UNIVERSITY_ADMIN, university=univ)


@pytest.fixture
def sadmin(db):
    return make_user("sa@x.com", Role.SUPER_ADMIN)


@pytest.fixture
def auth(api):
    def _auth(user):
        c = APIClient()
        c.force_authenticate(user)
        return c
    return _auth


class FakeProvider:
    """Test double standing in for a real model. Used only in tests."""
    name = "fake"
    calls = []
    reply_text = "Let's think step by step. What is 1/2 + 1/2? [1]"
    json_reply = None

    def __init__(self):
        pass

    def is_configured(self):
        return True

    def not_configured_message(self):
        return ""

    def chat(self, messages, system="", json_mode=False, temperature=0.4, max_tokens=1500):
        from apps.ai_tutor.providers import ChatResult
        FakeProvider.calls.append({"messages": messages, "system": system, "json": json_mode})
        text = FakeProvider.json_reply if (json_mode and FakeProvider.json_reply) else FakeProvider.reply_text
        return ChatResult(text=text, model="fake-1", prompt_tokens=10, completion_tokens=5)

    def embed(self, texts):
        from apps.ai_tutor.providers import EmbedResult
        # deterministic bag-of-letters vector, enough to exercise the vector path
        vecs = []
        for t in texts:
            v = [0.0] * 26
            for ch in t.lower():
                if "a" <= ch <= "z":
                    v[ord(ch) - 97] += 1
            vecs.append(v)
        return EmbedResult(vectors=vecs, model="fake-embed")


@pytest.fixture
def fake_ai(monkeypatch):
    FakeProvider.calls = []
    FakeProvider.reply_text = "Let's think step by step. What is 1/2 + 1/2? [1]"
    FakeProvider.json_reply = None
    from apps.ai_tutor import providers
    monkeypatch.setitem(providers.REGISTRY, "fake", FakeProvider)
    monkeypatch.setattr("django.conf.settings.AI_PROVIDER", "fake")
    return FakeProvider


@pytest.fixture(autouse=True)
def media_tmp(settings, tmp_path):
    settings.MEDIA_ROOT = str(tmp_path / "media")


@pytest.fixture(autouse=True)
def clear_cache():
    from django.core.cache import cache
    cache.clear()
