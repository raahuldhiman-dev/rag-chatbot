from app.config import settings
from app.db import UserSettings
from app.services.settings_service import provider_config


def test_provider_config_falls_back_on_bad_value():
    us = UserSettings(llm_provider="not-a-provider", openai_model="gpt-4o-mini")
    cfg = provider_config(us)
    assert cfg["name"] == settings.default_provider
    assert cfg["model"] == "gpt-4o-mini"  # model comes from the fallback provider field


def test_provider_config_honors_valid_value():
    us = UserSettings(llm_provider="groq", groq_model="llama-3.3-70b-versatile")
    cfg = provider_config(us)
    assert cfg["name"] == "groq"
    assert cfg["model"] == "llama-3.3-70b-versatile"
    assert cfg["api_key"] == ""
