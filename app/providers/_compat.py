from typing import Optional

from openai import OpenAI

from ..config import settings
from ..core.generator import build_prompt_parts
from ..core.vectorstore import RetrievedChunk
from .base import LLMProvider


class OpenAICompatibleProvider(LLMProvider):
    base_url: Optional[str] = None

    def __init__(self, api_key: str, model: str, temperature: float = 0.2):
        # Bounded timeouts + single retry keep a bad key or a slow provider from
        # blocking the (single) worker for the SDK's default 10 minutes.
        self.client = (
            OpenAI(
                api_key=api_key,
                base_url=self.base_url,
                timeout=settings.llm_timeout_seconds,
                max_retries=1,
            )
            if api_key
            else None
        )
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
        parts = build_prompt_parts(question, chunks, history, max_history_turns)
        messages = [{"role": "system", "content": parts["system"]}]
        messages.extend(parts["history"])
        messages.append({"role": "user", "content": parts["user"]})
        return self.complete_freeform(messages)

    def complete_freeform(self, messages: list[dict]) -> str:
        if not self.client:
            raise RuntimeError(f"{self.display_name} API key is not configured")
        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=self.temperature,
        )
        return response.choices[0].message.content or ""
