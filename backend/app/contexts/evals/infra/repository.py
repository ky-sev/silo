"""PostgreSQL repository implementation for the evals bounded context."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.contexts.evals.domain.models import (
    EvalCaseResult,
    EvalRun,
    PromptExperiment,
)
from app.contexts.evals.infra.models import (
    EvalResultORM,
    EvalRunORM,
    PromptExperimentORM,
)


def _to_domain_experiment(row: PromptExperimentORM) -> PromptExperiment:
    return PromptExperiment(
        id=row.id,
        name=row.name,
        system_prompt=row.system_prompt,
        user_prompt=row.user_prompt,
        model=row.model,
        provider=row.provider,
        temperature=row.temperature,
        response_text=row.response_text,
        latency_ms=row.latency_ms,
        prompt_tokens=row.prompt_tokens,
        completion_tokens=row.completion_tokens,
        total_tokens=row.total_tokens,
        rating=row.rating,
        notes=row.notes,
        tags=list(row.tags or []),
        created_at=row.created_at,
    )


def _to_domain_result(row: EvalResultORM) -> EvalCaseResult:
    return EvalCaseResult(
        id=row.id,
        run_id=row.run_id,
        case_name=row.case_name,
        category=row.category,
        input_prompt=row.input_prompt,
        expected_criteria=row.expected_criteria,
        actual_output=row.actual_output,
        passed=row.passed,
        score=row.score,
        latency_ms=row.latency_ms,
        tokens=row.tokens,
        qualitative_notes=row.qualitative_notes,
        created_at=row.created_at,
    )


def _to_domain_run(row: EvalRunORM, results: list[EvalCaseResult]) -> EvalRun:
    return EvalRun(
        id=row.id,
        suite_name=row.suite_name,
        prompt_version=row.prompt_version,
        model=row.model,
        provider=row.provider,
        total_cases=row.total_cases,
        passed_cases=row.passed_cases,
        pass_rate=row.pass_rate,
        avg_latency_ms=row.avg_latency_ms,
        avg_score=row.avg_score,
        notes=row.notes,
        created_at=row.created_at,
        results=results,
    )


class PostgresEvalsRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def save_prompt_experiment(
        self, experiment: PromptExperiment
    ) -> PromptExperiment:
        row = PromptExperimentORM(
            id=experiment.id,
            name=experiment.name,
            system_prompt=experiment.system_prompt,
            user_prompt=experiment.user_prompt,
            model=experiment.model,
            provider=experiment.provider,
            temperature=experiment.temperature,
            response_text=experiment.response_text,
            latency_ms=experiment.latency_ms,
            prompt_tokens=experiment.prompt_tokens,
            completion_tokens=experiment.completion_tokens,
            total_tokens=experiment.total_tokens,
            rating=experiment.rating,
            notes=experiment.notes,
            tags=experiment.tags,
            created_at=experiment.created_at,
        )
        self._session.add(row)
        self._session.commit()
        return experiment

    def list_prompt_experiments(self, limit: int = 100) -> list[PromptExperiment]:
        stmt = (
            select(PromptExperimentORM)
            .order_by(PromptExperimentORM.created_at.desc())
            .limit(limit)
        )
        return [_to_domain_experiment(r) for r in self._session.scalars(stmt).all()]

    def save_eval_run(self, run: EvalRun) -> EvalRun:
        run_row = EvalRunORM(
            id=run.id,
            suite_name=run.suite_name,
            prompt_version=run.prompt_version,
            model=run.model,
            provider=run.provider,
            total_cases=run.total_cases,
            passed_cases=run.passed_cases,
            pass_rate=run.pass_rate,
            avg_latency_ms=run.avg_latency_ms,
            avg_score=run.avg_score,
            notes=run.notes,
            created_at=run.created_at,
        )
        result_rows = [
            EvalResultORM(
                id=item.id,
                run_id=run.id,
                case_name=item.case_name,
                category=item.category,
                input_prompt=item.input_prompt,
                expected_criteria=item.expected_criteria,
                actual_output=item.actual_output,
                passed=item.passed,
                score=item.score,
                latency_ms=item.latency_ms,
                tokens=item.tokens,
                qualitative_notes=item.qualitative_notes,
                created_at=item.created_at,
            )
            for item in run.results
        ]
        self._session.add(run_row)
        self._session.flush()
        self._session.add_all(result_rows)
        self._session.commit()
        return run

    def list_eval_runs(self, limit: int = 50) -> list[EvalRun]:
        stmt = select(EvalRunORM).order_by(EvalRunORM.created_at.desc()).limit(limit)
        runs = self._session.scalars(stmt).all()
        return [_to_domain_run(r, self.list_eval_results(r.id)) for r in runs]

    def list_eval_results(self, run_id: UUID) -> list[EvalCaseResult]:
        stmt = (
            select(EvalResultORM)
            .where(EvalResultORM.run_id == run_id)
            .order_by(EvalResultORM.created_at.asc())
        )
        return [_to_domain_result(r) for r in self._session.scalars(stmt).all()]
