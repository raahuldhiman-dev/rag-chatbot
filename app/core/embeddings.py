from chromadb.utils.embedding_functions import (
    DefaultEmbeddingFunction,
    OpenAIEmbeddingFunction,
)


def build_embedding_function(api_key: str, model: str):
    """Return an embedding function for document indexing/querying.

    - If a real API key is available (service-level or the user's), use
      OpenAI embeddings (best retrieval quality).
    - Otherwise fall back to Chroma's local ONNX MiniLM model so uploads and
      chat still work without any paid key. The model is downloaded once on
      first use (needs outbound internet) and cached locally.
    """
    key = (api_key or "").strip()
    if key:
        return OpenAIEmbeddingFunction(api_key=key, model_name=model)
    return DefaultEmbeddingFunction()
