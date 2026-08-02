from .anthropic_provider import AnthropicProvider
from .gemini_provider import GeminiProvider
from .groq_provider import GroqProvider
from .grok_provider import GrokProvider
from .ollama_provider import OllamaProvider
from .openai_provider import OpenAIProvider
from .base import LLMProvider

PROVIDERS = {
    "openai": OpenAIProvider,
    "gemini": GeminiProvider,
    "anthropic": AnthropicProvider,
    "grok": GrokProvider,
    "groq": GroqProvider,
    "ollama": OllamaProvider,
}

# model setting field on user_settings per provider
MODEL_FIELDS = {
    "openai": "openai_model",
    "gemini": "gemini_model",
    "anthropic": "anthropic_model",
    "grok": "xai_model",
    "groq": "groq_model",
    "ollama": "ollama_model",
}

# encrypted-key setting field on user_settings per provider
KEY_FIELDS = {
    "openai": "openai_key_enc",
    "gemini": "gemini_key_enc",
    "anthropic": "anthropic_key_enc",
    "grok": "xai_key_enc",
    "groq": "groq_key_enc",
}


def build_provider(
    name: str,
    *,
    api_key: str = "",
    model: str = "",
    temperature: float = 0.2,
) -> LLMProvider:
    key = name.lower()
    if key not in PROVIDERS:
        raise ValueError(f"Unknown provider '{name}'. Available: {sorted(PROVIDERS)}")
    cls = PROVIDERS[key]
    if key == "ollama":
        return cls("ollama", model, temperature)
    return cls(api_key, model, temperature)
