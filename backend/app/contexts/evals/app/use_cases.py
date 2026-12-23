"""Application-layer contracts and use cases for prompt testing and evals."""

from typing import Protocol
from uuid import UUID

from app.contexts.evals.domain.models import (
    EvalCaseResult,
    EvalRun,
    PromptExperiment,
)


class EvalsRepository(Protocol):
    def save_prompt_experiment(self, experiment: PromptExperiment) -> PromptExperiment: ...
    def list_prompt_experiments(self, limit: int = 100) -> list[PromptExperiment]: ...
    def save_eval_run(self, run: EvalRun) -> EvalRun: ...
    def list_eval_runs(self, limit: int = 50) -> list[EvalRun]: ...
    def list_eval_results(self, run_id: UUID) -> list[EvalCaseResult]: ...


def compute_eval_run(
    *,
    run_id: UUID,
    suite_name: str,
    prompt_version: str,
    model: str,
    provider: str,
    results: list[EvalCaseResult],
    notes: str | None = None,
) -> EvalRun:
    total = len(results)
    passed = sum(1 for r in results if r.passed)
    pass_rate = round(passed / total, 4) if total else 0.0
    avg_latency = round(sum(r.latency_ms for r in results) / total, 1) if total else 0.0
    avg_score = round(sum(r.score for r in results) / total, 4) if total else 0.0
    return EvalRun(
        id=run_id,
        suite_name=suite_name,
        prompt_version=prompt_version,
        model=model,
        provider=provider,
        total_cases=total,
        passed_cases=passed,
        pass_rate=pass_rate,
        avg_latency_ms=avg_latency,
        avg_score=avg_score,
        notes=notes,
        results=results,
    )
