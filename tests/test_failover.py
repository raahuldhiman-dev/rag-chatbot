import pytest

from app.core.failover import FailoverLLM, QuotaExhaustedError, QuotaCircuitBreaker, is_quota_error


class _Fake:
    def __init__(self, name, model="m1", quota=False, boom=False):
        self.name = name
        self.model = model
        self._quota = quota
        self._boom = boom
        self.calls = 0

    def is_configured(self):
        return True

    def complete(self, question, chunks, history=None, max_history_turns=6):
        self.calls += 1
        if self._quota:
            raise Exception("429 RESOURCE_EXHAUSTED quota exceeded")
        if self._boom:
            raise Exception("provider exploded")
        return f"answer from {self.name}"

    def complete_freeform(self, messages):
        self.calls += 1
        if self._quota:
            raise Exception("429 quota exceeded")
        return f"questions from {self.name}"


def test_fails_over_on_quota():
    primary = _Fake("gemini", quota=True)
    backup = _Fake("groq")
    llm = FailoverLLM([primary, backup], breaker=QuotaCircuitBreaker(1))
    assert llm.complete("q", []) == "answer from groq"
    assert llm.active_provider == "groq"
    assert backup.calls == 1


def test_uses_primary_when_healthy():
    primary = _Fake("gemini")
    backup = _Fake("groq")
    llm = FailoverLLM([primary, backup], breaker=QuotaCircuitBreaker(1))
    assert llm.complete("q", []) == "answer from gemini"
    assert llm.active_provider == "gemini"
    assert backup.calls == 0


def test_all_quota_fails():
    a = _Fake("gemini", quota=True)
    b = _Fake("groq", quota=True)
    llm = FailoverLLM([a, b], breaker=QuotaCircuitBreaker(1))
    with pytest.raises(QuotaExhaustedError) as ei:
        llm.complete("q", [])
    assert "rate-limited" in str(ei.value)


def test_non_quota_error_propagates_without_failover():
    a = _Fake("gemini", boom=True)
    b = _Fake("groq")
    llm = FailoverLLM([a, b], breaker=QuotaCircuitBreaker(1))
    with pytest.raises(Exception) as ei:
        llm.complete("q", [])
    assert "exploded" in str(ei.value)
    assert b.calls == 0


def test_freeform_also_fails_over():
    a = _Fake("gemini", quota=True)
    b = _Fake("groq", model="llama-3.3-70b-versatile")
    llm = FailoverLLM([a, b], breaker=QuotaCircuitBreaker(1))
    assert llm.complete_freeform([{"role": "user", "content": "hi"}]) == "questions from groq"


def test_failover_disabled_returns_primary():
    a = _Fake("gemini", quota=True)
    llm = FailoverLLM([a], breaker=QuotaCircuitBreaker(1))
    with pytest.raises(QuotaExhaustedError):
        llm.complete("q", [])


def test_is_quota_error_classifier():
    assert is_quota_error(Exception("HTTP 429 too many requests"))
    assert is_quota_error(Exception("you exceeded your quota"))
    assert is_quota_error(Exception("RESOURCE_EXHAUSTED"))
    assert not is_quota_error(Exception("bad request 400"))
    assert not is_quota_error(Exception("network timeout"))


def test_skips_not_configured_candidates():
    class Off(_Fake):
        def is_configured(self):
            return False

    backup = _Fake("groq")
    llm = FailoverLLM([Off("gemini"), backup], breaker=QuotaCircuitBreaker(1))
    assert llm.complete("q", []) == "answer from groq"
