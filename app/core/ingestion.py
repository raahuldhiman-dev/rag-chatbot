import os

import pypdf

from .chunks import TextChunk, split_text
from .vectorstore import VectorStore

SUPPORTED_EXTENSIONS = {".pdf", ".txt", ".md"}


def extract_pages(path: str) -> list[tuple[int | None, str]]:
    ext = os.path.splitext(path)[1].lower()
    if ext == ".pdf":
        reader = pypdf.PdfReader(path)
        return [(i + 1, page.extract_text() or "") for i, page in enumerate(reader.pages)]
    if ext in (".txt", ".md"):
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            return [(None, f.read())]
    raise ValueError(
        f"Unsupported file type '{ext}'. Supported: {sorted(SUPPORTED_EXTENSIONS)}"
    )


def chunk_pages(
    pages: list[tuple[int | None, str]],
    chunk_size: int = 800,
    chunk_overlap: int = 150,
) -> list[TextChunk]:
    chunks: list[TextChunk] = []
    for page_no, text in pages:
        meta = {} if page_no is None else {"page": page_no}
        for c in split_text(text, chunk_size=chunk_size, chunk_overlap=chunk_overlap):
            chunks.append(TextChunk(c.text, len(chunks), {**c.metadata, **meta}))
    return chunks


def ingest_file(
    vectorstore: VectorStore,
    file_path: str,
    doc_id: str,
    filename: str | None = None,
    chunk_size: int = 800,
    chunk_overlap: int = 150,
) -> dict:
    pages = extract_pages(file_path)
    chunks = chunk_pages(pages, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    filename = filename or os.path.basename(file_path)
    for c in chunks:
        c.metadata["filename"] = filename
    if chunks:
        vectorstore.upsert_document(doc_id, chunks)
    return {"doc_id": doc_id, "filename": filename, "chunk_count": len(chunks)}
