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
    history: Optional[List[dict]] = None


class ChatResponse(BaseModel):
    answer: str
    sources: List[ChatSource]


class SettingsUpdate(BaseModel):
    llm_provider: Optional[str] = None
    models: Optional[Dict[str, str]] = None
    api_keys: Optional[Dict[str, str]] = None
