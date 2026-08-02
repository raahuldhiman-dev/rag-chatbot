from typing import Optional

from .vectorstore import RetrievedChunk

SYSTEM_PROMPT = (
    "You are a helpful assistant that answers questions using ONLY the provided "
    "document excerpts. Rules:\n"
    "- Base your answer exclusively on the excerpts. Do not use outside knowledge.\n"
    "- If the excerpts do not contain the answer, say you could not find that "
    "information in the documents.\n"
    "- Cite your source for each claim like [filename | p.N], or [filename] when "
    "no page number exists.\n"
    "- Be concise and factual."
)


def build_context(chunks: list[RetrievedChunk]) -> str:
    parts = []
    for i, c in enumerate(chunks):
        page = c.metadata.get("page")
        page_str = f"p.{page}" if page is not None else "no page"
        label = f"{c.metadata.get('filename', 'document')} | {page_str}"
        parts.append(f"Source {i + 1} [{label}]:\n{c.text}")
    return "\n\n".join(parts)


def build_prompt_parts(
    question: str,
    chunks: list[RetrievedChunk],
    history: Optional[list[dict]] = None,
    max_history_turns: int = 6,
) -> dict:
    turns = list(history[-max_history_turns:]) if history else []
    user = f"Document excerpts:\n\n{build_context(chunks)}\n\nQuestion: {question}"
    return {"system": SYSTEM_PROMPT, "history": turns, "user": user}
