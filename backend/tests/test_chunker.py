import pytest
from app.services.chunker import chunk_text, extract_text_from_pdf


def test_chunk_text_basic():
    pages = [{"text": "Hello world. " * 100, "page": 1}]
    chunks = chunk_text(pages, chunk_size=100, chunk_overlap=10)
    assert len(chunks) > 1
    for chunk in chunks:
        assert "content" in chunk
        assert "metadata" in chunk
        assert chunk["metadata"]["page"] == 1
        assert len(chunk["content"]) <= 120  # chunk_size + some tolerance


def test_chunk_text_preserves_metadata():
    pages = [
        {"text": "Page one content. " * 50, "page": 1},
        {"text": "Page two content. " * 50, "page": 2},
    ]
    chunks = chunk_text(pages)
    pages_seen = {c["metadata"]["page"] for c in chunks}
    assert 1 in pages_seen
    assert 2 in pages_seen


def test_chunk_text_empty_pages():
    assert chunk_text([]) == []


def test_chunk_text_filters_empty_content():
    pages = [{"text": "   \n\n   ", "page": 1}]
    chunks = chunk_text(pages)
    assert all(c["content"].strip() for c in chunks)
