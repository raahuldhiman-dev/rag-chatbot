from fastapi.testclient import TestClient

from app.core.chunks import TextChunk
from app.dependencies import get_llm, get_vectorstore
from app.main import app


class FakeLLM:
    def is_configured(self) -> bool:
        return True

    def complete(self, question, chunks, history=None, max_history_turns=6) -> str:
        return "This is a fake grounded answer."


def test_health():
    app.dependency_overrides[get_vectorstore] = lambda: _FakeStore()
    client = TestClient(app)
    assert client.get("/health").status_code == 200
    app.dependency_overrides.clear()


class _FakeStore:
    def query(self, text, top_k=4, where=None):
        return []


def test_chat_returns_grounded_answer(store):
    store.upsert_document(
        "doc1",
        [
            TextChunk(
                "The refund window is 30 days.",
                0,
                {"filename": "policy.txt", "page": 2},
            )
        ],
    )
    app.dependency_overrides[get_vectorstore] = lambda: store
    app.dependency_overrides[get_llm] = lambda: FakeLLM()
    client = TestClient(app)
    resp = client.post("/chat", json={"question": "What is the refund window?"})
    assert resp.status_code == 200
    body = resp.json()
    assert "grounded" in body["answer"]
    assert len(body["sources"]) == 1
    assert body["sources"][0]["filename"] == "policy.txt"
    app.dependency_overrides.clear()


def test_chat_no_context(store):
    app.dependency_overrides[get_vectorstore] = lambda: store
    app.dependency_overrides[get_llm] = lambda: FakeLLM()
    client = TestClient(app)
    resp = client.post("/chat", json={"question": "anything at all"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["sources"] == []
    assert "could not find" in body["answer"]
    app.dependency_overrides.clear()
