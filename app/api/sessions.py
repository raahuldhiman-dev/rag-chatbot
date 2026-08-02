from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..db import ChatMessage, ChatSession
from ..dependencies import get_current_user, get_db
from ..models.schemas import ChatMessageOut, SessionInfo

router = APIRouter(prefix="/chat/sessions", tags=["chat"])


def _owned(db: Session, session_id: str, user_id: int) -> ChatSession:
    session = db.get(ChatSession, session_id)
    if session is None or session.user_id != user_id:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return session


@router.get("", response_model=list[SessionInfo])
def list_sessions(user=Depends(get_current_user), db: Session = Depends(get_db)):
    sessions = (
        db.query(ChatSession)
        .filter(ChatSession.user_id == user.id)
        .order_by(ChatSession.created_at.desc())
        .all()
    )
    return [
        SessionInfo(
            id=s.id,
            title=s.title,
            created_at=s.created_at,
            message_count=len(s.messages),
        )
        for s in sessions
    ]


@router.post("", response_model=SessionInfo, status_code=201)
def create_session(user=Depends(get_current_user), db: Session = Depends(get_db)):
    session = ChatSession(user_id=user.id)
    db.add(session)
    db.commit()
    db.refresh(session)
    return SessionInfo(id=session.id, title=session.title, created_at=session.created_at)


@router.get("/{session_id}/messages", response_model=list[ChatMessageOut])
def get_messages(
    session_id: str,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = _owned(db, session_id, user.id)
    return [
        ChatMessageOut(role=m.role, content=m.content, created_at=m.created_at)
        for m in session.messages
    ]


@router.delete("/{session_id}", status_code=204)
def delete_session(
    session_id: str,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    session = _owned(db, session_id, user.id)
    db.delete(session)
    db.commit()
