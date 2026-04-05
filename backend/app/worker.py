"""
arq worker — picks up research tasks from the Redis queue and runs the
LangGraph pipeline. Start with:

    python -m arq app.worker.WorkerSettings
"""

import json
import uuid
from datetime import datetime, timezone

import redis.asyncio as aioredis
from arq.connections import RedisSettings
from sqlalchemy import update

from .config import settings
from .db import AsyncSessionLocal
from .models import ResearchTask
from .agents.graph import research_graph


async def run_research_task(ctx: dict, task_id: str, query: str) -> None:
    """
    Job function: runs the full research pipeline for a task.
    Updates DB status before/after and publishes a final event to Redis.
    """
    redis_client: aioredis.Redis = ctx["redis_client"]

    # Mark task as running
    async with AsyncSessionLocal() as db:
        await db.execute(
            update(ResearchTask)
            .where(ResearchTask.id == uuid.UUID(task_id))
            .values(status="running")
        )
        await db.commit()

    try:
        async with AsyncSessionLocal() as db:
            initial_state = {
                "task_id": task_id,
                "query": query,
                "findings": [],
                "report": "",
                "sources": [],
                "faithfulness": 0.0,
                "relevance": 0.0,
                "issues": [],
                "revision_count": 0,
                "agent_trace": [],
            }

            final_state = await research_graph.ainvoke(
                initial_state,
                config={
                    "configurable": {
                        "db": db,
                        "redis_client": redis_client,
                    }
                },
            )

            # Persist final result
            await db.execute(
                update(ResearchTask)
                .where(ResearchTask.id == uuid.UUID(task_id))
                .values(
                    status="completed",
                    completed_at=datetime.now(timezone.utc),
                    result={"report": final_state["report"]},
                    faithfulness_score=final_state.get("faithfulness"),
                    relevance_score=final_state.get("relevance"),
                    sources=final_state.get("sources", []),
                    agent_trace=final_state.get("agent_trace", []),
                )
            )
            await db.commit()

        # Publish terminal event AFTER DB is committed
        await redis_client.publish(
            f"task:{task_id}",
            json.dumps({"type": "complete", "task_id": task_id}),
        )

    except Exception as exc:
        async with AsyncSessionLocal() as db:
            await db.execute(
                update(ResearchTask)
                .where(ResearchTask.id == uuid.UUID(task_id))
                .values(
                    status="failed",
                    completed_at=datetime.now(timezone.utc),
                    result={"error": str(exc)},
                )
            )
            await db.commit()

        await redis_client.publish(
            f"task:{task_id}",
            json.dumps({"type": "error", "message": str(exc)}),
        )
        raise


# ---------------------------------------------------------------------------
# arq WorkerSettings
# ---------------------------------------------------------------------------

class WorkerSettings:
    functions = [run_research_task]
    redis_settings = RedisSettings.from_dsn(settings.redis_url)

    @staticmethod
    async def on_startup(ctx: dict) -> None:
        ctx["redis_client"] = aioredis.from_url(settings.redis_url)

    @staticmethod
    async def on_shutdown(ctx: dict) -> None:
        await ctx["redis_client"].aclose()
