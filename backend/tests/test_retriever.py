import pytest
from unittest.mock import AsyncMock, MagicMock, patch


@pytest.mark.asyncio
async def test_retrieve_relevant_chunks_empty():
    """When no documents exist, retriever returns empty list."""
    mock_db = AsyncMock()
    mock_result = MagicMock()
    mock_result.mappings.return_value.fetchall.return_value = []
    mock_db.execute = AsyncMock(return_value=mock_result)

    with patch("app.services.retriever.embed_query", return_value=[0.1] * 384):
        from app.services.retriever import retrieve_relevant_chunks

        results = await retrieve_relevant_chunks(mock_db, "test query", top_k=5)

    assert results == []


@pytest.mark.asyncio
async def test_retrieve_returns_correct_shape():
    """Retrieved chunks have the expected fields."""
    import uuid

    mock_db = AsyncMock()
    mock_row = {
        "content": "Sample content",
        "metadata": {"page": 1},
        "chunk_index": 0,
        "filename": "test.pdf",
        "document_id": uuid.uuid4(),
        "similarity": 0.85,
    }
    mock_result = MagicMock()
    mock_result.mappings.return_value.fetchall.return_value = [mock_row]
    mock_db.execute = AsyncMock(return_value=mock_result)

    with patch("app.services.retriever.embed_query", return_value=[0.1] * 384):
        from app.services.retriever import retrieve_relevant_chunks

        results = await retrieve_relevant_chunks(mock_db, "test query", top_k=5)

    assert len(results) == 1
    assert results[0]["content"] == "Sample content"
    assert results[0]["filename"] == "test.pdf"
    assert results[0]["similarity"] == 0.85
