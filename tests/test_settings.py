import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client(store):
    app.dependency_overrides.clear()
    yield TestClient(app)


@pytest.fixture(autouse=True)
def _isolated_settings(tmp_path, monkeypatch):
    from app.config import settings

    monkeypatch.chdir(tmp_path)
    snapshot = settings.model_dump()
    yield
    for key, value in snapshot.items():
        setattr(settings, key, value)


def test_get_settings_exposes_no_keys(client):
    resp = client.get("/settings")
    assert resp.status_code == 200
    body = resp.json()
    assert body["llm_provider"] == "openai"
    assert "openai" in body["providers"]
    assert body["models"]["openai"]
    assert "openai_api_key" not in str(body)


def test_update_provider(client):
    resp = client.put("/settings", json={"llm_provider": "anthropic"})
    assert resp.status_code == 200
    assert resp.json()["llm_provider"] == "anthropic"


def test_update_unknown_provider(client):
    resp = client.put("/settings", json={"llm_provider": "nope"})
    assert resp.status_code == 400


def test_update_model_and_key(client, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    resp = client.put(
        "/settings",
        json={"models": {"openai": "gpt-4o"}, "api_keys": {"openai": "sk-test"}},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["models"]["openai"] == "gpt-4o"
    assert body["providers"]["openai"] is True


def test_update_persists_to_env_file(client, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    resp = client.put(
        "/settings",
        json={"llm_provider": "groq", "models": {"groq": "llama-3.1-8b"}},
    )
    assert resp.status_code == 200
    env_file = tmp_path / ".env"
    assert env_file.exists()
    content = env_file.read_text()
    assert "LLM_PROVIDER" in content and "groq" in content
    assert "GROQ_MODEL" in content and "llama-3.1-8b" in content


def test_update_switches_active_provider(client):
    client.put("/settings", json={"llm_provider": "ollama"})
    resp = client.get("/settings")
    assert resp.json()["llm_provider"] == "ollama"
