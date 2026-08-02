"""Run on the server to verify the embedding/chroma path end to end:

    sudo -u dhiman ./venv/bin/python scripts/check_embedder.py

Exits 0 and prints OK if a doc can be embedded, indexed, queried and deleted.
Any failure here means the server's chromadb/embedder is the problem, not the app.
"""

import sys
import tempfile

import chromadb

sys.path.insert(0, ".")

from app.core.chunks import TextChunk  # noqa: E402
from app.core.embeddings import build_embedding_function  # noqa: E402
from app.core.vectorstore import VectorStore  # noqa: E402

print(f"chromadb {chromadb.__version__} at {chromadb.__file__}")

ef = build_embedding_function("", "text-embedding-3-small")
print(f"embedder: {type(ef).__module__}.{type(ef).__name__}")

store = VectorStore(tempfile.mkdtemp(prefix="check-"), ef, collection="documents_check")
store.upsert_document(
    "check1",
    [TextChunk(index=0, text="The refund window is 30 days.", metadata={"filename": "t.txt"})],
)
hits = store.query("how long is the refund window?", top_k=1)
assert hits, "query returned no results"
assert "refund" in hits[0].text.lower(), hits[0].text
assert store.list_documents()[0]["doc_id"] == "check1"
store.delete_document("check1")
assert store.list_documents() == []

print("OK: embed -> upsert -> query -> list -> delete all work")
