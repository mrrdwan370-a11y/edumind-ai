from dataclasses import dataclass, field

from rest_framework.exceptions import APIException


class AINotConfigured(APIException):
    status_code = 503
    default_code = "ai_not_configured"
    default_detail = "AI is not configured on this server."


class AIProviderError(APIException):
    status_code = 502
    default_code = "ai_provider_error"
    default_detail = "The AI provider returned an error. Please try again."


@dataclass
class ChatResult:
    text: str
    model: str = ""
    prompt_tokens: int = 0
    completion_tokens: int = 0


@dataclass
class EmbedResult:
    vectors: list = field(default_factory=list)
    model: str = ""
    prompt_tokens: int = 0


class AIProvider:
    name = "base"

    def is_configured(self) -> bool:
        raise NotImplementedError

    def not_configured_message(self) -> str:
        raise NotImplementedError

    def chat(self, messages, system="", json_mode=False, temperature=0.4, max_tokens=1500) -> ChatResult:
        """messages: list of {"role": "user"|"assistant", "content": str}"""
        raise NotImplementedError

    def embed(self, texts) -> EmbedResult:
        raise NotImplementedError
