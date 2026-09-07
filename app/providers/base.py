from typing import Optional

from ..core.generator import build_prompt_parts
from ..core.vectorstore import RetrievedChunk


class LLMProvider:
    name: str = "base"
    display_name: str = "Base"

    def is_configured(self) -> bool:
        raise NotImplementedError

    def complete(
        self,
        question: str,
        chunks: list[RetrievedChunk],
        history: Optional[list[dict]] = None,
        max_history_turns: int = 6,
    ) -> str:
        raise NotImplementedError

    def complete_freeform(
        self,
        messages: list[dict],
    ) -> str:
        raise NotImplementedError
