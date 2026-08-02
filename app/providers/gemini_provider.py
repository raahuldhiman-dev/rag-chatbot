from typing import Optional

from ..config import settings
from ..core.generator import build_prompt_parts
from ..core.vectorstore import RetrievedChunk
from .base import LLMProvider

_ROLE_MAP = {"user": "user", "assistant": "model"}


class GeminiProvider(LLMProvider):
    name = "gemini"
    display_name = "Google Gemini"

    def __init__(self, api_key: str, model: str, temperature: float = 0.2):
        self._import_error = None
        self.client = None
        if api_key:
            try:
                from google import genai
                from google.genai import types

                # HttpOptions.timeout is in milliseconds; bound it so a slow
                # call cannot block the worker indefinitely.
                self.client = genai.Client(
                    api_key=api_key,
                    http_options=types.HttpOptions(timeout=settings.llm_timeout_seconds * 1000),
                )
            except ImportError as exc:
                self._import_error = "google-genai is not installed (pip install google-genai)"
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
                self._import_error or "Gemini API key is not configured"
            )
        from google import genai

        parts = build_prompt_parts(question, chunks, history, max_history_turns)
        contents = []
        for turn in parts["history"]:
            role = _ROLE_MAP.get(turn.get("role", "user"), "user")
            contents.append({"role": role, "parts": [{"text": turn.get("content", "")}]})
        contents.append({"role": "user", "parts": [{"text": parts["user"]}]})
        response = self.client.models.generate_content(
            model=self.model,
            contents=contents,
            config=genai.types.GenerateContentConfig(
                system_instruction=parts["system"],
                temperature=self.temperature,
            ),
        )
        return response.text or ""
