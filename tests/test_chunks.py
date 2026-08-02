import pytest

from app.core.chunks import count_tokens, split_text


def test_short_text_single_chunk():
    chunks = split_text("Hello world", chunk_size=800, chunk_overlap=150)
    assert len(chunks) == 1
    assert chunks[0].index == 0


def test_long_text_creates_multiple_chunks():
    text = "word " * 4000
    chunks = split_text(text, chunk_size=100, chunk_overlap=20)
    assert len(chunks) > 1
    for chunk in chunks:
        assert count_tokens(chunk.text) <= 100


def test_chunks_are_sequentially_indexed():
    text = "word " * 4000
    chunks = split_text(text, chunk_size=100, chunk_overlap=20)
    assert [c.index for c in chunks] == list(range(len(chunks)))


def test_invalid_overlap_raises():
    with pytest.raises(ValueError):
        split_text("hello", chunk_size=100, chunk_overlap=200)


def test_empty_text_returns_single_chunk():
    chunks = split_text("", chunk_size=100, chunk_overlap=20)
    assert len(chunks) == 1
