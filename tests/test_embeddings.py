from app.core.embeddings import OpenAIEmbedder, build_embedding_function


def test_build_embedding_function_with_key_uses_openai():
    ef = build_embedding_function("sk-test", "text-embedding-3-small")
    assert isinstance(ef, OpenAIEmbedder)


def test_build_embedding_function_without_key_uses_local():
    ef = build_embedding_function("", "text-embedding-3-small")
    assert not isinstance(ef, OpenAIEmbedder)
    assert callable(ef)


def test_build_embedding_function_whitespace_key_counts_as_missing():
    ef = build_embedding_function("   ", "text-embedding-3-small")
    assert not isinstance(ef, OpenAIEmbedder)
    assert callable(ef)
