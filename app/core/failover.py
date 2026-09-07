"""Automatic failover between a user's configured LLM providers.

When a provider reports a quota / rate-limit error (429), the request is
retried against the user's other configured providers instead of hard-failing.
Quota errors return from the API in well under a second (no model compute), so
failing over adds almost no latency - only the fast, failed round-trip.

A short-lived circuit breaker remembers which provider+model just hit a quota
limit so subsequent requests skip it until the TTL expires.
"""

import logging
import threading
import time
from typing import Optional

from ..config import settings
from ..providers import KEY_FIELDS, MODEL_FIELDS
from ..providers.base import LLMProvider

logger = logging.getLogger("ragchat.failover")

# Substrings that mark a provider-side rate limit / quota exhaustion.
QUOTA_TOKENS = (
    "429",
    "quota",
    "resource_exhausted",
    "insufficient_quota",
    "rate limit",
)

# Fallback providers tried (after the user's primary) in this order.
# Anthropic is deliberately absent: it has no free tier, so it is never used
# as an automatic fallback.
FALLBACK_ORDER = ["groq", "gemini", "openai", "grok", "ollama"]

# Free-tier friendly default models for fallback candidates.
FREE_DEFAULT_MODELS = {
    "openai": "gpt-4o-mini",
    "gemini": "gemini-2.5-flash",
    "grok": "grok-2",
    "groq": "qwen/qwen3.8-27b",
    "ollama": "llama3.1",
}


class QuotaExhaustedError(Exception):
    """Every configured provider failed with a quota / rate-limit error."""


def is_quota_error(exc: Exception) -> bool:
    """True when the LLM provider is rate-limited or out of quota."""
    text = str(exc).lower()
    return any(token in text for token in QUOTA_TOKENS)


class QuotaCircuitBreaker:
    """Remember which (provider, model) pairs are quota-limited for a TTL."""

    def __init__(self, ttl_seconds: float):
        self._ttl = ttl_seconds
        self._open_until: dict[tuple[str, str], float] = {}
        self._lock = threading.Lock()

    def trip(self, provider: str, model: str) -> None:
        with self._lock:
            self._open_until[(provider, model)] = time.monotonic() + self._ttl

    def is_open(self, provider: str, model: str) -> bool:
        with self._lock:
            until = self._open_until.get((provider, model))
            if until is None:
                return False
            if time.monotonic() < until:
                return True
            self._open_until.pop((provider, model), None)
            return False


_breaker = QuotaCircuitBreaker(ttl_seconds=settings.failover_quota_ttl_seconds)


class FailoverLLM(LLMProvider):
    """Delegates to the first candidate that answers successfully.

    Candidates that are not configured or that are in the quota circuit
    breaker are skipped. Quota errors advance to the next candidate; any other
    error propagates immediately.
    """

    name = "failover"
    display_name = "Automatic failover"

    def __init__(self, candidates: list[LLMProvider], breaker: "QuotaCircuitBreaker" = None):
        self._candidates = [c for c in candidates if c is not None and c.is_configured()]
        self._breaker = breaker if breaker is not None else _breaker
        self.active_provider: Optional[str] = None
        self.active_model: Optional[str] = None

    def is_configured(self) -> bool:
        return bool(self._candidates)

    def _run(self, method: str, *args, **kwargs):
        if not self._candidates:
            raise RuntimeError(
                "No AI provider is configured for chat. Add an API key in Settings first."
            )
        quota_failures = []
        for cand in self._candidates:
            model = getattr(cand, "model", "") or ""
            if model and self._breaker.is_open(cand.name, model):
                continue
            try:
                out = getattr(cand, method)(*args, **kwargs)
                self.active_provider = cand.name
                self.active_model = model or None
                return out
            except Exception as exc:
                if is_quota_error(exc):
                    if model:
                        self._breaker.trip(cand.name, model)
                    quota_failures.append(f"{cand.name}/{model or 'default'}")
                    logger.warning(
                        "Quota limit on %s/%s - %d candidate(s) left",
                        cand.name,
                        model,
                        len(self._candidates) - len(quota_failures),
                    )
                    continue
                raise
        detail = ", ".join(quota_failures) or "unknown providers"
        raise QuotaExhaustedError(
            f"All configured AI providers are rate-limited or out of quota ({detail}). "
            f"429 quota exceeded; retry later or add another provider key in Settings."
        )

    def complete(self, question, chunks, history=None, max_history_turns=6) -> str:
        return self._run(
            "complete", question, chunks, history=history, max_history_turns=max_history_turns
        )

    def complete_freeform(self, messages) -> str:
        return self._run("complete_freeform", messages)


def _decrypt(enc: str) -> str:
    if not enc:
        return ""
    from ..crypto import decrypt_secret

    try:
        return decrypt_secret(enc) or ""
    except ValueError:
        return ""


def build_llm_for_user(us) -> LLMProvider:
    """Build a FailoverLLM from a user's saved settings.

    The primary candidate is the provider the user selected in Settings;
    every other provider the user has added a key for becomes a fallback
    (Anthropic excluded: no free tier). Ollama is appended as a local option.
    """
    from ..services.settings_service import provider_config

    primary_cfg = provider_config(us)
    candidates = [
        _build_provider(
            primary_cfg["name"],
            api_key=primary_cfg["api_key"],
            model=primary_cfg["model"],
            temperature=primary_cfg["temperature"],
        )
    ]

    for name in FALLBACK_ORDER:
        if name == primary_cfg["name"] or name == "ollama":
            continue
        if name not in KEY_FIELDS:
            continue
        key = _decrypt(getattr(us, KEY_FIELDS[name], ""))
        if not key:
            continue
        saved_model = getattr(us, MODEL_FIELDS[name], "")
        model = FREE_DEFAULT_MODELS.get(name, saved_model or "")
        candidates.append(
            _build_provider(name, api_key=key, model=model, temperature=primary_cfg["temperature"])
        )

    if _decrypt(getattr(us, KEY_FIELDS.get("ollama", ""), "")):
        candidates.append(
            _build_provider(
                "ollama", api_key="", model=FREE_DEFAULT_MODELS["ollama"], temperature=primary_cfg["temperature"]
            )
        )

    if not settings.failover_enabled:
        return candidates[0] if candidates else _build_provider(primary_cfg["name"], model=primary_cfg["model"], temperature=primary_cfg["temperature"])
    return FailoverLLM(candidates)


def _build_provider(name, api_key="", model="", temperature=0.2) -> LLMProvider:
    from ..providers import build_provider

    return build_provider(name, api_key=api_key, model=model, temperature=temperature)
