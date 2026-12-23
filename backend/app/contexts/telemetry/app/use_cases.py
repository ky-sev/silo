"""Application-layer repository contracts and use cases for telemetry."""

from typing import Any, Protocol
from uuid import UUID

from app.contexts.telemetry.domain.models import (
    ChatInteraction,
    DomainEvent,
    InteractionFeedback,
    PageEvent,
)


class TelemetryRepository(Protocol):
    def save_page_event(self, event: PageEvent, domain_event: DomainEvent) -> PageEvent: ...
    def list_page_events(self, limit: int = 100) -> list[PageEvent]: ...

    def save_chat_interaction(
        self, interaction: ChatInteraction, domain_event: DomainEvent
    ) -> ChatInteraction: ...
    def list_chat_interactions(self, limit: int = 100) -> list[ChatInteraction]: ...

    def save_feedback(
        self, feedback: InteractionFeedback, domain_event: DomainEvent
    ) -> InteractionFeedback: ...
    def list_feedback(
        self, interaction_id: UUID | None = None, limit: int = 100
    ) -> list[InteractionFeedback]: ...

    def list_domain_events(
        self, context: str | None = None, limit: int = 200
    ) -> list[DomainEvent]: ...

    def get_summary(self) -> dict[str, Any]: ...


def record_page_event(repo: TelemetryRepository, event: PageEvent) -> PageEvent:
    domain_event = DomainEvent(
        event_type=f"telemetry.{event.event_type}",
        aggregate_type="page_event",
        aggregate_id=str(event.id),
        context="telemetry",
        payload={
            "route": event.route,
            "element_id": event.element_id,
            "element_label": event.element_label,
            "category": event.category,
            "session_id": event.session_id,
        },
        created_at=event.created_at,
    )
    return repo.save_page_event(event, domain_event)


def record_chat_interaction(
    repo: TelemetryRepository, interaction: ChatInteraction
) -> ChatInteraction:
    domain_event = DomainEvent(
        event_type="telemetry.chat_interaction_recorded",
        aggregate_type="chat_interaction",
        aggregate_id=str(interaction.id),
        context="telemetry",
        payload={
            "model": interaction.model,
            "provider": interaction.provider,
            "route": interaction.route,
            "active_functionality": interaction.active_functionality,
            "latency_ms": interaction.latency_ms,
            "total_tokens": interaction.total_tokens,
            "tool_calls": interaction.tool_calls,
            "status": interaction.status,
            "langfuse_trace_id": interaction.langfuse_trace_id,
        },
        created_at=interaction.created_at,
    )
    return repo.save_chat_interaction(interaction, domain_event)


def record_feedback(
    repo: TelemetryRepository, feedback: InteractionFeedback
) -> InteractionFeedback:
    domain_event = DomainEvent(
        event_type="telemetry.feedback_submitted",
        aggregate_type="interaction_feedback",
        aggregate_id=str(feedback.id),
        context="telemetry",
        payload={
            "interaction_id": str(feedback.interaction_id),
            "score": feedback.score,
            "verdict": feedback.verdict,
            "sentiment": feedback.sentiment,
            "tags": feedback.tags,
            "reviewer": feedback.reviewer,
        },
        created_at=feedback.created_at,
    )
    return repo.save_feedback(feedback, domain_event)
