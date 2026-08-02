from app.core.chunks import TextChunk


def test_upsert_and_query(store):
    chunks = [
        TextChunk(
            "The quick brown fox jumps over the lazy dog.",
            0,
            {"filename": "a.txt", "page": 1},
        )
    ]
    store.upsert_document("doc1", chunks)
    results = store.query("brown fox", top_k=1)
    assert len(results) == 1
    assert results[0].text == chunks[0].text
    assert results[0].metadata["doc_id"] == "doc1"
    assert results[0].metadata["page"] == 1


def test_query_empty_store(store):
    assert store.query("nothing here", top_k=4) == []


def test_delete_document(store):
    store.upsert_document("doc1", [TextChunk("alpha beta gamma", 0)])
    assert store.list_documents() != []
    store.delete_document("doc1")
    assert store.query("alpha", top_k=4) == []
    assert store.list_documents() == []
