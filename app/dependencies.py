from functools import lru_cache

from .config import settings
from .core.embeddings import build_embedding_function
from .core.generator import LLMClient
from .core.vectorstore import VectorStore


@lru_cache
def get_vectorstore() -> VectorStore:
    return VectorStore(
        settings.chroma_path,
        build_embedding_function(settings.openai_api_key, settings.embedding_model),
    )


@lru_cache
def get_llm() -> LLMClient:
    return LLMClient(settings.openai_api_key, settings.llm_model, settings.llm_temperature)
