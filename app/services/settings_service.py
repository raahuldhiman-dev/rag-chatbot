from fastapi import HTTPException

from ..config import settings
from ..crypto import decrypt_secret, encrypt_secret
from ..db import UserSettings
from ..models.schemas import SettingsUpdate
from ..providers import KEY_FIELDS, MODEL_FIELDS, PROVIDERS

PROVIDER_DISPLAY = {
    "openai": "OpenAI",
    "gemini": "Google Gemini",
    "anthropic": "Anthropic Claude",
    "grok": "xAI Grok",
    "groq": "Groq (Llama)",
    "ollama": "Ollama (local)",
}


def get_or_create_settings(db, user_id: int) -> UserSettings:
    us = db.get(UserSettings, user_id)
    if us is None:
        us = UserSettings(user_id=user_id)
        db.add(us)
        db.commit()
        db.refresh(us)
    return us


def settings_payload(us: UserSettings) -> dict:
    return {
        "llm_provider": us.llm_provider,
        "providers": {
            "openai": bool(us.openai_key_enc),
            "gemini": bool(us.gemini_key_enc),
            "anthropic": bool(us.anthropic_key_enc),
            "grok": bool(us.xai_key_enc),
            "groq": bool(us.groq_key_enc),
            "ollama": True,
        },
        "models": {
            "openai": us.openai_model,
            "gemini": us.gemini_model,
            "anthropic": us.anthropic_model,
            "grok": us.xai_model,
            "groq": us.groq_model,
            "ollama": us.ollama_model,
        },
        "embedding_model": settings.embedding_model,
        "temperature": us.llm_temperature,
    }


def apply_update(db, us: UserSettings, update: SettingsUpdate) -> None:
    if update.llm_provider is not None:
        if update.llm_provider not in PROVIDERS:
            raise HTTPException(status_code=400, detail=f"Unknown provider '{update.llm_provider}'")
        us.llm_provider = update.llm_provider
    if update.temperature is not None:
        us.llm_temperature = max(0.0, min(2.0, update.temperature))
    for provider, model in (update.models or {}).items():
        if provider not in MODEL_FIELDS:
            raise HTTPException(status_code=400, detail=f"Unknown provider '{provider}'")
        if model:
            setattr(us, MODEL_FIELDS[provider], model)
    for provider, key in (update.api_keys or {}).items():
        if provider not in KEY_FIELDS:
            raise HTTPException(status_code=400, detail=f"Unknown provider '{provider}'")
        if key:
            setattr(us, KEY_FIELDS[provider], encrypt_secret(key))
    db.commit()
    db.refresh(us)


def provider_config(us: UserSettings) -> dict:
    name = us.llm_provider if us.llm_provider in MODEL_FIELDS else settings.default_provider
    model = getattr(us, MODEL_FIELDS[name])
    api_key = ""
    enc = getattr(us, KEY_FIELDS[name], "") if name in KEY_FIELDS else ""
    if enc:
        try:
            api_key = decrypt_secret(enc)
        except ValueError:
            api_key = ""
    return {
        "name": name,
        "api_key": api_key,
        "model": model,
        "temperature": us.llm_temperature,
    }
