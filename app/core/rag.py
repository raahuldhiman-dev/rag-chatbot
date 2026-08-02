from typing import Optional

from ..providers.base import LLMProvider
from .vectorstore import VectorStore

NO_CONTEXT_MESSAGE = (
    "I could not find any relevant context for that question in the uploaded documents."
)


def answer_question(
    vectorstore: VectorStore,
    llm: LLMProvider,
    question: str,
    top_k: int = 4,
    history: Optional[list[dict]] = None,
    max_history_turns: int = 6,
) -> dict:
    chunks = vectorstore.query(question, top_k=top_k)
    if not chunks:
        return {"answer": NO_CONTEXT_MESSAGE, "sources": []}
    answer = llm.complete(question, chunks, history=history, max_history_turns=max_history_turns)
    sources = [
        {
            "doc_id": c.metadata.get("doc_id"),
            "filename": c.metadata.get("filename"),
            "page": c.metadata.get("page"),
            "snippet": c.text[:200],
        }
        for c in chunks
    ]
    return {"answer": answer, "sources": sources}
