from ..config import settings
from .anthropic_provider import AnthropicProvider
from .gemini_provider import GeminiProvider
from .groq_provider import GroqProvider
from .grok_provider import GrokProvider
from .ollama_provider import OllamaProvider
from .openai_provider import OpenAIProvider

PROVIDERS = {
    "openai": lambda: OpenAIProvider(
        settings.openai_api_key, settings.openai_model, settings.llm_temperature
    ),
    "gemini": lambda: GeminiProvider(
        settings.gemini_api_key, settings.gemini_model, settings.llm_temperature
    ),
    "anthropic": lambda: AnthropicProvider(
        settings.anthropic_api_key, settings.anthropic_model, settings.llm_temperature
    ),
    "grok": lambda: GrokProvider(
        settings.xai_api_key, settings.xai_model, settings.llm_temperature
    ),
    "groq": lambda: GroqProvider(
        settings.groq_api_key, settings.groq_model, settings.llm_temperature
    ),
    "ollama": lambda: OllamaProvider(
        "ollama", settings.ollama_model, settings.llm_temperature
    ),
}


def build_provider(name: str):
    key = name.lower()
    if key not in PROVIDERS:
        raise ValueError(f"Unknown provider '{name}'. Available: {sorted(PROVIDERS)}")
    return PROVIDERS[key]()


def provider_status() -> dict:
    return {name: builder().is_configured() for name, builder in PROVIDERS.items()}
