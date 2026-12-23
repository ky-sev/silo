"""FastAPI application entry point — composes context routers & observability."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.contexts.evals.api.router import router as evals_router
from app.contexts.telemetry.api.router import router as telemetry_router
from app.core.config import get_settings
from app.core.db import check_db_connection, init_db
from app.core.observability import init_langfuse, is_langfuse_configured, shutdown_langfuse


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    settings = get_settings()
    if settings.auto_create_schema:
        init_db()
    init_langfuse()
    yield
    shutdown_langfuse()


settings = get_settings()

app = FastAPI(title="Silo API", version="0.2.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
async def health() -> dict[str, Any]:
    db_ok, db_detail = check_db_connection()
    return {
        "status": "ok" if db_ok else "degraded",
        "database": {
            "connected": db_ok,
            "detail": db_detail,
        },
        "langfuse_configured": is_langfuse_configured(),
    }


app.include_router(telemetry_router)
app.include_router(evals_router)
