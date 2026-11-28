"""Stripe Checkout through the REST API. Needs STRIPE_SECRET_KEY and STRIPE_WEBHOOK_SECRET."""
import hashlib
import hmac
import time

import requests
from django.conf import settings

from .base import PaymentError, PaymentProvider


class StripeProvider(PaymentProvider):
    name = "stripe"

    def is_configured(self):
        return bool(settings.STRIPE_SECRET_KEY)

    def create_checkout(self, user, plan, payment, success_url, cancel_url):
        if not self.is_configured():
            raise PaymentError("Stripe is not configured. Set STRIPE_SECRET_KEY (see .env.example).")
        data = {
            "mode": "payment", "success_url": success_url + "?session_id={CHECKOUT_SESSION_ID}", "cancel_url": cancel_url,
            "client_reference_id": str(payment.id), "customer_email": user.email,
            "line_items[0][quantity]": "1", "line_items[0][price_data][currency]": plan.currency,
            "line_items[0][price_data][unit_amount]": str(plan.price_cents),
            "line_items[0][price_data][product_data][name]": f"EduMind {plan.name} ({plan.interval})",
        }
        try:
            r = requests.post("https://api.stripe.com/v1/checkout/sessions", data=data, timeout=30,
                              headers={"Authorization": f"Bearer {settings.STRIPE_SECRET_KEY}"})
        except requests.RequestException:
            raise PaymentError("Could not reach the payment provider.")
        if r.status_code >= 400:
            raise PaymentError("The payment provider rejected the request.")
        j = r.json()
        return j["id"], j["url"]


def verify_webhook(payload: bytes, sig_header: str, secret: str, tolerance=300, now=None):
    """Verify a Stripe-Signature header (t=...,v1=...). Returns True if valid and fresh."""
    if not secret or not sig_header:
        return False
    try:
        parts = dict(p.split("=", 1) for p in sig_header.split(","))
        ts, sig = int(parts["t"]), parts["v1"]
    except (ValueError, KeyError):
        return False
    if abs((now or time.time()) - ts) > tolerance:
        return False
    expected = hmac.new(secret.encode(), f"{ts}.".encode() + payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, sig)
