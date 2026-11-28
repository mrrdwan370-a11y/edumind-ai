"""Provider registry. Add a provider by subclassing AIProvider and registering it here."""
from django.conf import settings

from .base import AINotConfigured, AIProvider, AIProviderError, ChatResult, EmbedResult  # noqa: F401
from .gemini import GeminiProvider
from .openai import OpenAIProvider

REGISTRY = {"gemini": GeminiProvider, "openai": OpenAIProvider}


def get_provider() -> AIProvider:
    name = settings.AI_PROVIDER
    if name not in REGISTRY:
        raise AINotConfigured(f"Unknown AI_PROVIDER '{name}'. Available: {', '.join(REGISTRY)}.")
    return REGISTRY[name]()


def ai_status():
    try:
        p = get_provider()
        return {"provider": p.name, "configured": p.is_configured(),
                "message": "" if p.is_configured() else p.not_configured_message()}
    except AINotConfigured as e:
        return {"provider": settings.AI_PROVIDER, "configured": False, "message": str(e.detail)}
