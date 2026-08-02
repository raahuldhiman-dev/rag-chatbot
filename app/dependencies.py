from functools import lru_cache

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from .config import settings
from .core.embeddings import build_embedding_function
from .core.vectorstore import VectorStore
from .db import SessionLocal, User
from .providers import build_provider
from .providers.base import LLMProvider
from .services import settings_service


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    user_id = request.session.get("user_id")
    if not user_id:
        raise HTTPException(status_code=401, detail="Not authenticated")
    user = db.get(User, user_id)
    if user is None:
        request.session.clear()
        raise HTTPException(status_code=401, detail="Not authenticated")
    return user


def _embedding_key_for(user_id: int) -> str:
    if settings.openai_api_key:
        return settings.openai_api_key
    db = SessionLocal()
    try:
        us = settings_service.get_or_create_settings(db, user_id)
        if not us.openai_key_enc:
            return ""
        from .crypto import decrypt_secret

        return decrypt_secret(us.openai_key_enc)
    finally:
        db.close()


@lru_cache
def get_vectorstore(user_id: int) -> VectorStore:
    return VectorStore(
        settings.chroma_path,
        build_embedding_function(_embedding_key_for(user_id), settings.embedding_model),
        collection=f"documents_{user_id}",
    )


@lru_cache
def get_llm(user_id: int):
    db = SessionLocal()
    try:
        us = settings_service.get_or_create_settings(db, user_id)
        cfg = settings_service.provider_config(us)
    finally:
        db.close()
    return build_provider(
        cfg["name"],
        api_key=cfg["api_key"],
        model=cfg["model"],
        temperature=cfg["temperature"],
    )


def invalidate_caches(user_id: int) -> None:
    get_vectorstore.cache_clear()
    get_llm.cache_clear()


def get_user_vectorstore(user: User = Depends(get_current_user)) -> VectorStore:
    return get_vectorstore(user.id)


def get_user_llm(user: User = Depends(get_current_user)):
    return get_llm(user.id)
