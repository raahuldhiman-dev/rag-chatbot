from typing import Optional

from openai import OpenAI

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


def build_messages(
    question: str,
    chunks: list[RetrievedChunk],
    history: Optional[list[dict]] = None,
    max_history_turns: int = 6,
) -> list[dict]:
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    if history:
        messages.extend(history[-max_history_turns:])
    user = f"Document excerpts:\n\n{build_context(chunks)}\n\nQuestion: {question}"
    messages.append({"role": "user", "content": user})
    return messages


class LLMClient:
    def __init__(self, api_key: str, model: str, temperature: float = 0.2):
        self.client = OpenAI(api_key=api_key) if api_key else None
        self.model = model
        self.temperature = temperature

    def is_configured(self) -> bool:
        return self.client is not None

    def complete(
        self,
        question: str,
        chunks: list[RetrievedChunk],
        history: Optional[list[dict]] = None,
        max_history_turns: int = 6,
    ) -> str:
        if not self.client:
            raise RuntimeError("OpenAI API key is not configured")
        response = self.client.chat.completions.create(
            model=self.model,
            messages=build_messages(question, chunks, history, max_history_turns),
            temperature=self.temperature,
        )
        return response.choices[0].message.content or ""
