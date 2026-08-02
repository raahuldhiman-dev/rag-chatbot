import hashlib

from chromadb.api.types import EmbeddingFunction


class HashEmbeddingFunction(EmbeddingFunction):
    def __init__(self, dimensions: int = 16):
        self._dimensions = dimensions

    def name(self) -> str:
        return "fake_embeddings.HashEmbeddingFunction"

    def __call__(self, input):
        texts = input if isinstance(input, list) else [input]
        return [self._embed(text) for text in texts]

    def _embed(self, text: str) -> list[float]:
        digest = hashlib.md5(text.encode("utf-8", errors="ignore")).digest()
        return [b / 255.0 for b in digest[: self._dimensions]]
