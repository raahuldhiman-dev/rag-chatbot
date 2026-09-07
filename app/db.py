from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import (
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    create_engine,
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

from .config import settings

connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, connect_args=connect_args)

if settings.database_url.startswith("sqlite"):
    from sqlalchemy import event

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.close()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    email = Column(String, unique=True, nullable=False, index=True)
    name = Column(String, nullable=True)
    avatar_url = Column(String, nullable=True)
    auth_provider = Column(String, nullable=False)
    provider_subject = Column(String, nullable=True)
    created_at = Column(DateTime, default=utcnow)

    settings = relationship(
        "UserSettings",
        uselist=False,
        back_populates="user",
        cascade="all, delete-orphan",
    )


class UserSettings(Base):
    __tablename__ = "user_settings"

    user_id = Column(Integer, ForeignKey("users.id"), primary_key=True)
    llm_provider = Column(String, default=settings.default_provider)
    llm_temperature = Column(Float, default=settings.default_temperature)
    openai_model = Column(String, default="gpt-4o-mini")
    gemini_model = Column(String, default="gemini-2.5-flash")
    anthropic_model = Column(String, default="claude-sonnet-4-5")
    xai_model = Column(String, default="grok-4")
    groq_model = Column(String, default="qwen/qwen3.8-27b")
    ollama_model = Column(String, default="llama3.1")
    openai_key_enc = Column(Text, nullable=True)
    gemini_key_enc = Column(Text, nullable=True)
    anthropic_key_enc = Column(Text, nullable=True)
    xai_key_enc = Column(Text, nullable=True)
    groq_key_enc = Column(Text, nullable=True)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

    user = relationship("User", back_populates="settings")


class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id = Column(String, primary_key=True, default=lambda: str(uuid4()))
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    title = Column(String, default="New chat")
    summary = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utcnow)

    messages = relationship(
        "ChatMessage",
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="ChatMessage.created_at",
    )


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True)
    session_id = Column(String, ForeignKey("chat_sessions.id"), nullable=False, index=True)
    role = Column(String, nullable=False)
    content = Column(Text, nullable=False)
    created_at = Column(DateTime, default=utcnow)

    session = relationship("ChatSession", back_populates="messages")


class DocumentQuestions(Base):
    """LLM-suggested starter questions for a user's uploaded document."""

    __tablename__ = "document_questions"

    user_id = Column(Integer, ForeignKey("users.id"), primary_key=True)
    doc_id = Column(String, primary_key=True)
    questions = Column(Text, nullable=True)  # JSON-encoded list[str]
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)


class UserMemory(Base):
    """Long-term facts the user asks the assistant to remember."""

    __tablename__ = "user_memories"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    memory = Column(Text, nullable=False)
    embedding = Column(Text, nullable=True)  # JSON-encoded list[float]
    created_at = Column(DateTime, default=utcnow)


Base.metadata.create_all(engine)
