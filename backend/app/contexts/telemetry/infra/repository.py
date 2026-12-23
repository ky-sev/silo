"""PostgreSQL repository implementation for the telemetry bounded context."""

from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.contexts.telemetry.domain.models import (
    ChatInteraction,
    DomainEvent,
    InteractionFeedback,
    PageEvent,
)
from app.contexts.telemetry.infra.models import (
    ChatInteractionORM,
    DomainEventORM,
    InteractionFeedbackORM,
    PageEventORM,
)


def _to_domain_page_event(row: PageEventORM) -> PageEvent:
    return PageEvent(
        id=row.id,
        session_id=row.session_id,
        visitor_id=row.visitor_id,
        event_type=row.event_type,  # type: ignore[arg-type]
        route=row.route,
        element_id=row.element_id,
        element_label=row.element_label,
        category=row.category,
        referrer=row.referrer,
        duration_ms=row.duration_ms,
        metadata=dict(row.metadata_json or {}),
        created_at=row.created_at,
    )


def _to_domain_chat(row: ChatInteractionORM) -> ChatInteraction:
    return ChatInteraction(
        id=row.id,
        session_id=row.session_id,
        thread_id=row.thread_id,
        langfuse_trace_id=row.langfuse_trace_id,
        route=row.route,
        active_functionality=row.active_functionality,
        user_message=row.user_message,
        assistant_response=row.assistant_response,
        model=row.model,
        provider=row.provider,
        prompt_tokens=row.prompt_tokens,
        completion_tokens=row.completion_tokens,
        total_tokens=row.total_tokens,
        latency_ms=row.latency_ms,
        tool_calls=list(row.tool_calls or []),
        status=row.status,  # type: ignore[arg-type]
        error_message=row.error_message,
        created_at=row.created_at,
    )


def _to_domain_feedback(row: InteractionFeedbackORM) -> InteractionFeedback:
    return InteractionFeedback(
        id=row.id,
        interaction_id=row.interaction_id,
        score=row.score,
        verdict=row.verdict,  # type: ignore[arg-type]
        sentiment=row.sentiment,  # type: ignore[arg-type]
        tags=list(row.tags or []),
        notes=row.notes,
        reviewer=row.reviewer,
        created_at=row.created_at,
    )


def _to_domain_event(row: DomainEventORM) -> DomainEvent:
    return DomainEvent(
        id=row.id,
        event_type=row.event_type,
        aggregate_type=row.aggregate_type,
        aggregate_id=row.aggregate_id,
        context=row.context,
        payload=dict(row.payload or {}),
        created_at=row.created_at,
    )


class PostgresTelemetryRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def save_page_event(self, event: PageEvent, domain_event: DomainEvent) -> PageEvent:
        row = PageEventORM(
            id=event.id,
            session_id=event.session_id,
            visitor_id=event.visitor_id,
            event_type=event.event_type,
            route=event.route,
            element_id=event.element_id,
            element_label=event.element_label,
            category=event.category,
            referrer=event.referrer,
            duration_ms=event.duration_ms,
            metadata_json=event.metadata,
            created_at=event.created_at,
        )
        ev_row = DomainEventORM(
            id=domain_event.id,
            event_type=domain_event.event_type,
            aggregate_type=domain_event.aggregate_type,
            aggregate_id=domain_event.aggregate_id,
            context=domain_event.context,
            payload=domain_event.payload,
            created_at=domain_event.created_at,
        )
        self._session.add_all([row, ev_row])
        self._session.commit()
        return event

    def list_page_events(self, limit: int = 100) -> list[PageEvent]:
        stmt = (
            select(PageEventORM)
            .order_by(PageEventORM.created_at.desc())
            .limit(limit)
        )
        return [_to_domain_page_event(r) for r in self._session.scalars(stmt).all()]

    def save_chat_interaction(
        self, interaction: ChatInteraction, domain_event: DomainEvent
    ) -> ChatInteraction:
        row = ChatInteractionORM(
            id=interaction.id,
            session_id=interaction.session_id,
            thread_id=interaction.thread_id,
            langfuse_trace_id=interaction.langfuse_trace_id,
            route=interaction.route,
            active_functionality=interaction.active_functionality,
            user_message=interaction.user_message,
            assistant_response=interaction.assistant_response,
            model=interaction.model,
            provider=interaction.provider,
            prompt_tokens=interaction.prompt_tokens,
            completion_tokens=interaction.completion_tokens,
            total_tokens=interaction.total_tokens,
            latency_ms=interaction.latency_ms,
            tool_calls=interaction.tool_calls,
            status=interaction.status,
            error_message=interaction.error_message,
            created_at=interaction.created_at,
        )
        ev_row = DomainEventORM(
            id=domain_event.id,
            event_type=domain_event.event_type,
            aggregate_type=domain_event.aggregate_type,
            aggregate_id=domain_event.aggregate_id,
            context=domain_event.context,
            payload=domain_event.payload,
            created_at=domain_event.created_at,
        )
        self._session.add_all([row, ev_row])
        self._session.commit()
        return interaction

    def list_chat_interactions(self, limit: int = 100) -> list[ChatInteraction]:
        stmt = (
            select(ChatInteractionORM)
            .order_by(ChatInteractionORM.created_at.desc())
            .limit(limit)
        )
        return [_to_domain_chat(r) for r in self._session.scalars(stmt).all()]

    def existing_trace_ids(self, trace_ids: list[str]) -> set[str]:
        if not trace_ids:
            return set()
        stmt = select(ChatInteractionORM.langfuse_trace_id).where(
            ChatInteractionORM.langfuse_trace_id.in_(trace_ids)
        )
        return {str(t) for t in self._session.scalars(stmt).all() if t}

    def save_feedback(
        self, feedback: InteractionFeedback, domain_event: DomainEvent
    ) -> InteractionFeedback:
        row = InteractionFeedbackORM(
            id=feedback.id,
            interaction_id=feedback.interaction_id,
            score=feedback.score,
            verdict=feedback.verdict,
            sentiment=feedback.sentiment,
            tags=feedback.tags,
            notes=feedback.notes,
            reviewer=feedback.reviewer,
            created_at=feedback.created_at,
        )
        ev_row = DomainEventORM(
            id=domain_event.id,
            event_type=domain_event.event_type,
            aggregate_type=domain_event.aggregate_type,
            aggregate_id=domain_event.aggregate_id,
            context=domain_event.context,
            payload=domain_event.payload,
            created_at=domain_event.created_at,
        )
        self._session.add_all([row, ev_row])
        self._session.commit()
        return feedback

    def list_feedback(
        self, interaction_id: UUID | None = None, limit: int = 100
    ) -> list[InteractionFeedback]:
        stmt = select(InteractionFeedbackORM).order_by(
            InteractionFeedbackORM.created_at.desc()
        )
        if interaction_id is not None:
            stmt = stmt.where(InteractionFeedbackORM.interaction_id == interaction_id)
        stmt = stmt.limit(limit)
        return [_to_domain_feedback(r) for r in self._session.scalars(stmt).all()]

    def list_domain_events(
        self, context: str | None = None, limit: int = 200
    ) -> list[DomainEvent]:
        stmt = select(DomainEventORM).order_by(DomainEventORM.created_at.desc())
        if context:
            stmt = stmt.where(DomainEventORM.context == context)
        stmt = stmt.limit(limit)
        return [_to_domain_event(r) for r in self._session.scalars(stmt).all()]

    def get_summary(self) -> dict[str, Any]:
        total_page_events = (
            self._session.scalar(select(func.count()).select_from(PageEventORM)) or 0
        )
        unique_visitors = (
            self._session.scalar(select(func.count(func.distinct(PageEventORM.visitor_id))))
            or 0
        )
        total_chats = (
            self._session.scalar(select(func.count()).select_from(ChatInteractionORM)) or 0
        )
        avg_latency = (
            self._session.scalar(select(func.avg(ChatInteractionORM.latency_ms))) or 0.0
        )
        total_tokens = (
            self._session.scalar(select(func.sum(ChatInteractionORM.total_tokens))) or 0
        )
        total_feedback = (
            self._session.scalar(select(func.count()).select_from(InteractionFeedbackORM))
            or 0
        )
        avg_score = (
            self._session.scalar(select(func.avg(InteractionFeedbackORM.score))) or 0.0
        )
        positive_feedback = (
            self._session.scalar(
                select(func.count())
                .select_from(InteractionFeedbackORM)
                .where(InteractionFeedbackORM.verdict == "pass")
            )
            or 0
        )
        return {
            "total_page_events": int(total_page_events),
            "unique_visitors": int(unique_visitors),
            "total_chat_interactions": int(total_chats),
            "avg_latency_ms": round(float(avg_latency), 1),
            "total_tokens": int(total_tokens),
            "total_feedback": int(total_feedback),
            "avg_feedback_score": round(float(avg_score), 2),
            "pass_rate": round(positive_feedback / total_feedback, 3)
            if total_feedback
            else 0.0,
        }
