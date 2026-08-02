from dataclasses import dataclass, field

import tiktoken

DEFAULT_ENCODING = "cl100k_base"


@dataclass
class TextChunk:
    text: str
    index: int
    metadata: dict = field(default_factory=dict)


def _encoding(model: str):
    return tiktoken.get_encoding(model)


def count_tokens(text: str, model: str = DEFAULT_ENCODING) -> int:
    return len(_encoding(model).encode(text))


def split_text(
    text: str,
    chunk_size: int = 800,
    chunk_overlap: int = 150,
    model: str = DEFAULT_ENCODING,
) -> list[TextChunk]:
    if not text:
        return [TextChunk("", 0)]
    if chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be smaller than chunk_size")

    enc = _encoding(model)
    tokens = enc.encode(text)
    if len(tokens) <= chunk_size:
        return [TextChunk(text.strip(), 0)]

    step = chunk_size - chunk_overlap
    chunks: list[TextChunk] = []
    index = 0
    start = 0
    while start < len(tokens):
        end = min(start + chunk_size, len(tokens))
        piece = enc.decode(tokens[start:end]).strip()
        if piece:
            chunks.append(TextChunk(piece, index))
            index += 1
        if end == len(tokens):
            break
        start += step
    return chunks
