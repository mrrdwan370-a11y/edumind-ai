import requests
from django.conf import settings

from .base import AINotConfigured, AIProvider, AIProviderError, ChatResult, EmbedResult

BASE = "https://api.openai.com/v1"


class OpenAIProvider(AIProvider):
    name = "openai"

    def is_configured(self):
        return bool(settings.OPENAI_API_KEY)

    def not_configured_message(self):
        return "OpenAI is not configured. Set the OPENAI_API_KEY environment variable on the server (see .env.example)."

    def _post(self, path, payload):
        if not self.is_configured():
            raise AINotConfigured(self.not_configured_message())
        try:
            r = requests.post(BASE + path, json=payload, timeout=60,
                              headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"})
        except requests.RequestException as e:
            raise AIProviderError(f"Could not reach OpenAI: {e.__class__.__name__}")
        if r.status_code >= 400:
            try:
                msg = r.json().get("error", {}).get("message", "")[:200]
            except ValueError:
                msg = ""
            raise AIProviderError(f"OpenAI error {r.status_code}: {msg}")
        return r.json()

    def chat(self, messages, system="", json_mode=False, temperature=0.4, max_tokens=1500):
        model = settings.OPENAI_CHAT_MODEL
        msgs = ([{"role": "system", "content": system}] if system else []) + list(messages)
        payload = {"model": model, "messages": msgs, "temperature": temperature, "max_tokens": max_tokens}
        if json_mode:
            payload["response_format"] = {"type": "json_object"}
        data = self._post("/chat/completions", payload)
        u = data.get("usage", {})
        return ChatResult(text=data["choices"][0]["message"]["content"] or "", model=model,
                          prompt_tokens=u.get("prompt_tokens", 0), completion_tokens=u.get("completion_tokens", 0))

    def embed(self, texts):
        model = settings.OPENAI_EMBED_MODEL
        vectors = []
        for i in range(0, len(texts), 100):
            data = self._post("/embeddings", {"model": model, "input": texts[i:i + 100]})
            vectors.extend(d["embedding"] for d in sorted(data["data"], key=lambda d: d["index"]))
        return EmbedResult(vectors=vectors, model=model)
