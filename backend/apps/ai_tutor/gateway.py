"""Single entry point for AI calls: checks configuration, meters usage, logs every call."""
import json
import re
import time

from .models import AIUsageLog
from .providers import AINotConfigured, AIProviderError, get_provider


def _log(user, feature, provider, model, ok, ms, pt=0, ct=0, error=""):
    AIUsageLog.objects.create(user=user, feature=feature, provider=provider, model=model, success=ok,
                              latency_ms=ms, prompt_tokens=pt, completion_tokens=ct, error=error[:300])


def require_configured():
    p = get_provider()
    if not p.is_configured():
        raise AINotConfigured(p.not_configured_message())
    return p


def chat(user, feature, messages, system="", json_mode=False, temperature=0.4, max_tokens=1500):
    p = require_configured()
    t0 = time.time()
    try:
        res = p.chat(messages, system=system, json_mode=json_mode, temperature=temperature, max_tokens=max_tokens)
    except AIProviderError as e:
        _log(user, feature, p.name, "", False, int((time.time() - t0) * 1000), error=str(e.detail))
        raise
    _log(user, feature, p.name, res.model, True, int((time.time() - t0) * 1000), res.prompt_tokens, res.completion_tokens)
    return res


def embed(user, texts, feature="embedding"):
    p = require_configured()
    t0 = time.time()
    try:
        res = p.embed(texts)
    except AIProviderError as e:
        _log(user, feature, p.name, "", False, int((time.time() - t0) * 1000), error=str(e.detail))
        raise
    _log(user, feature, p.name, res.model, True, int((time.time() - t0) * 1000), res.prompt_tokens)
    return res


def parse_json(text):
    """Parse model JSON output, tolerating code fences. Raises ValueError if invalid."""
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t)
    return json.loads(t)
