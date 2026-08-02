import sys
from pathlib import Path

import pytest

_tests_dir = str(Path(__file__).resolve().parent)
_root_dir = str(Path(__file__).resolve().parents[1])
sys.path.insert(0, _root_dir)
sys.path.insert(0, _tests_dir)

from fake_embeddings import HashEmbeddingFunction


@pytest.fixture
def fake_embeddings() -> HashEmbeddingFunction:
    return HashEmbeddingFunction()


@pytest.fixture
def store(tmp_path, fake_embeddings):
    from app.core.vectorstore import VectorStore

    return VectorStore(str(tmp_path / "chroma"), fake_embeddings)
