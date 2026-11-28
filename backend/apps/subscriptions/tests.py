import hashlib
import hmac
import json
import time
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.subscriptions.models import Payment, Plan, Subscription
from apps.subscriptions.payments.stripe import verify_webhook
from apps.subscriptions.services import get_plan, usage_summary

pytestmark = pytest.mark.django_db


def test_plans_seeded_public(api):
    r = api.get("/api/plans/")
    assert [p["code"] for p in r.data] == ["free", "pro", "university", "enterprise"]


def test_default_free_plan_and_usage(student):
    assert get_plan(student).code == "free"
    u = usage_summary(student)
    assert u["ai_messages"] == {"used": 0, "limit": 30, "remaining": 30}


def test_mock_checkout_flow(auth, student, settings):
    settings.PAYMENT_PROVIDER = "mock"
    c = auth(student)
    r = c.post("/api/subscription/checkout/", {"plan": "pro", "return_url": "http://localhost:5173"}, format="json")
    assert r.status_code == 201
    pid = r.data["payment"]
    assert get_plan(student).code == "free"  # pending does not grant access
    assert c.post(f"/api/payments/{pid}/mock-confirm/", {}, format="json").data["status"] == "succeeded"
    assert get_plan(student).code == "pro"
    assert c.get("/api/subscription/").data["plan"]["code"] == "pro"
    assert c.post("/api/subscription/checkout/", {"plan": "pro", "return_url": "http://localhost:5173"}, format="json").status_code == 400
    # cancel keeps access until period end
    assert c.post("/api/subscription/cancel/").status_code == 200
    assert get_plan(student).code == "pro"
    Subscription.objects.filter(user=student).update(current_period_end=timezone.now() - timedelta(days=1))
    assert get_plan(student).code == "free"


def test_checkout_rejects_bad_return_url_and_non_selfserve(auth, student, settings):
    settings.PAYMENT_PROVIDER = "mock"
    c = auth(student)
    assert c.post("/api/subscription/checkout/", {"plan": "pro", "return_url": "https://evil.example"}, format="json").status_code == 400
    assert c.post("/api/subscription/checkout/", {"plan": "university"}, format="json").status_code == 400


def test_mock_confirm_disabled_for_real_provider(auth, student, settings):
    settings.PAYMENT_PROVIDER = "mock"
    c = auth(student)
    pid = c.post("/api/subscription/checkout/", {"plan": "pro", "return_url": "http://localhost:5173"}, format="json").data["payment"]
    settings.PAYMENT_PROVIDER = "stripe"
    assert c.post(f"/api/payments/{pid}/mock-confirm/", {}, format="json").status_code == 404


def test_stripe_not_configured(auth, student, settings):
    settings.PAYMENT_PROVIDER, settings.STRIPE_SECRET_KEY = "stripe", ""
    r = auth(student).post("/api/subscription/checkout/", {"plan": "pro", "return_url": "http://localhost:5173"}, format="json")
    assert r.status_code == 503 and "STRIPE_SECRET_KEY" in str(r.data)
    assert Subscription.objects.count() == 0


def sign(payload, secret, ts):
    return f"t={ts},v1=" + hmac.new(secret.encode(), f"{ts}.".encode() + payload, hashlib.sha256).hexdigest()


def test_webhook_signature_and_activation(api, student, settings):
    settings.STRIPE_WEBHOOK_SECRET = "whsec_test"
    sub = Subscription.objects.create(user=student, plan=Plan.objects.get(code="pro"), status="pending", provider="stripe")
    pay = Payment.objects.create(subscription=sub, amount_cents=1200, provider="stripe", external_id="cs_1")
    body = json.dumps({"type": "checkout.session.completed", "data": {"object": {"id": "cs_1", "client_reference_id": str(pay.id), "payment_status": "paid"}}}).encode()
    bad = api.post("/api/webhooks/stripe/", body, content_type="application/json", HTTP_STRIPE_SIGNATURE="t=1,v1=abc")
    assert bad.status_code == 400 and get_plan(student).code == "free"
    sig = sign(body, "whsec_test", int(time.time()))
    ok = api.post("/api/webhooks/stripe/", body, content_type="application/json", HTTP_STRIPE_SIGNATURE=sig)
    assert ok.status_code == 200 and get_plan(student).code == "pro"
    assert verify_webhook(body, sign(body, "whsec_test", 1000), "whsec_test") is False  # stale


def test_admin_assigns_university_plan(auth, sadmin, student, univ):
    r = auth(sadmin).post("/api/admin/subscriptions/", {"university": univ.id, "plan": Plan.objects.get(code="university").id}, format="json")
    assert r.status_code == 201
    assert get_plan(student).code == "university"  # members inherit the institution plan
    assert auth(student).post("/api/admin/subscriptions/", {"user": student.id, "plan": 1}, format="json").status_code == 403
