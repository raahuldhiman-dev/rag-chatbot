import asyncio
import json
import logging
import os
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from ..config import settings
from ..core.ingestion import SUPPORTED_EXTENSIONS, extract_pages, ingest_file
from ..core.questions import generate_suggested_questions
from ..core.ratelimit import upload_limiter
from ..core.vectorstore import VectorStore
from ..db import DocumentQuestions, SessionLocal
from ..dependencies import get_current_user, get_db, get_llm, get_user_vectorstore
from ..models.schemas import DocumentSummary, UploadResponse

logger = logging.getLogger("ragchat.upload")

router = APIRouter(prefix="/documents", tags=["documents"])


def _user_dir(user_id: int) -> str:
    path = os.path.join(settings.uploads_dir, str(user_id))
    os.makedirs(path, exist_ok=True)
    return path


def _generate_and_save_questions(user_id: int, doc_id: str, filename: str, dest: str) -> list[str]:
    """Ask the user's LLM for contextual starter questions and persist them.

    Best-effort and never raises: upload must succeed even if the LLM is
    missing, slow, or errors out (the UI falls back to generic prompts then).
    """
    db = SessionLocal()
    try:
        existing = db.get(DocumentQuestions, (user_id, doc_id))
        if existing and existing.questions:
            try:
                return json.loads(existing.questions) or []
            except (ValueError, TypeError):
                pass
    except Exception:
        pass
    finally:
        db.close()

    questions: list[str] = []
    try:
        pages = extract_pages(dest)
        text = "\n".join(t for _, t in pages)
        llm = get_llm(user_id)
        questions = generate_suggested_questions(
            llm, text, n=settings.suggested_questions_count
        )
    except Exception:
        logger.exception("Could not generate suggested questions for %r (user %s)", filename, user_id)

    db = SessionLocal()
    try:
        rec = db.get(DocumentQuestions, (user_id, doc_id))
        if rec is None:
            rec = DocumentQuestions(user_id=user_id, doc_id=doc_id)
            db.add(rec)
        rec.questions = json.dumps(questions)
        db.commit()
    except Exception:
        logger.exception("Could not persist suggested questions for %r (user %s)", filename, user_id)
    finally:
        db.close()
    return questions


async def _load_suggested_questions(user_id: int, doc_id: str, filename: str, dest: str) -> list[str]:
    try:
        return await asyncio.wait_for(
            asyncio.to_thread(
                _generate_and_save_questions, user_id, doc_id, filename, dest
            ),
            timeout=settings.suggestion_timeout_seconds,
        )
    except Exception:
        return []


@router.post("", response_model=UploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    user=Depends(get_current_user),
    store: VectorStore = Depends(get_user_vectorstore),
) -> UploadResponse:
    if not upload_limiter.allow(str(user.id)):
        raise HTTPException(
            status_code=429,
            detail="Too many uploads. Please wait a moment and try again.",
        )

    filename = file.filename or "upload"
    filename = os.path.basename(filename)[: settings.max_filename_chars]
    ext = os.path.splitext(filename)[1].lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            400,
            f"Unsupported file type '{ext}'. Supported: {', '.join(sorted(SUPPORTED_EXTENSIONS))}",
        )
    content = await file.read()
    if len(content) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, f"File too large (max {settings.max_upload_mb} MB)")
    if not content:
        raise HTTPException(422, "Uploaded file is empty")

    doc_id = uuid.uuid4().hex
    dest = os.path.join(_user_dir(user.id), f"{doc_id}{ext}")
    with open(dest, "wb") as f:
        f.write(content)
    try:
        result = ingest_file(
            store,
            dest,
            doc_id=doc_id,
            filename=filename,
            chunk_size=settings.chunk_size,
            chunk_overlap=settings.chunk_overlap,
        )
    except Exception as exc:
        logger.exception("Upload failed for %r (user %s)", filename, user.id)
        try:
            os.remove(dest)
        except OSError:
            pass
        raise HTTPException(
            422,
            f"Could not process '{filename}'. Make sure it is a readable document. ({exc})",
        ) from exc

    questions = await _load_suggested_questions(user.id, doc_id, filename, dest)
    return UploadResponse(**result, suggested_questions=questions)


@router.get("", response_model=list[DocumentSummary])
def list_documents(
    user=Depends(get_current_user),
    store: VectorStore = Depends(get_user_vectorstore),
    db: Session = Depends(get_db),
) -> list[DocumentSummary]:
    docs = store.list_documents()
    rows = db.query(DocumentQuestions).filter(DocumentQuestions.user_id == user.id).all()
    qmap = {r.doc_id: r.questions for r in rows}
    for d in docs:
        raw = qmap.get(d["doc_id"])
        if raw:
            try:
                d["suggested_questions"] = json.loads(raw) or []
            except (ValueError, TypeError):
                d["suggested_questions"] = []
    return docs


@router.delete("/{doc_id}", status_code=204)
def delete_document(
    doc_id: str,
    user=Depends(get_current_user),
    store: VectorStore = Depends(get_user_vectorstore),
    db: Session = Depends(get_db),
) -> None:
    if not doc_id or not doc_id.isalnum():
        raise HTTPException(400, "Invalid document id")
    store.delete_document(doc_id)
    row = db.get(DocumentQuestions, (user.id, doc_id))
    if row is not None:
        db.delete(row)
        db.commit()
    for name in os.listdir(_user_dir(user.id)):
        if name.startswith(doc_id + "."):
            try:
                os.remove(os.path.join(_user_dir(user.id), name))
            except OSError:
                pass