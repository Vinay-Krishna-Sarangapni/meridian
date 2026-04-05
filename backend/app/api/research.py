import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db import get_db
from ..models import ResearchTask

router = APIRouter(prefix="/research", tags=["research"])


class ResearchRequest(BaseModel):
    query: str


@router.post("")
async def create_research_task(
    body: ResearchRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Submit a research query. Returns a task_id for polling / SSE streaming."""
    task = ResearchTask(query=body.query)
    db.add(task)
    await db.commit()
    await db.refresh(task)

    # Enqueue the job in Redis via the shared arq pool
    await request.app.state.arq_pool.enqueue_job(
        "run_research_task", str(task.id), body.query
    )

    return {"task_id": str(task.id), "status": task.status}


@router.get("/{task_id}")
async def get_research_task(task_id: str, db: AsyncSession = Depends(get_db)):
    """Poll task status and retrieve the final result once complete."""
    try:
        uid = uuid.UUID(task_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid task_id")

    result = await db.execute(select(ResearchTask).where(ResearchTask.id == uid))
    task = result.scalar_one_or_none()

    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    return {
        "task_id": str(task.id),
        "status": task.status,
        "query": task.query,
        "result": task.result,
        "faithfulness_score": task.faithfulness_score,
        "relevance_score": task.relevance_score,
        "sources": task.sources,
        "agent_trace": task.agent_trace,
        "created_at": task.created_at.isoformat() if task.created_at else None,
        "completed_at": task.completed_at.isoformat() if task.completed_at else None,
    }
