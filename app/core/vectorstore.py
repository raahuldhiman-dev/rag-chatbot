from dataclasses import dataclass
from typing import Optional

import chromadb

from .chunks import TextChunk


@dataclass
class RetrievedChunk:
    text: str
    metadata: dict
    score: Optional[float] = None


class VectorStore:
    def __init__(self, path: str, embedding_function, collection: str = "documents"):
        # We embed texts ourselves and hand Chroma ready-made vectors. This
        # avoids Chroma's version-specific `embedding_function` collection
        # parameter (its API changed across chromadb releases) and guarantees
        # the same embedder is used for every tenant/collection.
        settings = chromadb.config.Settings(anonymized_telemetry=False)
        client = chromadb.PersistentClient(path=path, settings=settings)
        self._embedding_function = embedding_function
        self._collection = client.get_or_create_collection(
            name=collection,
            metadata={"hnsw:space": "cosine"},
        )
        self._dim: Optional[int] = None

    @property
    def embedding_dim(self) -> Optional[int]:
        """Dimension of the vectors actually stored in this collection.

        The dimension is resolved from persisted collection metadata first,
        then sampled from a stored vector, then recorded so it is stable for
        startup migrations.
        """
        if self._dim is not None:
            return self._dim
        meta = self._collection.metadata or {}
        if meta.get("embedding_dim"):
            self._dim = int(meta["embedding_dim"])
            return self._dim
        if self._collection.count() == 0:
            return None
        try:
            result = self._collection.get(include=["embeddings"], limit=1)
        except Exception:
            return None
        result = self._collection.get(include=["embeddings"], limit=1)
        emb = result.get("embeddings")
        if emb is not None and len(emb):
            self._dim = len(emb[0])
            try:
                self._collection.modify(
                    metadata={**dict(meta), "embedding_dim": self._dim}
                )
            except Exception:
                pass
        return self._dim

    def _embed(self, texts: list[str]):
        if self._embedding_function is None:
            return None
        return self._embedding_function(texts)

    def upsert_document(self, doc_id: str, chunks: list[TextChunk]) -> None:
        if not chunks:
            return
        texts = [c.text for c in chunks]
        embeddings = self._embed(texts)
        kwargs = {} if embeddings is None else {"embeddings": embeddings}
        self._collection.upsert(
            ids=[f"{doc_id}::{c.index}" for c in chunks],
            documents=texts,
            metadatas=[
                {"doc_id": doc_id, "chunk_index": c.index, **c.metadata} for c in chunks
            ],
            **kwargs,
        )

    def query(
        self, text: str, top_k: int = 4, where: Optional[dict] = None
    ) -> list[RetrievedChunk]:
        count = self._collection.count()
        if count == 0:
            return []
        n_results = min(top_k, count)
        embeddings = self._embed([text])
        kwargs = {} if embeddings is None else {"query_embeddings": embeddings}
        result = self._collection.query(
            n_results=n_results, where=where, **kwargs
        )
        ids = result["ids"][0]
        documents = result["documents"][0]
        metadatas = result["metadatas"][0] or []
        distances = result.get("distances")
        scores = distances[0] if distances else [None] * len(ids)
        return [
            RetrievedChunk(
                text=documents[i],
                metadata=metadatas[i] or {},
                score=scores[i],
            )
            for i in range(len(ids))
        ]

    def list_documents(self) -> list[dict]:
        result = self._collection.get(include=["metadatas"])
        counts: dict[str, int] = {}
        filenames: dict[str, str] = {}
        for meta in result["metadatas"] or []:
            doc_id = meta["doc_id"]
            counts[doc_id] = counts.get(doc_id, 0) + 1
            filenames.setdefault(doc_id, meta.get("filename", doc_id))
        return [
            {"doc_id": d, "filename": filenames[d], "chunk_count": counts[d]}
            for d in counts
        ]

    def delete_document(self, doc_id: str) -> None:
        self._collection.delete(where={"doc_id": doc_id})
