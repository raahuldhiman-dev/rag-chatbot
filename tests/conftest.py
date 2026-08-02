import os
import sys
import tempfile
from pathlib import Path

import pytest

_TESTS_DIR = str(Path(__file__).resolve().parent)
_ROOT_DIR = str(Path(__file__).resolve().parents[1])
sys.path.insert(0, _ROOT_DIR)
sys.path.insert(0, _TESTS_DIR)

# Isolate all persistence from any real/development data BEFORE app import.
TEST_DATA = tempfile.mkdtemp(prefix="rag-test-")
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DATA}/app.db"
os.environ["CHROMA_PATH"] = os.path.join(TEST_DATA, "chroma")
os.environ["UPLOADS_DIR"] = os.path.join(TEST_DATA, "uploads")
os.environ["SECRET_KEY"] = "test-secret-key"

from fake_embeddings import HashEmbeddingFunction


@pytest.fixture
def fake_embeddings() -> HashEmbeddingFunction:
    return HashEmbeddingFunction()


@pytest.fixture
def store(tmp_path, fake_embeddings):
    from app.core.vectorstore import VectorStore

    return VectorStore(str(tmp_path / "chroma"), fake_embeddings)


class FakeUser:
    def __init__(self, user_id: int = 1):
        self.id = user_id
        self.email = f"user{user_id}@example.com"
        self.name = f"User {user_id}"


@pytest.fixture
def client():
    """TestClient with an authenticated, persisted user (FKs are enforced)."""
    from fastapi.testclient import TestClient

    from app.db import SessionLocal, User
    from app.dependencies import get_current_user
    from app.main import app

    _counter[0] += 1
    db = SessionLocal()
    try:
        user = User(
            email=f"user{_counter[0]}@example.com",
            name=f"User {_counter[0]}",
            auth_provider="test",
            provider_subject=str(_counter[0]),
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    finally:
        db.close()
    app.dependency_overrides[get_current_user] = lambda: user
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def plain_client():
    from fastapi.testclient import TestClient

    from app.main import app

    app.dependency_overrides.clear()
    yield TestClient(app)
    app.dependency_overrides.clear()


_counter = [0]
