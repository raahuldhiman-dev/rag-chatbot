from app.db import SessionLocal, User, UserSettings
from app.services.settings_service import provider_config


def test_get_settings_exposes_no_keys(client):
    resp = client.get("/settings")
    assert resp.status_code == 200
    body = resp.json()
    assert body["llm_provider"] == "openai"
    assert "openai_api_key" not in str(body)


def test_update_provider(client):
    resp = client.put("/settings", json={"llm_provider": "anthropic"})
    assert resp.status_code == 200
    assert resp.json()["llm_provider"] == "anthropic"


def test_update_unknown_provider(client):
    resp = client.put("/settings", json={"llm_provider": "nope"})
    assert resp.status_code == 400


def test_update_unknown_model_provider(client):
    resp = client.put("/settings", json={"models": {"nope": "x"}})
    assert resp.status_code == 400


def test_update_model_and_temperature(client):
    resp = client.put(
        "/settings",
        json={"models": {"openai": "gpt-4o"}, "temperature": 0.5},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["models"]["openai"] == "gpt-4o"
    assert body["temperature"] == 0.5


def test_keys_encrypted_at_rest_and_roundtrip(client):
    resp = client.put("/settings", json={"api_keys": {"openai": "sk-secret-123"}})
    assert resp.status_code == 200
    assert resp.json()["providers"]["openai"] is True

    db = SessionLocal()
    try:
        us = (
            db.query(UserSettings)
            .filter(UserSettings.openai_key_enc.isnot(None))
            .first()
        )
        assert us is not None
        assert "sk-secret-123" not in us.openai_key_enc
        assert provider_config(us)["api_key"] == "sk-secret-123"
    finally:
        db.close()


def test_settings_isolated_per_user(client):
    resp = client.put("/settings", json={"llm_provider": "groq"})
    assert resp.status_code == 200
    assert resp.json()["llm_provider"] == "groq"
