from chromadb.utils.embedding_functions import OpenAIEmbeddingFunction

from app.core.embeddings import build_embedding_function


def test_build_embedding_function_with_key_uses_openai():
    ef = build_embedding_function("sk-test", "text-embedding-3-small")
    assert isinstance(ef, OpenAIEmbeddingFunction)


def test_build_embedding_function_without_key_uses_local():
    ef = build_embedding_function("", "text-embedding-3-small")
    assert not isinstance(ef, OpenAIEmbeddingFunction)
    assert callable(ef)


def test_build_embedding_function_whitespace_key_counts_as_missing():
    ef = build_embedding_function("   ", "text-embedding-3-small")
    assert not isinstance(ef, OpenAIEmbeddingFunction)
    assert callable(ef)
