"""Startup migrations for the rag-chatbot app.

Runs once on app startup:
  * adds the `chat_sessions.summary` column to existing sqlite databases
  * re-embeds documents whose stored vectors do not match the current local
    transformer dimension (one-time auto migration when the embedding provider
    changes, e.g. 1536-d OpenAI vectors becoming 384-d local vectors).
"""

import logging
import re
from pathlib import Path

logger = logging.getLogger("ragchat.migrations")

_DB_FILE_RE = re.compile(r"sqlite:///(.+)")


def run_migrations():
    _add_summary_column()
    _rebuild_chroma_if_dim_mismatch()


def _sqlite_path() -> Path | None:
    from ..config import settings as app_settings

    url = app_settings.database_url
    m = _DB_FILE_RE.match(url)
    if not m:
        return None
    # Resolve relative to the app working directory like SQLAlchemy does.
    path = Path(m.group(1))
    return path if path.is_absolute() else Path.cwd() / path


def _add_summary_column():
    db_path = _sqlite_path()
    if db_path is None:
        logger.info("Non-sqlite database; skipping column migration")
        return
    if not db_path.exists():
        return
    import sqlite3

    try:
        conn = sqlite3.connect(str(db_path))
        try:
            cols = {row[1] for row in conn.execute("PRAGMA table_info(chat_sessions)")}
            if "summary" not in cols:
                conn.execute("ALTER TABLE chat_sessions ADD COLUMN summary TEXT")
                conn.commit()
                logger.info("Added chat_sessions.summary column")
        finally:
            conn.close()
    except Exception:
        logger.exception("Failed to add chat_sessions.summary column")


def _collection_dim(path: Path, collection: str):
    import chromadb

    client = chromadb.PersistentClient(
        path=str(path),
        settings=chromadb.config.Settings(anonymized_telemetry=False),
    )
    try:
        col = client.get_collection(collection)
    except Exception:
        return None
    meta = col.metadata or {}
    if meta.get("embedding_dim"):
        return int(meta["embedding_dim"])
    if col.count() == 0:
        return None
    result = col.get(include=["embeddings"], limit=1)
    emb = result.get("embeddings")
    if emb is not None and len(emb):
        return len(emb[0])
    return None


def _rebuild_chroma_if_dim_mismatch():
    from ..config import settings as app_settings
    from .embeddings import build_embedding_function
    from .ingestion import ingest_file

    target = 384  # local MiniLM dimension
    chroma_dir = Path(app_settings.chroma_path)

    # Discover tenant collections.
    collections = []
    if chroma_dir.exists():
        import chromadb

        client = chromadb.PersistentClient(
            path=str(chroma_dir),
            settings=chromadb.config.Settings(anonymized_telemetry=False),
        )
        try:
            listed = client.list_collections()
            collections = [
                c if isinstance(c, str) else c.name for c in listed
            ]
        except Exception:
            logger.exception("Failed to list chroma collections")

    for name in collections:
        if not name.startswith("documents_"):
            continue
        dim = _collection_dim(chroma_dir, name)
        if dim is None or dim == target:
            continue
        user_id = name[len("documents_") :]
        logger.warning(
            "Collection %s has %s-d vectors, rebuilding with local %s-d embeddings",
            name,
            dim,
            target,
        )
        _rebuild_collection(user_id, name, chroma_dir, build_embedding_function())


def _rebuild_collection(user_id: str, name: str, chroma_dir: Path, embedder):
    import chromadb
    from ..config import settings as app_settings
    from .vectorstore import VectorStore

    uploads = Path(app_settings.uploads_dir) / user_id
    client = chromadb.PersistentClient(
        path=str(chroma_dir),
        settings=chromadb.config.Settings(anonymized_telemetry=False),
    )
    old = client.get_collection(name)
    result = old.get(include=["metadatas"])
    client.delete_collection(name)
    new = VectorStore(chroma_dir, embedder, collection=name)

    # Re-ingest with the same doc_ids so document questions keep working.
    seen: set[str] = set()
    for meta in result["metadatas"] or []:
        doc_id = meta.get("doc_id")
        if not doc_id or doc_id in seen:
            continue
        seen.add(doc_id)
        source = _find_upload(uploads, doc_id)
        if source.exists():
            try:
                ingest_file(new, str(source), doc_id, filename=meta.get("filename"))
            except Exception:
                logger.exception("Re-embed failed for %s", doc_id)
        else:
            logger.warning("Source file missing for doc %s; skipping re-embed", doc_id)
    logger.info("Rebuilt collection %s with 384-d local embeddings", name)


def _find_upload(uploads: Path, doc_id: str) -> Path:
    default = uploads / doc_id
    if default.exists():
        # Covers the common case where the source keeps its original name.
        return default
    if not uploads.exists():
        return Path("")
    for p in uploads.iterdir():
        if p.stem == doc_id:
            return p
    return Path("")