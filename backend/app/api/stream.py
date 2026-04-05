import json
import uuid

import redis.asyncio as aioredis
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select

from ..config import settings
from ..db import AsyncSessionLocal
from ..models import ResearchTask

router = APIRouter(prefix="/stream", tags=["stream"])


@router.get("/{task_id}")
async def stream_task(task_id: str):
    """
    SSE endpoint that streams real-time agent events for a research task.
    Subscribes to the Redis pub/sub channel `task:{task_id}`.

    If the task is already completed/failed, immediately returns the final event
    so clients reconnecting after completion don't hang indefinitely.
    """
    try:
        uid = uuid.UUID(task_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid task_id")

    # Check if task is already in a terminal state (reconnection case)
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(ResearchTask).where(ResearchTask.id == uid))
        task = result.scalar_one_or_none()

    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    if task.status == "completed":
        async def _finished():
            yield f"data: {json.dumps({'type': 'complete', 'task_id': task_id})}\n\n"
        return StreamingResponse(_finished(), media_type="text/event-stream")

    if task.status == "failed":
        error_msg = (task.result or {}).get("error", "Task failed")
        async def _failed():
            yield f"data: {json.dumps({'type': 'error', 'message': error_msg})}\n\n"
        return StreamingResponse(_failed(), media_type="text/event-stream")

    # Task is pending/running — subscribe to Redis pub/sub
    async def event_generator():
        redis_client = aioredis.from_url(settings.redis_url)
        pubsub = redis_client.pubsub()
        await pubsub.subscribe(f"task:{task_id}")

        try:
            async for message in pubsub.listen():
                if message["type"] != "message":
                    continue

                data = message["data"]
                if isinstance(data, bytes):
                    data = data.decode()

                yield f"data: {data}\n\n"

                # Close the stream once the task reaches a terminal state
                try:
                    parsed = json.loads(data)
                    if parsed.get("type") in ("complete", "error"):
                        break
                except json.JSONDecodeError:
                    pass
        finally:
            await pubsub.unsubscribe(f"task:{task_id}")
            await pubsub.aclose()
            await redis_client.aclose()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",  # disable Nginx buffering
        },
    )
