from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from .embeddings import embed_query


async def retrieve_relevant_chunks(
    db: AsyncSession,
    query: str,
    top_k: int = 5,
) -> list[dict]:
    """
    Retrieve the most semantically similar chunks to the query.
    Uses pgvector's cosine similarity (<=> operator).
    HNSW index on document_chunks.embedding makes this fast at scale.
    """
    query_embedding = embed_query(query)
    embedding_str = "[" + ",".join(str(x) for x in query_embedding) + "]"

    sql = text("""
        SELECT
            dc.content,
            dc.metadata,
            dc.chunk_index,
            d.filename,
            d.id as document_id,
            1 - (dc.embedding <=> CAST(:embedding AS vector)) AS similarity
        FROM document_chunks dc
        JOIN documents d ON d.id = dc.document_id
        WHERE dc.embedding IS NOT NULL
        ORDER BY dc.embedding <=> CAST(:embedding AS vector)
        LIMIT :top_k
    """)

    result = await db.execute(sql, {"embedding": embedding_str, "top_k": top_k})
    rows = result.mappings().fetchall()

    return [
        {
            "content": row["content"],
            "metadata": row["metadata"] or {},
            "chunk_index": row["chunk_index"],
            "filename": row["filename"],
            "document_id": str(row["document_id"]),
            "similarity": float(row["similarity"]),
        }
        for row in rows
    ]
