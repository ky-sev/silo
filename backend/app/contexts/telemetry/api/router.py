"""Thin FastAPI router for the telemetry bounded context."""

from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
import httpx
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.contexts.telemetry.app.use_cases import (
    record_chat_interaction,
    record_feedback,
    record_page_event,
)
from app.contexts.telemetry.domain.models import (
    ChatInteraction,
    DomainEvent,
    FeedbackSentiment,
    FeedbackVerdict,
    InteractionFeedback,
    InteractionStatus,
    PageEvent,
    PageEventType,
)
from app.contexts.telemetry.infra.repository import PostgresTelemetryRepository
from app.contexts.telemetry.infra.sync_clients import (
    check_langfuse_reachable,
    fetch_langfuse_interactions,
)
from app.core.config import get_settings
from app.core.db import get_db
from app.core.observability import trace_request_context

router = APIRouter(prefix="/api/telemetry", tags=["telemetry"])


class PageEventCreateDTO(BaseModel):
    session_id: str = Field(min_length=1, max_length=128)
    visitor_id: str = Field(min_length=1, max_length=128)
    event_type: PageEventType
    route: str = Field(min_length=1, max_length=255)
    element_id: str | None = Field(default=None, max_length=128)
    element_label: str | None = Field(default=None, max_length=255)
    category: str | None = Field(default=None, max_length=100)
    referrer: str | None = Field(default=None, max_length=255)
    duration_ms: int | None = Field(default=None, ge=0)
    metadata: dict[str, Any] = Field(default_factory=dict)


class ChatInteractionCreateDTO(BaseModel):
    session_id: str = Field(min_length=1, max_length=128)
    thread_id: str = Field(min_length=1, max_length=128)
    langfuse_trace_id: str | None = Field(default=None, max_length=128)
    route: str = Field(default="/", max_length=255)
    active_functionality: str | None = Field(default=None, max_length=128)
    user_message: str = Field(min_length=1)
    assistant_response: str = ""
    model: str = Field(min_length=1, max_length=160)
    provider: str = Field(default="local", max_length=80)
    prompt_tokens: int = Field(default=0, ge=0)
    completion_tokens: int = Field(default=0, ge=0)
    total_tokens: int = Field(default=0, ge=0)
    latency_ms: int = Field(default=0, ge=0)
    tool_calls: list[str] = Field(default_factory=list)
    status: InteractionStatus = "success"
    error_message: str | None = None


class FeedbackCreateDTO(BaseModel):
    interaction_id: UUID
    score: int = Field(ge=1, le=5)
    verdict: FeedbackVerdict = "pass"
    sentiment: FeedbackSentiment = "positive"
    tags: list[str] = Field(default_factory=list)
    notes: str | None = None
    reviewer: str = Field(default="owner", max_length=80)


@router.post("/page-events", response_model=PageEvent, status_code=status.HTTP_201_CREATED)
def create_page_event(
    payload: PageEventCreateDTO,
    db: Session = Depends(get_db),
) -> PageEvent:
    repo = PostgresTelemetryRepository(db)
    event = PageEvent(**payload.model_dump())
    return record_page_event(repo, event)


@router.get("/page-events", response_model=list[PageEvent])
def get_page_events(
    limit: int = Query(default=100, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> list[PageEvent]:
    return PostgresTelemetryRepository(db).list_page_events(limit=limit)


@router.post(
    "/chat-interactions",
    response_model=ChatInteraction,
    status_code=status.HTTP_201_CREATED,
)
def create_chat_interaction(
    payload: ChatInteractionCreateDTO,
    db: Session = Depends(get_db),
) -> ChatInteraction:
    with trace_request_context(
        feature="telemetry-chat-ingest",
        session_id=payload.session_id,
        tags=["telemetry", payload.provider],
        metadata={"model": payload.model, "route": payload.route},
    ):
        repo = PostgresTelemetryRepository(db)
        data = payload.model_dump()
        if data["total_tokens"] == 0 and (
            data["prompt_tokens"] or data["completion_tokens"]
        ):
            data["total_tokens"] = data["prompt_tokens"] + data["completion_tokens"]
        interaction = ChatInteraction(**data)
        return record_chat_interaction(repo, interaction)


@router.get("/chat-interactions", response_model=list[ChatInteraction])
def get_chat_interactions(
    limit: int = Query(default=100, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> list[ChatInteraction]:
    return PostgresTelemetryRepository(db).list_chat_interactions(limit=limit)


@router.post(
    "/feedback",
    response_model=InteractionFeedback,
    status_code=status.HTTP_201_CREATED,
)
def create_feedback(
    payload: FeedbackCreateDTO,
    db: Session = Depends(get_db),
) -> InteractionFeedback:
    repo = PostgresTelemetryRepository(db)
    feedback = InteractionFeedback(**payload.model_dump())
    return record_feedback(repo, feedback)


@router.get("/feedback", response_model=list[InteractionFeedback])
def get_feedback(
    interaction_id: UUID | None = None,
    limit: int = Query(default=100, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> list[InteractionFeedback]:
    return PostgresTelemetryRepository(db).list_feedback(
        interaction_id=interaction_id, limit=limit
    )


@router.get("/domain-events", response_model=list[DomainEvent])
def get_domain_events(
    context: str | None = None,
    limit: int = Query(default=200, ge=1, le=1000),
    db: Session = Depends(get_db),
) -> list[DomainEvent]:
    return PostgresTelemetryRepository(db).list_domain_events(
        context=context, limit=limit
    )


class SyncRequestDTO(BaseModel):
    limit: int = Field(default=50, ge=1, le=100)


class SyncResultDTO(BaseModel):
    provider: str
    fetched: int
    inserted: int
    skipped: int


@router.get("/summary")
def get_telemetry_summary(db: Session = Depends(get_db)) -> dict[str, Any]:
    return PostgresTelemetryRepository(db).get_summary()


@router.get("/sync/status")
def get_sync_status() -> dict[str, Any]:
    settings = get_settings()
    configured = bool(settings.langfuse_public_key and settings.langfuse_secret_key)
    reachable = check_langfuse_reachable(settings.langfuse_base_url) if configured else False
    return {
        "langfuse_configured": configured,
        "langfuse_reachable": reachable,
        "langfuse_base_url": settings.langfuse_base_url,
        "langfuse_public_url": settings.langfuse_public_url,
    }


@router.post("/sync/langfuse", response_model=SyncResultDTO)
def sync_from_langfuse(
    payload: SyncRequestDTO | None = None,
    db: Session = Depends(get_db),
) -> SyncResultDTO:
    settings = get_settings()
    if not (settings.langfuse_public_key and settings.langfuse_secret_key):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY are not configured.",
        )

    req = payload or SyncRequestDTO()
    try:
        fetched = fetch_langfuse_interactions(
            public_key=settings.langfuse_public_key,
            secret_key=settings.langfuse_secret_key,
            base_url=settings.langfuse_base_url,
            limit=req.limit,
        )
    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Langfuse API returned {exc.response.status_code}: {exc.response.text[:300]}",
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=(
                "Local Langfuse is unreachable. Start it with "
                "`docker compose --profile langfuse up -d` and try again."
            ),
        ) from exc

    repo = PostgresTelemetryRepository(db)
    existing = repo.existing_trace_ids(
        [item.langfuse_trace_id for item in fetched if item.langfuse_trace_id]
    )
    inserted = 0
    for item in fetched:
        if item.langfuse_trace_id and item.langfuse_trace_id in existing:
            continue
        record_chat_interaction(repo, item)
        if item.langfuse_trace_id:
            existing.add(item.langfuse_trace_id)
        inserted += 1

    return SyncResultDTO(
        provider="langfuse",
        fetched=len(fetched),
        inserted=inserted,
        skipped=len(fetched) - inserted,
    )
