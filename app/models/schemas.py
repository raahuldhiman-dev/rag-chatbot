from datetime import datetime
from typing import Dict, List, Optional

from pydantic import BaseModel


class DocumentSummary(BaseModel):
    doc_id: str
    filename: str
    chunk_count: int


class UploadResponse(BaseModel):
    doc_id: str
    filename: str
    chunk_count: int


class ChatSource(BaseModel):
    doc_id: Optional[str] = None
    filename: Optional[str] = None
    page: Optional[int] = None
    snippet: Optional[str] = None


class ChatRequest(BaseModel):
    question: str
    session_id: Optional[str] = None


class ChatResponse(BaseModel):
    answer: str
    sources: List[ChatSource]
    session_id: Optional[str] = None
    title: Optional[str] = None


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
