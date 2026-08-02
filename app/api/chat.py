from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..config import settings
from ..core.rag import answer_question
from ..core.ratelimit import chat_limiter
from ..core.vectorstore import VectorStore
from ..db import ChatMessage, ChatSession
from ..dependencies import get_current_user, get_db, get_user_llm, get_user_vectorstore
from ..models.schemas import ChatRequest, ChatResponse

router = APIRouter(tags=["chat"])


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

    history = [{"role": m.role, "content": m.content} for m in session.messages]
    try:
        result = answer_question(
            store,
            llm,
            question,
            top_k=settings.top_k,
            history=history,
            max_history_turns=settings.max_history_turns,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Could not generate a response: {exc}",
        ) from exc

    if session.title == "New chat":
        session.title = question[:60] or "New chat"

    db.add(ChatMessage(session_id=session.id, role="user", content=question))
    db.add(ChatMessage(session_id=session.id, role="assistant", content=result["answer"]))
    db.commit()
    db.refresh(session)

    return ChatResponse(
        answer=result["answer"],
        sources=result["sources"],
        session_id=session.id,
        title=session.title,
    )
