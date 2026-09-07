from contextlib import contextmanager

from fastapi.testclient import TestClient

from app.core.chunks import TextChunk
from app.core.vectorstore import RetrievedChunk
from app.dependencies import get_user_llm, get_user_vectorstore
from app.main import app


class FakeLLM:
    def is_configured(self) -> bool:
        return True

    def complete(self, question, chunks, history=None, max_history_turns=6) -> str:
        return "This is a fake grounded answer."


class _FakeStore:
    def __init__(self, chunks=None):
        self._chunks = chunks

    def query(self, text, top_k=4, where=None):
        return self._chunks or []


@contextmanager
def _authed(store, client):
    app.dependency_overrides[get_user_llm] = lambda: FakeLLM()
    app.dependency_overrides[get_user_vectorstore] = lambda: store
    yield client
    app.dependency_overrides.pop(get_user_llm, None)
    app.dependency_overrides.pop(get_user_vectorstore, None)


def test_health_public(plain_client):
    resp = plain_client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_chat_requires_auth(plain_client):
    resp = plain_client.post("/chat", json={"question": "hello"})
    assert resp.status_code == 401


def test_chat_returns_grounded_answer(client):
    store = _FakeStore(
        [RetrievedChunk("The refund window is 30 days.", {"filename": "policy.txt", "page": 2})]
    )
    with _authed(store, client):
        resp = client.post("/chat", json={"question": "What is the refund window?"})
    assert resp.status_code == 200
    body = resp.json()
    assert "grounded" in body["answer"]
    assert len(body["sources"]) == 1
    assert body["sources"][0]["filename"] == "policy.txt"
    assert body["session_id"]


def test_chat_no_context(client):
    with _authed(_FakeStore(), client):
        resp = client.post("/chat", json={"question": "anything at all"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["sources"] == []
    assert "could not find" in body["answer"]


def test_chat_persists_to_conversation(client):
    with _authed(_FakeStore(), client):
        first = client.post("/chat", json={"question": "What is the refund window?"}).json()
        second = client.post(
            "/chat",
            json={"question": "Any exceptions?", "session_id": first["session_id"]},
        ).json()
        sessions = client.get("/chat/sessions").json()
    assert len(sessions) == 1
    assert sessions[0]["id"] == first["session_id"]
    assert sessions[0]["message_count"] == 4
    assert second["session_id"] == first["session_id"]

    msgs = client.get(f"/chat/sessions/{first['session_id']}/messages").json()
    roles = [m["role"] for m in msgs]
    assert roles == ["user", "assistant", "user", "assistant"]


def test_documents_requires_auth(plain_client):
    assert plain_client.get("/documents").status_code == 401
    assert plain_client.get("/settings").status_code == 401


class _FailingLLM:
    def is_configured(self) -> bool:
        return True

    def complete(self, question, chunks, history=None, max_history_turns=6) -> str:
        raise Exception(
            "429 RESOURCE_EXHAUSTED. Quota exceeded for metric "
            "generativelanguage.googleapis.com/generate_content_free_tier_requests"
        )


def test_chat_quota_error_is_friendly(client):
    from app.core.failover import is_quota_error

    store = _FakeStore([RetrievedChunk("token", {"filename": "policy.txt"})])
    with _authed(store, client):
        app.dependency_overrides[get_user_llm] = lambda: _FailingLLM()
        try:
            resp = client.post("/chat", json={"question": "hello"})
        finally:
            app.dependency_overrides[get_user_llm] = lambda: FakeLLM()
    assert resp.status_code == 429
    assert "rate-limited" in resp.json()["detail"]

    assert is_quota_error(Exception("429 quota exceeded"))
    assert is_quota_error(Exception("RESOURCE_EXHAUSTED"))
    assert not is_quota_error(Exception("boom"))
