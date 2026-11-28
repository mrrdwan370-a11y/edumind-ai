import requests
from django.conf import settings

from .base import AINotConfigured, AIProvider, AIProviderError, ChatResult, EmbedResult

BASE = "https://generativelanguage.googleapis.com/v1beta"


class GeminiProvider(AIProvider):
    name = "gemini"

    def is_configured(self):
        return bool(settings.GEMINI_API_KEY)

    def not_configured_message(self):
        return "Gemini is not configured. Set the GEMINI_API_KEY environment variable on the server (see .env.example)."

    def _headers(self):
        if not self.is_configured():
            raise AINotConfigured(self.not_configured_message())
        return {"x-goog-api-key": settings.GEMINI_API_KEY, "Content-Type": "application/json"}

    def _post(self, url, payload):
        try:
            r = requests.post(url, json=payload, headers=self._headers(), timeout=60)
        except requests.RequestException as e:
            raise AIProviderError(f"Could not reach Gemini: {e.__class__.__name__}")
        if r.status_code >= 400:
            try:
                msg = r.json().get("error", {}).get("message", "")[:200]
            except ValueError:
                msg = ""
            raise AIProviderError(f"Gemini error {r.status_code}: {msg}")
        return r.json()

    def chat(self, messages, system="", json_mode=False, temperature=0.4, max_tokens=1500):
        model = settings.GEMINI_CHAT_MODEL
        contents = [{"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]} for m in messages]
        gen = {"temperature": temperature, "maxOutputTokens": max_tokens}
        if json_mode:
            gen["responseMimeType"] = "application/json"
        payload = {"contents": contents, "generationConfig": gen}
        if system:
            payload["systemInstruction"] = {"parts": [{"text": system}]}
        data = self._post(f"{BASE}/models/{model}:generateContent", payload)
        try:
            text = "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"])
        except (KeyError, IndexError):
            raise AIProviderError("Gemini returned no content (the response may have been blocked).")
        u = data.get("usageMetadata", {})
        return ChatResult(text=text, model=model, prompt_tokens=u.get("promptTokenCount", 0),
                          completion_tokens=u.get("candidatesTokenCount", 0))

    def embed(self, texts):
        model = settings.GEMINI_EMBED_MODEL
        vectors = []
        for i in range(0, len(texts), 100):
            batch = texts[i:i + 100]
            payload = {"requests": [{"model": f"models/{model}", "content": {"parts": [{"text": t}]}} for t in batch]}
            data = self._post(f"{BASE}/models/{model}:batchEmbedContents", payload)
            vectors.extend(e["values"] for e in data["embeddings"])
        return EmbedResult(vectors=vectors, model=model)
