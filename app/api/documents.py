import logging
import os
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from ..config import settings
from ..core.ingestion import SUPPORTED_EXTENSIONS, ingest_file
from ..core.ratelimit import upload_limiter
from ..core.vectorstore import VectorStore
from ..dependencies import get_current_user, get_user_vectorstore
from ..models.schemas import DocumentSummary, UploadResponse

logger = logging.getLogger("ragchat.upload")

router = APIRouter(prefix="/documents", tags=["documents"])


def _user_dir(user_id: int) -> str:
    path = os.path.join(settings.uploads_dir, str(user_id))
    os.makedirs(path, exist_ok=True)
    return path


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
    return UploadResponse(**result)


@router.get("", response_model=list[DocumentSummary])
def list_documents(
    user=Depends(get_current_user),
    store: VectorStore = Depends(get_user_vectorstore),
) -> list[DocumentSummary]:
    return store.list_documents()


@router.delete("/{doc_id}", status_code=204)
def delete_document(
    doc_id: str,
    user=Depends(get_current_user),
    store: VectorStore = Depends(get_user_vectorstore),
) -> None:
    if not doc_id or not doc_id.isalnum():
        raise HTTPException(400, "Invalid document id")
    store.delete_document(doc_id)
    for name in os.listdir(_user_dir(user.id)):
        if name.startswith(doc_id + "."):
            try:
                os.remove(os.path.join(_user_dir(user.id), name))
            except OSError:
                pass
