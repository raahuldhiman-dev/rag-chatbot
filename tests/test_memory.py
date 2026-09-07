import json

import pytest
from fastapi.testclient import TestClient

from app.dependencies import get_user_llm, get_user_vectorstore
from app.main import app


class _FakeStore:
    def __init__(self, chunks=None):
        self._chunks = chunks or []

    def query(self, text, top_k=4, where=None):
        return self._chunks


class _FakeLLM:
    def __init__(self):
        self.history_calls = []
        self.freeform_calls = []

    def is_configured(self) -> bool:
        return True

    def complete(self, question, chunks, history=None, max_history_turns=6) -> str:
        self.history_calls.append(history)
        return "Grounded answer."

    def complete_freeform(self, messages) -> str:
        self.freeform_calls.append(messages)
        return "Memory-only answer."


class _SummarizingLLM:
    def __init__(self):
        self.freeform_calls = []

    def is_configured(self) -> bool:
        return True

    def complete(self, question, chunks, history=None, max_history_turns=6) -> str:
        return "Answer."

    def complete_freeform(self, messages) -> str:
        self.freeform_calls.append(messages)
        return "Rolled summary."


@pytest.fixture()
def _memory_deps():
    llm = _FakeLLM()
    from app.core.vectorstore import RetrievedChunk

    store = _FakeStore(
        [RetrievedChunk(text="Budget note", metadata={"filename": "budget.txt", "page": 1, "doc_id": "d1"})]
    )
    app.dependency_overrides[get_user_llm] = lambda: llm
    app.dependency_overrides[get_user_vectorstore] = lambda: store
    yield llm, store
    app.dependency_overrides.pop(get_user_llm, None)
    app.dependency_overrides.pop(get_user_vectorstore, None)


def test_memory_crud(client):
    post = client.post("/memory", json={"memory": " favorite color is blue"})
    assert post.status_code == 201, post.text
    m1 = post.json()
    assert m1["memory"] == "favorite color is blue"

    lst = client.get("/memory").json()
    assert len(lst) == 1
    assert lst[0]["id"] == m1["id"]

    del1 = client.delete(f"/memory/{m1['id']}")
    assert del1.status_code == 204

    lst2 = client.get("/memory").json()
    assert lst2 == []


def test_memory_dedup(client):
    r1 = client.post("/memory", json={"memory": "likes dogs"}).json()
    r2 = client.post("/memory", json={"memory": "likes dogs"}).json()
    assert r1["id"] == r2["id"]
    assert len(client.get("/memory").json()) == 1


def test_memory_clear(client):
    client.post("/memory", json={"memory": "A"})
    client.post("/memory", json={"memory": "B"})
    assert len(client.get("/memory").json()) == 2

    resp = client.delete("/memory")
    assert resp.status_code == 204
    assert client.get("/memory").json() == []


def test_chat_remember_intent(client, _memory_deps):
    resp = client.post("/chat", json={"question": "remember that my name is Rahul"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["saved_memory"] == "my name is Rahul"
    assert body["memory_count"] == 1

    lst = client.get("/memory").json()
    assert len(lst) == 1
    assert lst[0]["memory"] == "my name is Rahul"


def test_chat_forget_intent(client, _memory_deps):
    m = client.post("/memory", json={"memory": "my name is Rahul"}).json()
    resp = client.post("/chat", json={"question": "forget that my name is Rahul"})
    assert resp.status_code == 200
    assert "forgot" in resp.json()["answer"].lower()
    assert client.get("/memory").json() == []


def test_chat_memory_ask_intent_empty(client, _memory_deps):
    resp = client.post("/chat", json={"question": "what do you remember?"})
    assert resp.status_code == 200
    assert "don't remember anything" in resp.json()["answer"].lower()


def test_chat_memory_ask_intent_filled(client, _memory_deps):
    client.post("/memory", json={"memory": "favorite color is green"})
    resp = client.post("/chat", json={"question": "what do you remember?"})
    body = resp.json()
    assert "favorite color" in body["answer"].lower()


def test_memory_prefix_captured(client, _memory_deps):
    llm, _ = _memory_deps
    client.post("/memory", json={"memory": "budget is 50k"})
    resp = client.post("/chat", json={"question": "What is the budget?"})
    assert resp.status_code == 200
    assert llm.history_calls, "LLM.complete should have been called"
    history = llm.history_calls[-1]
    prefix = history[0]
    assert prefix["role"] == "user"
    assert "budget is 50k" in prefix["content"]
    assert llm.history_calls[-1][1:] == [] or len(llm.history_calls[-1]) >= 2


def test_memory_only_answer(client):
    """No document match but a relevant memory: answer from memory, not the no-context line."""
    llm = _FakeLLM()
    empty_store = _FakeStore()
    app.dependency_overrides[get_user_llm] = lambda: llm
    app.dependency_overrides[get_user_vectorstore] = lambda: empty_store
    try:
        client.post("/memory", json={"memory": "budget is 50k"})
        resp = client.post("/chat", json={"question": "What is the budget?"})
        assert resp.status_code == 200
        body = resp.json()
        assert body["answer"] == "Memory-only answer."
        assert body["sources"] == []
        assert not llm.history_calls, "document path should not run"
        assert llm.freeform_calls, "memory-only path should call the LLM"
        joined = " ".join(m["content"] for m in llm.freeform_calls[0])
        assert "budget is 50k" in joined
    finally:
        app.dependency_overrides.pop(get_user_llm, None)
        app.dependency_overrides.pop(get_user_vectorstore, None)


def test_summarize_trigger(client, monkeypatch):
    from app.config import settings

    orig = settings.max_history_turns
    settings.max_history_turns = 2
    try:
        summarizer = _SummarizingLLM()
        from app.core.vectorstore import RetrievedChunk

        store = _FakeStore(
            [RetrievedChunk(text="tok", metadata={"filename": "f.txt", "page": 1, "doc_id": "d1"})]
        )
        app.dependency_overrides[get_user_llm] = lambda: summarizer
        app.dependency_overrides[get_user_vectorstore] = lambda: store
        try:
            r1 = client.post("/chat", json={"question": "First?"})
            sid = r1.json()["session_id"]
            for i in range(3):
                client.post(
                    "/chat",
                    json={"question": f"Turn {i}?", "session_id": sid},
                )
            assert summarizer.freeform_calls, "summarize should have been called"
            from app.db import ChatSession, SessionLocal

            db = SessionLocal()
            try:
                session = db.get(ChatSession, sid)
                assert session.summary, "session.summary should be set"
            finally:
                db.close()
        finally:
            app.dependency_overrides.pop(get_user_llm, None)
            app.dependency_overrides.pop(get_user_vectorstore, None)
    finally:
        settings.max_history_turns = orig
