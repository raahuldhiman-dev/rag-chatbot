from functools import lru_cache

from .config import settings
from .core.embeddings import build_embedding_function
from .core.vectorstore import VectorStore
from .providers import build_provider
from .providers.base import LLMProvider


@lru_cache
def get_vectorstore() -> VectorStore:
    return VectorStore(
        settings.chroma_path,
        build_embedding_function(settings.openai_api_key, settings.embedding_model),
    )


@lru_cache
def get_llm() -> LLMProvider:
    return build_provider(settings.llm_provider)
