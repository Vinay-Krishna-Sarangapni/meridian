from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from arq import create_pool
from arq.connections import RedisSettings

from .db import engine, Base
from .config import settings
from .api.documents import router as documents_router
from .api.query import router as query_router
from .api.research import router as research_router
from .api.stream import router as stream_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await conn.run_sync(Base.metadata.create_all)

    app.state.arq_pool = await create_pool(RedisSettings.from_dsn(settings.redis_url))

    yield

    await app.state.arq_pool.aclose()
    await engine.dispose()


app = FastAPI(title="Meridian API", version="0.2.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(documents_router)
app.include_router(query_router)
app.include_router(research_router)
app.include_router(stream_router)


@app.get("/health")
async def health():
    return {"status": "ok"}
