"""Pure Pydantic v2 domain models for the telemetry bounded context.

Zero FastAPI, SQLAlchemy, or LLM imports.
"""

from datetime import UTC, datetime
from typing import Annotated, Any, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

NonEmptyStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]

PageEventType = Literal[
    "page_view",
    "functionality_click",
    "cta_click",
    "copilot_open",
    "copilot_close",
    "external_link_click",
]

InteractionStatus = Literal["success", "error"]
FeedbackVerdict = Literal["pass", "needs_review", "fail"]
FeedbackSentiment = Literal["positive", "neutral", "negative"]


class PageEvent(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: UUID = Field(default_factory=uuid4)
    session_id: NonEmptyStr = Field(max_length=128)
    visitor_id: NonEmptyStr = Field(max_length=128)
    event_type: PageEventType
    route: NonEmptyStr = Field(max_length=255)
    element_id: str | None = Field(default=None, max_length=128)
    element_label: str | None = Field(default=None, max_length=255)
    category: str | None = Field(default=None, max_length=100)
    referrer: str | None = Field(default=None, max_length=255)
    duration_ms: Annotated[int | None, Field(ge=0)] = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class ChatInteraction(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: UUID = Field(default_factory=uuid4)
    session_id: NonEmptyStr = Field(max_length=128)
    thread_id: NonEmptyStr = Field(max_length=128)
    langfuse_trace_id: str | None = Field(default=None, max_length=128)
    route: NonEmptyStr = Field(default="/", max_length=255)
    active_functionality: str | None = Field(default=None, max_length=128)
    user_message: NonEmptyStr
    assistant_response: str = ""
    model: NonEmptyStr = Field(max_length=160)
    provider: NonEmptyStr = Field(default="local", max_length=80)
    prompt_tokens: Annotated[int, Field(ge=0)] = 0
    completion_tokens: Annotated[int, Field(ge=0)] = 0
    total_tokens: Annotated[int, Field(ge=0)] = 0
    latency_ms: Annotated[int, Field(ge=0)] = 0
    tool_calls: list[str] = Field(default_factory=list)
    status: InteractionStatus = "success"
    error_message: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class InteractionFeedback(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: UUID = Field(default_factory=uuid4)
    interaction_id: UUID
    score: Annotated[int, Field(ge=1, le=5)]
    verdict: FeedbackVerdict = "pass"
    sentiment: FeedbackSentiment = "positive"
    tags: list[str] = Field(default_factory=list)
    notes: str | None = None
    reviewer: NonEmptyStr = Field(default="owner", max_length=80)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class DomainEvent(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: UUID = Field(default_factory=uuid4)
    event_type: NonEmptyStr = Field(max_length=120)
    aggregate_type: NonEmptyStr = Field(max_length=80)
    aggregate_id: NonEmptyStr = Field(max_length=128)
    context: NonEmptyStr = Field(max_length=64)
    payload: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
