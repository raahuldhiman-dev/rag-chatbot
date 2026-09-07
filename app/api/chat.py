import re

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..config import settings
from ..core import memory as memory_core
from ..core.failover import is_quota_error
from ..core.rag import answer_question
from ..core.ratelimit import chat_limiter
from ..core.vectorstore import VectorStore
from ..db import ChatMessage, ChatSession
from ..dependencies import get_current_user, get_db, get_user_llm, get_user_vectorstore
from ..models.schemas import ChatRequest, ChatResponse

router = APIRouter(tags=["chat"])

_MEMORY_SAVE = re.compile(
    r"\b(?:remember that|remember this|remember:|note that|take note)\b\s*(.+)$",
    re.IGNORECASE,
)
_MEMORY_SAVE_AFTER_REMEMBER = re.compile(
    r"^\s*remember\s+(.+)$", re.IGNORECASE
)
_MEMORY_ASK = re.compile(
    r"\b(?:what do you remember|what do you know about me|do you remember|what are my memories)\b",
    re.IGNORECASE,
)
_MEMORY_FORGET_ALL = re.compile(
    r"\b(?:forget everything|forget all memories|clear your memory|delete all memories)\b",
    re.IGNORECASE,
)
_MEMORY_FORGET = re.compile(
    r"\b(?:forget that|forget:|forget about)\b\s*(.+)$",
    re.IGNORECASE,
)

_REPLACEMENTS = (
    ("so my name is", "my name is"),
    ("that i", "i"),
    ("that my", "my"),
    ("that you", "you"),
    ("that the", "the"),
    ("that we", "we"),
    ("we call you", "you are"),
)


def _clean_memory_text(text: str) -> str:
    t = text.strip().strip(".,;:!?").strip()
    t = re.sub(r"^\s*(please|now|ok(ay)?,?)\s+", "", t, flags=re.IGNORECASE)
    for old, new in _REPLACEMENTS:
        t = re.sub(rf"^{re.escape(old)}\s+", f"{new} ", t, count=1, flags=re.IGNORECASE)
    t = re.sub(r"\s+", " ", t).strip()
    return t[:2000]


def _resolve_session(db: Session, user_id: int, session_id: str | None) -> ChatSession:
    if session_id:
        session = db.get(ChatSession, session_id)
        if session is None or session.user_id != user_id:
            raise HTTPException(status_code=404, detail="Conversation not found")
        return session
    session = ChatSession(user_id=user_id)
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def _respond(
    session: ChatSession,
    answer: str,
    llm=None,
    saved_memory=None,
    memory_count=None,
) -> ChatResponse:
    return ChatResponse(
        answer=answer,
        sources=[],
        session_id=session.id,
        title=session.title,
        provider=getattr(llm, "active_provider", None) if llm else None,
        model=getattr(llm, "active_model", None) if llm else None,
        saved_memory=saved_memory,
        memory_count=memory_count,
    )


@router.post("/chat", response_model=ChatResponse)
def chat(
    req: ChatRequest,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
    store: VectorStore = Depends(get_user_vectorstore),
    llm=Depends(get_user_llm),
) -> ChatResponse:
    question = req.question.strip()
    if not question:
        raise HTTPException(status_code=422, detail="Question cannot be empty")

    if not chat_limiter.allow(str(user.id)):
        raise HTTPException(
            status_code=429,
            detail="Too many requests. Please slow down and try again in a moment.",
        )

    session = _resolve_session(db, user.id, req.session_id)

    # ---- Memory commands (no LLM call for these) ----
    m = _MEMORY_SAVE.search(question) or _MEMORY_SAVE_AFTER_REMEMBER.search(question)
    if m:
        text = _clean_memory_text(m.group(1))
        if text:
            memory_core.add_memory(db, user.id, text)
            count = len(memory_core.list_memories(db, user.id))
            db.add(ChatMessage(session_id=session.id, role="user", content=question))
            answer = f"Got it - I'll remember that{'' if not text else ''}. You can ask me about it anytime."
            db.add(ChatMessage(session_id=session.id, role="assistant", content=answer))
            db.commit()
            db.refresh(session)
            return _respond(session, answer, llm=llm, saved_memory=text, memory_count=count)

    m = _MEMORY_ASK.search(question)
    if m:
        items = memory_core.list_memories(db, user.id)
        db.add(ChatMessage(session_id=session.id, role="user", content=question))
        if not items:
            answer = "I don't remember anything yet. Tell me things with \"remember that ...\" and I'll hold onto them."
        else:
            bullets = "\n".join(f"- {it['memory']}" for it in items)
            answer = f"Here is what I remember about you:\n\n{bullets}"
        db.add(ChatMessage(session_id=session.id, role="assistant", content=answer))
        db.commit()
        db.refresh(session)
        return _respond(session, answer, llm=llm)

    m = _MEMORY_FORGET_ALL.search(question)
    if m:
        removed = memory_core.clear_memories(db, user.id)
        db.add(ChatMessage(session_id=session.id, role="user", content=question))
        answer = f"Done - I cleared {removed} memor{'y' if removed == 1 else 'ies'}." if removed else "There were no memories to clear."
        db.add(ChatMessage(session_id=session.id, role="assistant", content=answer))
        db.commit()
        db.refresh(session)
        return _respond(session, answer, llm=llm)

    m = _MEMORY_FORGET.search(question)
    if m:
        removed = memory_core.delete_memory_by_text(db, user.id, m.group(1))
        db.add(ChatMessage(session_id=session.id, role="user", content=question))
        answer = "Done - I forgot that." if removed else "I couldn't find a matching memory to forget."
        db.add(ChatMessage(session_id=session.id, role="assistant", content=answer))
        db.commit()
        db.refresh(session)
        return _respond(session, answer, llm=llm)

    # ---- Normal question ----
    memories = memory_core.relevant_memories(db, user.id, question)
    context_notes = []
    if session.summary:
        context_notes.append(f"Ongoing conversation: {session.summary}")
    for mem in memories:
        context_notes.append(f"Remembered fact: {mem['memory']}")

    history = [{"role": m.role, "content": m.content} for m in session.messages]
    if context_notes:
        history.insert(0, {
            "role": "user",
            "content": "[Context you know and should use when relevant]\n"
            + "\n".join(context_notes),
        })

    try:
        result = answer_question(
            store,
            llm,
            question,
            top_k=settings.top_k,
            history=history,
            max_history_turns=settings.max_history_turns,
        )
        if not result["sources"] and context_notes:
            # No document match, but the user's long-term memory / rolling
            # summary can answer: run the memory-only path so the assistant
            # does not fall back to the generic no-context message.
            answer = llm.complete_freeform(
                memory_core.memory_answer_messages(context_notes, question)
            )
            result = {"answer": answer, "sources": []}
    except Exception as exc:
        if is_quota_error(exc):
            raise HTTPException(
                status_code=429,
                detail=(
                    "The AI provider is rate-limited or out of quota. "
                    "Wait a bit and retry, or switch your provider/model in Settings."
                ),
            ) from exc
        raise HTTPException(
            status_code=502,
            detail=f"Could not generate a response: {exc}",
        ) from exc

    if session.title == "New chat":
        session.title = question[:60] or "New chat"

    db.add(ChatMessage(session_id=session.id, role="user", content=question))
    db.add(ChatMessage(session_id=session.id, role="assistant", content=result["answer"]))
    db.commit()

    memory_core.maybe_summarize_session(
        db, session, llm, max_turns=settings.max_history_turns
    )
    db.refresh(session)

    return ChatResponse(
        answer=result["answer"],
        sources=result["sources"],
        session_id=session.id,
        title=session.title,
        provider=getattr(llm, "active_provider", None),
        model=getattr(llm, "active_model", None),
    )