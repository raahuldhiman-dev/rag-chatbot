from typing import Optional

from openai import OpenAI

from ..core.generator import build_prompt_parts
from ..core.vectorstore import RetrievedChunk
from .base import LLMProvider


class OpenAICompatibleProvider(LLMProvider):
    base_url: Optional[str] = None

    def __init__(self, api_key: str, model: str, temperature: float = 0.2):
        self.client = OpenAI(api_key=api_key, base_url=self.base_url) if api_key else None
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
            raise RuntimeError(f"{self.display_name} API key is not configured")
        parts = build_prompt_parts(question, chunks, history, max_history_turns)
        messages = [{"role": "system", "content": parts["system"]}]
        messages.extend(parts["history"])
        messages.append({"role": "user", "content": parts["user"]})
        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=self.temperature,
        )
        return response.choices[0].message.content or ""
