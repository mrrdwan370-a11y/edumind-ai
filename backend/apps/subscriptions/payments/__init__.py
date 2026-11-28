"""Modular payment layer. Card data never touches this server: providers host the card form."""
from django.conf import settings

from .base import PaymentError, PaymentProvider  # noqa: F401
from .mock import MockProvider
from .stripe import StripeProvider

REGISTRY = {"mock": MockProvider, "stripe": StripeProvider}


def get_payment_provider() -> PaymentProvider:
    name = settings.PAYMENT_PROVIDER
    if name not in REGISTRY:
        raise PaymentError(f"Unknown PAYMENT_PROVIDER '{name}'. Available: {', '.join(REGISTRY)}.")
    return REGISTRY[name]()
