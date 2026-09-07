from datetime import datetime
from typing import Dict, List, Optional

from pydantic import BaseModel, field_validator

from ..config import settings


class DocumentSummary(BaseModel):
    doc_id: str
    filename: str
    chunk_count: int
    suggested_questions: List[str] = []


class UploadResponse(BaseModel):
    doc_id: str
    filename: str
    chunk_count: int
    suggested_questions: List[str] = []


class ChatSource(BaseModel):
    doc_id: Optional[str] = None
    filename: Optional[str] = None
    page: Optional[int] = None
    snippet: Optional[str] = None


class ChatRequest(BaseModel):
    question: str
    session_id: Optional[str] = None

    @field_validator("question")
    @classmethod
    def _question_not_empty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("question must not be empty")
        if len(value) > settings.max_question_chars:
            raise ValueError(f"question must be at most {settings.max_question_chars} characters")
        return value


class ChatResponse(BaseModel):
    answer: str
    sources: List[ChatSource]
    session_id: Optional[str] = None
    title: Optional[str] = None
    provider: Optional[str] = None
    model: Optional[str] = None
    saved_memory: Optional[str] = None
    memory_count: Optional[int] = None


class SettingsUpdate(BaseModel):
    llm_provider: Optional[str] = None
    models: Optional[Dict[str, str]] = None
    api_keys: Optional[Dict[str, str]] = None
    temperature: Optional[float] = None


class AuthUser(BaseModel):
    id: int
    email: str
    name: Optional[str] = None
    avatar_url: Optional[str] = None


class SessionInfo(BaseModel):
    id: str
    title: str
    created_at: datetime
    message_count: int = 0


class ChatMessageOut(BaseModel):
    role: str
    content: str
    created_at: datetime
