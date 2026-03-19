import uuid
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete as sql_delete
from ..db import get_db
from ..models import Document, DocumentChunk
from ..services.chunker import extract_text_from_pdf, chunk_text
from ..services.embeddings import embed_texts

router = APIRouter(prefix="/documents", tags=["documents"])


@router.post("/upload")
async def upload_document(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported")

    content = await file.read()
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Empty file")

    pages = extract_text_from_pdf(content)
    if not pages:
        raise HTTPException(status_code=422, detail="Could not extract text from this PDF")

    chunks = chunk_text(pages)
    if not chunks:
        raise HTTPException(status_code=422, detail="No text chunks produced from PDF")

    doc_id = uuid.uuid4()
    doc = Document(id=doc_id, filename=file.filename, total_chunks=len(chunks))
    db.add(doc)
    await db.flush()

    texts = [c["content"] for c in chunks]
    embeddings = embed_texts(texts)

    for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
        db_chunk = DocumentChunk(
            document_id=doc_id,
            chunk_index=i,
            content=chunk["content"],
            embedding=embedding,
            metadata_=chunk["metadata"],
        )
        db.add(db_chunk)

    await db.commit()

    return {
        "id": str(doc_id),
        "filename": file.filename,
        "total_chunks": len(chunks),
    }


@router.get("/")
async def list_documents(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Document).order_by(Document.uploaded_at.desc()))
    docs = result.scalars().all()
    return [
        {
            "id": str(d.id),
            "filename": d.filename,
            "uploaded_at": d.uploaded_at.isoformat() if d.uploaded_at else None,
            "total_chunks": d.total_chunks,
        }
        for d in docs
    ]


@router.delete("/{document_id}")
async def delete_document(document_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Document).where(Document.id == document_id))
    doc = result.scalar_one_or_none()
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    await db.execute(sql_delete(Document).where(Document.id == document_id))
    await db.commit()
    return {"status": "deleted", "id": document_id}
