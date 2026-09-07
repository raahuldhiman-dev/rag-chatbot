"""Long-term memory helpers.

Memories are user-scoped facts stored in the `user_memories` table with a local
(384-d) vector for similarity retrieval. Retrieval is cosine similarity against
the question embedding with a substring fallback for exact mentions.
"""

import json
import logging

from sqlalchemy import delete as sqla_delete, func
from sqlalchemy.orm import Session

from .embeddings import build_embedding_function

logger = logging.getLogger("ragchat.memory")

RELEVANCE_THRESHOLD = 0.28
TOP_K = 3

_embedder = None


def _get_embedder():
    global _embedder
    if _embedder is None:
        _embedder = build_embedding_function()
    return _embedder


def _embed(text: str):
    try:
        vec = _get_embedder()([text])[0]
        if vec is None:
            return None
        return [float(x) for x in vec]
    except Exception:
        logger.exception("Embedding failed for memory text")
        return None


def _load_embedding(raw: str | None):
    if not raw:
        return None
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        return None


def _cosine(a, b):
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = sum(x * x for x in a) ** 0.5
    nb = sum(x * x for x in b) ** 0.5
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


def _memory_dict(row) -> dict:
    return {
        "id": row.id,
        "memory": row.memory,
        "created_at": row.created_at.isoformat() if row.created_at else None,
    }


def add_memory(db: Session, user_id: int, memory: str) -> int | None:
    """Store a memory, deduplicating case-insensitive near-identical text."""
    from ..db import UserMemory

    text = memory.strip()
    if not text:
        return None
    existing = (
        db.query(UserMemory.id)
        .filter(
            UserMemory.user_id == user_id,
            func.lower(UserMemory.memory) == text.lower(),
        )
        .first()
    )
    if existing is not None:
        return existing[0]
    vec = _embed(text)
    row = UserMemory(
        user_id=user_id,
        memory=text,
        embedding=json.dumps(vec) if vec else None,
    )
    db.add(row)
    db.commit()
    return row.id


def list_memories(db: Session, user_id: int) -> list[dict]:
    from ..db import UserMemory

    rows = (
        db.query(UserMemory)
        .filter(UserMemory.user_id == user_id)
        .order_by(UserMemory.created_at.desc())
        .all()
    )
    return [_memory_dict(r) for r in rows]


def clear_memories(db: Session, user_id: int) -> int:
    from ..db import UserMemory

    result = db.execute(sqla_delete(UserMemory).where(UserMemory.user_id == user_id))
    return result.rowcount or 0


def delete_memory(db: Session, user_id: int, memory_id: int) -> bool:
    from ..db import UserMemory

    row = (
        db.query(UserMemory)
        .filter(UserMemory.id == memory_id, UserMemory.user_id == user_id)
        .first()
    )
    if row is None:
        return False
    db.delete(row)
    return True


def delete_memory_by_text(db: Session, user_id: int, text: str) -> int:
    """Delete memories whose text matches, case-insensitively."""
    from ..db import UserMemory

    needle = text.strip().lower()
    if not needle:
        return 0
    rows = (
        db.query(UserMemory)
        .filter(UserMemory.user_id == user_id)
        .all()
    )
    removed = 0
    for r in rows:
        if needle in r.memory.lower():
            db.delete(r)
            removed += 1
    return removed


_SUMMARY_PROMPT = (
    "Summarize this conversation in a few short bullet points: the key facts, "
    "decisions, preferences, and anything the user asked to remember. Keep it "
    "under 90 words. Start from the previous summary and only update or extend "
    "it with what changed. Output plain text only."
)


def summary_messages(history: list[dict], previous_summary: str | None = None) -> list[dict]:
    """Messages that ask the LLM to fold a conversation into a rolling summary."""
    messages = [{"role": "system", "content": _SUMMARY_PROMPT}]
    if previous_summary:
        messages.append(
            {"role": "user", "content": f"Previous summary:\n{previous_summary}"}
        )
    transcript = "\n".join(f"{m['role']}: {m['content']}" for m in history)
    messages.append(
        {"role": "user", "content": f"Conversation transcript:\n\n{transcript}\n\nSummary:"}
    )
    return messages


def maybe_summarize_session(db: Session, session, llm, max_turns: int) -> bool:
    """Fold a long session into its rolling summary (best effort)."""
    turns = list(session.messages)
    if len(turns) <= max_turns:
        return False
    if not getattr(llm, "is_configured", lambda: False)():
        return False
    history = [{"role": m.role, "content": m.content} for m in turns]
    try:
        summary = llm.complete_freeform(summary_messages(history, session.summary))
    except Exception:
        logger.warning("Conversation summarization skipped (provider error)", exc_info=True)
        return False
    text = (summary or "").strip()
    if not text:
        return False
    session.summary = text[:4000]
    db.commit()
    return True


_MEMORY_SYSTEM = (
    "You are a helpful assistant with long-term memory of facts the user asked "
    "you to remember, plus a rolling summary of past conversations. Answer using "
    "ONLY the remembered facts and summary below. If they do not cover the "
    "question, say you don't have that information memorized. Be concise."
)


def memory_answer_messages(context_notes: list[str], question: str) -> list[dict]:
    return [
        {"role": "system", "content": _MEMORY_SYSTEM},
        {"role": "user", "content": "\n".join(context_notes)},
        {"role": "user", "content": question},
    ]


def relevant_memories(db: Session, user_id: int, question: str, top_k: int = TOP_K) -> list[dict]:
    """Rank the user's memories against the question by cosine similarity.

    A memory that is a verbatim substring of the question always ranks first
    so exact "remember that X" style echoes are surfaced reliably.
    """
    from ..db import UserMemory

    rows = (
        db.query(UserMemory)
        .filter(UserMemory.user_id == user_id)
        .all()
    )
    if not rows:
        return []
    q = question.strip().lower()
    q_vec = _embed(q)
    scored: list[tuple[float, int, dict]] = []
    for r in rows:
        score = 1.0 if r.memory.lower() in q else 0.0
        if score == 0.0 and q_vec is not None:
            m_vec = _load_embedding(r.embedding)
            score = _cosine(m_vec, q_vec)
        if score >= RELEVANCE_THRESHOLD:
            scored.append((score, r.id, _memory_dict(r)))
    scored.sort(key=lambda t: (-t[0], t[1]))
    return [item for _, _, item in scored[:top_k]]