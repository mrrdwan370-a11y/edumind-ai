from django.conf import settings

from .base import PaymentProvider


class MockProvider(PaymentProvider):
    """Development provider: no money moves. Confirmation happens through an explicit dev endpoint."""
    name = "mock"

    def is_configured(self):
        return settings.DEBUG or settings.PAYMENT_PROVIDER == "mock"

    def create_checkout(self, user, plan, payment, success_url, cancel_url):
        return f"mock_{payment.id}", f"{success_url}?mock_payment={payment.id}"
