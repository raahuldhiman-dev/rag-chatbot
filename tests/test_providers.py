from types import SimpleNamespace

from app.core.generator import build_prompt_parts
from app.core.vectorstore import RetrievedChunk
from app.providers import build_provider
from app.providers._compat import OpenAICompatibleProvider
from app.providers.anthropic_provider import AnthropicProvider
from app.providers.gemini_provider import GeminiProvider
from app.providers.groq_provider import GroqProvider
from app.providers.grok_provider import GrokProvider
from app.providers.ollama_provider import OllamaProvider
from app.providers.openai_provider import OpenAIProvider


def _chunks():
    return [RetrievedChunk("refund is 30 days", {"filename": "policy.txt", "page": 2})]


def test_build_prompt_parts_includes_sources():
    parts = build_prompt_parts("What is the refund window?", _chunks())
    assert "refund is 30 days" in parts["user"]
    assert "policy.txt" in parts["user"]
    assert "system" in parts


def test_build_prompt_parts_trims_history():
    history = [{"role": "user", "content": f"q{i}"} for i in range(20)]
    parts = build_prompt_parts("Q", [], history=history, max_history_turns=6)
    assert len(parts["history"]) == 6
    assert parts["history"][-1]["content"] == "q19"


def test_build_provider_known():
    assert isinstance(
        build_provider("openai", api_key="k", model="gpt-4o-mini", temperature=0.2),
        OpenAIProvider,
    )
    assert isinstance(
        build_provider("gemini", api_key="k", model="gemini-2.5-flash", temperature=0.2),
        GeminiProvider,
    )
    assert isinstance(
        build_provider("anthropic", api_key="k", model="claude-sonnet-4-5", temperature=0.2),
        AnthropicProvider,
    )
    assert isinstance(
        build_provider("grok", api_key="k", model="grok-4", temperature=0.2),
        GrokProvider,
    )
    assert isinstance(
        build_provider("groq", api_key="k", model="llama-3.3-70b-versatile", temperature=0.2),
        GroqProvider,
    )
    assert isinstance(
        build_provider("ollama", api_key="", model="llama3.1", temperature=0.2),
        OllamaProvider,
    )


def test_build_provider_unknown():
    import pytest

    with pytest.raises(ValueError):
        build_provider("nope", api_key="k", model="x", temperature=0.2)


def test_ollama_always_configured():
    provider = OllamaProvider("ollama", "llama3.1", 0.2)
    assert provider.is_configured()


def test_unconfigured_providers_report_false():
    assert not OpenAIProvider("", "gpt-4o-mini", 0.2).is_configured()
    assert not GeminiProvider("", "gemini-2.5-flash", 0.2).is_configured()
    assert not AnthropicProvider("", "claude-sonnet-4-5", 0.2).is_configured()
    assert not GrokProvider("", "grok-4", 0.2).is_configured()
    assert not GroqProvider("", "llama-3.3-70b-versatile", 0.2).is_configured()


def test_compat_provider_complete(monkeypatch):
    provider = OpenAIProvider("sk-test", "gpt-4o-mini", 0.0)

    class FakeMessage:
        content = "Grounded answer."

    class FakeChoice:
        message = FakeMessage

    class FakeCompletion:
        choices = [FakeChoice()]

    class FakeCompletions:
        def create(self, **kwargs):
            assert kwargs["temperature"] == 0.0
            assert kwargs["messages"][-1]["role"] == "user"
            assert "refund is 30 days" in kwargs["messages"][-1]["content"]
            return FakeCompletion()

    class FakeChat:
        completions = FakeCompletions()

    monkeypatch.setattr(provider, "client", SimpleNamespace(chat=FakeChat()))
    assert provider.complete("refund window?", _chunks()) == "Grounded answer."


def test_compat_provider_requires_key():
    provider = GrokProvider("", "grok-4", 0.2)
    import pytest

    with pytest.raises(RuntimeError):
        provider.complete("Q", [])
