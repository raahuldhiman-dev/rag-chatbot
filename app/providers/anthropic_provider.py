from typing import Optional

from ..config import settings
from ..core.generator import build_prompt_parts
from ..core.vectorstore import RetrievedChunk
from .base import LLMProvider


class AnthropicProvider(LLMProvider):
    name = "anthropic"
    display_name = "Anthropic Claude"

    def __init__(self, api_key: str, model: str, temperature: float = 0.2):
        self._import_error = None
        self.client = None
        if api_key:
            try:
                from anthropic import Anthropic

                self.client = Anthropic(
                    api_key=api_key,
                    timeout=settings.llm_timeout_seconds,
                    max_retries=1,
                )
            except ImportError as exc:
                self._import_error = "anthropic is not installed (pip install anthropic)"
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
            raise RuntimeError(
                self._import_error or "Anthropic API key is not configured"
            )
        parts = build_prompt_parts(question, chunks, history, max_history_turns)
        messages = []
        for turn in parts["history"]:
            role = turn.get("role", "user")
            if role not in ("user", "assistant"):
                role = "user"
            messages.append({"role": role, "content": turn.get("content", "")})
        messages.append({"role": "user", "content": parts["user"]})
        response = self.client.messages.create(
            model=self.model,
            system=parts["system"],
            max_tokens=1024,
            temperature=self.temperature,
            messages=messages,
        )
        return "".join(
            block.text for block in response.content if getattr(block, "type", "") == "text"
        )
