"""Generate suggested questions from full document content using the LLM.

The questions are used to seed the chat welcome screen with context-aware
starter prompts right after a document is uploaded. Generation is best-effort:
if no provider is configured, or the provider call fails, we return an empty
list and the UI falls back to generic prompts.
"""
import json
import re

from ..providers.base import LLMProvider

# Ask only for a JSON array so we can parse deterministically. The model is
# told to read the *whole* document, not just a leading excerpt.
_PROMPT = (
    "You analyze documents and suggest questions a user would want to ask about "
    "them. Read the entire document content provided and return exactly {n} "
    "distinct, high-value questions that can be answered from this content. "
    "Mix them: some about the document's purpose, some about key details or "
    "numbers, some deeper or analytical. "
    "Return ONLY a JSON array of strings, like: [\"Question one\", \"Question two\"]."
)

_MAX_CONTENT_CHARS = 8000


def generate_suggested_questions(
    llm: LLMProvider,
    text: str,
    n: int = 4,
) -> list[str]:
    if not text or not text.strip():
        return []
    if llm is None or not getattr(llm, "is_configured", lambda: False)():
        return []
    try:
        content = text.strip()[:_MAX_CONTENT_CHARS]
        user = f"Document content:\n\n{content}\n\nSuggested questions:"
        messages = [
            {"role": "system", "content": _PROMPT.format(n=n)},
            {"role": "user", "content": user},
        ]
        raw = llm.complete_freeform(messages)
    except Exception:
        return []
    return _parse_questions(raw, n)


def _parse_questions(raw: str, n: int) -> list[str]:
    out: list[str] = []
    cleaned = _strip_fences((raw or "").strip())
    if not cleaned:
        return out

    try:
        data = json.loads(cleaned)
        if isinstance(data, str):
            cleaned = data.strip()
            data = None
        elif isinstance(data, list):
            out = [str(q).strip() for q in data if isinstance(q, str) and q.strip()]
    except (ValueError, TypeError):
        data = None

    # Model wrapped the array in text or a snippet.
    if not out and ("[" in cleaned and "]" in cleaned):
        array = cleaned[cleaned.index("["): cleaned.rindex("]") + 1]
        try:
            out = [str(q).strip() for q in json.loads(array) if isinstance(q, str) and q.strip()]
        except (ValueError, TypeError):
            out = []

    # Last resort: one question per line, stripping list markers. Only keep
    # lines that read like questions so preamble noise is ignored.
    if not out:
        interrogative = re.compile(
            r"^(what|who|whom|whose|which|where|when|why|how|can|could|will|would|"
            r"should|shall|do|does|did|doesn't|is|are|was|were|has|have|had)\b",
            re.IGNORECASE,
        )
        for line in cleaned.splitlines():
            line = line.strip()
            line = re.sub(r"^[\d\-\*•]+[).]?\s*", "", line).strip()
            if not line:
                continue
            if line.endswith("?") or interrogative.match(line):
                out.append(line)

    seen: set[str] = set()
    result: list[str] = []
    for q in out:
        if q and q not in seen:
            seen.add(q)
            result.append(q)
        if len(result) >= n:
            break
    return result


def _strip_fences(text: str) -> str:
    return re.sub(r"```[^\n]*\n?|\n?```", "", text).strip()