import logging

from chromadb.utils.embedding_functions import DefaultEmbeddingFunction

logger = logging.getLogger("ragchat.embeddings")


class OpenAIEmbedder:
    """Call OpenAI embeddings through the current (v1+) SDK.

    We intentionally do NOT use chromadb's OpenAIEmbeddingFunction: it detects
    the API era via `openai.__version__.startswith("1.")`, so with openai>=2.0
    it falls back to the removed v0 API (`openai.Embedding`) and raises
    APIRemovedInV1. Calling the SDK directly works on both openai 1.x and 2.x.
    """

    def __init__(self, api_key: str, model: str):
        from openai import OpenAI

        self._client = OpenAI(api_key=api_key)
        self._model = model

    def __call__(self, texts: list[str]) -> list[list[float]]:
        cleaned = [t.replace("\n", " ") for t in texts]
        resp = self._client.embeddings.create(input=cleaned, model=self._model)
        return [d.embedding for d in resp.data]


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
        return OpenAIEmbedder(api_key=key, model=model)
    return DefaultEmbeddingFunction()
