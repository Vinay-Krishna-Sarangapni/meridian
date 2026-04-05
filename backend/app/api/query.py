import json
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from pydantic import BaseModel
from ..db import get_db
from ..services.retriever import retrieve_relevant_chunks
from ..services.llm import stream_completion

router = APIRouter(prefix="/query", tags=["query"])


class QueryRequest(BaseModel):
    query: str
    top_k: int = 5


@router.post("/stream")
async def query_stream(
    request: QueryRequest,
    db: AsyncSession = Depends(get_db),
):
    if not request.query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty")

    chunks = await retrieve_relevant_chunks(db, request.query, request.top_k)

    if not chunks:
        raise HTTPException(
            status_code=404,
            detail="No documents found. Please upload PDFs first.",
        )

    context = "\n\n---\n\n".join(
        [
            f"[Source: {c['filename']}, Page {c['metadata'].get('page', '?')}]\n{c['content']}"
            for c in chunks
        ]
    )

    messages = [
        {
            "role": "system",
            "content": (
                "You are a precise research assistant. Answer the user's question based ONLY on the provided source documents. "
                "Cite sources inline using the format [Source: filename, Page X]. "
                "If the sources don't contain sufficient information to answer the question, state this clearly. "
                "Be thorough but concise."
            ),
        },
        {
            "role": "user",
            "content": f"Source Documents:\n\n{context}\n\nQuestion: {request.query}",
        },
    ]

    sources = [
        {
            "filename": c["filename"],
            "page": c["metadata"].get("page"),
            "similarity": round(float(c["similarity"]), 3),
            "excerpt": c["content"][:200] + "..." if len(c["content"]) > 200 else c["content"],
        }
        for c in chunks
    ]

    async def event_stream():
        yield f"data: {json.dumps({'type': 'sources', 'sources': sources})}\n\n"

        try:
            async for raw_chunk in stream_completion(messages, model="synthesis"):
                try:
                    data = json.loads(raw_chunk)
                    delta = (
                        data.get("choices", [{}])[0].get("delta", {}).get("content", "")
                    )
                    if delta:
                        yield f"data: {json.dumps({'type': 'chunk', 'content': delta})}\n\n"
                except (json.JSONDecodeError, KeyError, IndexError):
                    continue
        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"

        yield f"data: {json.dumps({'type': 'done'})}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
