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
        client = chromadb.PersistentClient(path=path)
        self._collection = client.get_or_create_collection(
            name=collection,
            embedding_function=embedding_function,
            metadata={"hnsw:space": "cosine"},
        )

    def upsert_document(self, doc_id: str, chunks: list[TextChunk]) -> None:
        if not chunks:
            return
        self._collection.upsert(
            ids=[f"{doc_id}::{c.index}" for c in chunks],
            documents=[c.text for c in chunks],
            metadatas=[
                {"doc_id": doc_id, "chunk_index": c.index, **c.metadata} for c in chunks
            ],
        )

    def query(
        self, text: str, top_k: int = 4, where: Optional[dict] = None
    ) -> list[RetrievedChunk]:
        count = self._collection.count()
        if count == 0:
            return []
        n_results = min(top_k, count)
        result = self._collection.query(
            query_texts=[text], n_results=n_results, where=where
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
