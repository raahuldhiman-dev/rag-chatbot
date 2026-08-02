import os
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from ..config import settings
from ..core.ingestion import SUPPORTED_EXTENSIONS, ingest_file
from ..core.vectorstore import VectorStore
from ..dependencies import get_vectorstore
from ..models.schemas import DocumentSummary, UploadResponse

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("", response_model=UploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    store: VectorStore = Depends(get_vectorstore),
) -> UploadResponse:
    filename = file.filename or "upload"
    ext = os.path.splitext(filename)[1].lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            400,
            f"Unsupported file type '{ext}'. Supported: {', '.join(sorted(SUPPORTED_EXTENSIONS))}",
        )
    content = await file.read()
    if len(content) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(413, f"File too large (max {settings.max_upload_mb} MB)")

    os.makedirs(settings.uploads_dir, exist_ok=True)
    doc_id = uuid.uuid4().hex
    dest = os.path.join(settings.uploads_dir, f"{doc_id}{ext}")
    with open(dest, "wb") as f:
        f.write(content)
    try:
        result = ingest_file(store, dest, doc_id=doc_id, filename=filename)
    except Exception as exc:
        os.remove(dest)
        raise HTTPException(422, f"Could not process file: {exc}") from exc
    return UploadResponse(**result)


@router.get("", response_model=list[DocumentSummary])
def list_documents(store: VectorStore = Depends(get_vectorstore)) -> list[DocumentSummary]:
    return store.list_documents()


@router.delete("/{doc_id}", status_code=204)
def delete_document(doc_id: str, store: VectorStore = Depends(get_vectorstore)) -> None:
    store.delete_document(doc_id)
    for name in os.listdir(settings.uploads_dir):
        if name.startswith(doc_id + "."):
            try:
                os.remove(os.path.join(settings.uploads_dir, name))
            except OSError:
                pass
