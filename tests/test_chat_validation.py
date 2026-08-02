from contextlib import contextmanager

from app.config import settings
from app.dependencies import get_user_llm, get_user_vectorstore
from app.main import app


class _FakeStore:
    def query(self, text, top_k=4, where=None):
        return []


class _FakeLLM:
    def is_configured(self) -> bool:
        return True

    def complete(self, question, chunks, history=None, max_history_turns=6) -> str:
        return "fake"


@contextmanager
def _authed(client):
    app.dependency_overrides[get_user_llm] = lambda: _FakeLLM()
    app.dependency_overrides[get_user_vectorstore] = lambda: _FakeStore()
    yield client
    app.dependency_overrides.pop(get_user_llm, None)
    app.dependency_overrides.pop(get_user_vectorstore, None)


def test_chat_rejects_blank_question(client):
    with _authed(client):
        resp = client.post("/chat", json={"question": "   "})
    assert resp.status_code == 422


def test_chat_rejects_overlong_question(client):
    with _authed(client):
        resp = client.post("/chat", json={"question": "x" * (settings.max_question_chars + 1)})
    assert resp.status_code == 422


def test_chat_rate_limit_returns_429(client):
    with _authed(client):
        statuses = [
            client.post("/chat", json={"question": f"q {i}"}).status_code for i in range(22)
        ]
    assert statuses.count(429) >= 1
    assert statuses[-1] == 429
