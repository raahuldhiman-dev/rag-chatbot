from typing import Optional

from dotenv import set_key
from fastapi import APIRouter, HTTPException

from ..config import settings
from ..dependencies import get_llm, get_vectorstore
from ..models.schemas import SettingsUpdate
from ..providers import PROVIDERS

router = APIRouter(prefix="/settings", tags=["settings"])

DOTENV_PATH = ".env"

MODEL_FIELDS = {
    "openai": "openai_model",
    "gemini": "gemini_model",
    "anthropic": "anthropic_model",
    "grok": "xai_model",
    "groq": "groq_model",
    "ollama": "ollama_model",
}

KEY_FIELDS = {
    "openai": "openai_api_key",
    "gemini": "gemini_api_key",
    "anthropic": "anthropic_api_key",
    "grok": "xai_api_key",
    "groq": "groq_api_key",
}


@router.get("")
def get_settings() -> dict:
    return {
        "llm_provider": settings.llm_provider,
        "providers": {name: builder().is_configured() for name, builder in PROVIDERS.items()},
        "models": {provider: getattr(settings, field) for provider, field in MODEL_FIELDS.items()},
        "embedding_model": settings.embedding_model,
    }


@router.put("")
def update_settings(update: SettingsUpdate) -> dict:
    if update.llm_provider is not None:
        if update.llm_provider not in PROVIDERS:
            raise HTTPException(status_code=400, detail=f"Unknown provider '{update.llm_provider}'")
        _apply("llm_provider", update.llm_provider)
    for provider, model in (update.models or {}).items():
        if provider not in MODEL_FIELDS:
            raise HTTPException(status_code=400, detail=f"Unknown provider '{provider}'")
        if model:
            _apply(MODEL_FIELDS[provider], model)
    for provider, key in (update.api_keys or {}).items():
        if provider not in KEY_FIELDS:
            raise HTTPException(status_code=400, detail=f"Unknown provider '{provider}'")
        if key:
            _apply(KEY_FIELDS[provider], key)
    get_llm.cache_clear()
    get_vectorstore.cache_clear()
    return get_settings()


def _apply(field: str, value: str) -> None:
    setattr(settings, field, value)
    try:
        set_key(DOTENV_PATH, field.upper(), value)
    except Exception:
        pass
