"""Local transformer embeddings.

Uses Chroma's default ONNX MiniLM model (all-MiniLM-L6-v2, 384 dims) for every
tenant. The model is downloaded once on first use and cached locally; after
that embeddings are free, offline-friendly, and never touch a paid API or quota.
"""

import logging

from chromadb.utils.embedding_functions import DefaultEmbeddingFunction

logger = logging.getLogger("ragchat.embeddings")

EMBEDDING_DIM = 384
DEFAULT_EMBEDDING_DIM = EMBEDDING_DIM

_local = None


def _get_local() -> DefaultEmbeddingFunction:
    global _local
    if _local is None:
        logger.info("Initializing local transformer embedding model (384-d)")
        _local = DefaultEmbeddingFunction()
    return _local


def build_embedding_function(api_key: str = "", model: str = ""):
    """Return the local transformer embedding function.

    `api_key`/`model` are accepted for backwards compatibility and ignored:
    embeddings are always local and free.
    """
    return _get_local()