from app.core.embeddings import DEFAULT_EMBEDDING_DIM, build_embedding_function


def test_build_embedding_function_always_local():
    ef = build_embedding_function()
    assert callable(ef)


def test_build_embedding_function_with_key_still_local():
    ef = build_embedding_function("sk-test", "text-embedding-3-small")
    assert callable(ef)


def test_embedding_dim_is_local_transformer_size():
    assert DEFAULT_EMBEDDING_DIM == 384


def test_embedding_produces_384_dim_vectors():
    from app.core.vectorstore import VectorStore

    ef = build_embedding_function()
    vecs = ef(["hello world"])
    assert len(vecs) == 1
    assert len(vecs[0]) == DEFAULT_EMBEDDING_DIM
