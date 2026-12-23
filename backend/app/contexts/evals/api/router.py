"""Thin FastAPI router for the evals bounded context."""

from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.contexts.evals.app.use_cases import compute_eval_run
from app.contexts.evals.domain.models import (
    EvalCaseResult,
    EvalRun,
    PromptExperiment,
)
from app.contexts.evals.infra.repository import PostgresEvalsRepository
from app.core.db import get_db

router = APIRouter(prefix="/api/evals", tags=["evals"])


class PromptExperimentCreateDTO(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    system_prompt: str = ""
    user_prompt: str = Field(min_length=1)
    model: str = Field(min_length=1, max_length=160)
    provider: str = Field(default="local", max_length=80)
    temperature: float = Field(default=0.2, ge=0.0, le=2.0)
    response_text: str = ""
    latency_ms: int = Field(default=0, ge=0)
    prompt_tokens: int = Field(default=0, ge=0)
    completion_tokens: int = Field(default=0, ge=0)
    total_tokens: int = Field(default=0, ge=0)
    rating: int | None = Field(default=None, ge=1, le=5)
    notes: str | None = None
    tags: list[str] = Field(default_factory=list)


class EvalCaseInputDTO(BaseModel):
    case_name: str = Field(min_length=1, max_length=160)
    category: str = Field(min_length=1, max_length=80)
    input_prompt: str = Field(min_length=1)
    expected_criteria: str = Field(min_length=1)
    actual_output: str = ""
    passed: bool
    score: float = Field(ge=0.0, le=1.0)
    latency_ms: int = Field(default=0, ge=0)
    tokens: int = Field(default=0, ge=0)
    qualitative_notes: str | None = None


class EvalRunCreateDTO(BaseModel):
    suite_name: str = Field(min_length=1, max_length=160)
    prompt_version: str = Field(min_length=1, max_length=80)
    model: str = Field(min_length=1, max_length=160)
    provider: str = Field(default="local", max_length=80)
    notes: str | None = None
    results: list[EvalCaseInputDTO] = Field(default_factory=list)


@router.post(
    "/prompts",
    response_model=PromptExperiment,
    status_code=status.HTTP_201_CREATED,
)
def create_prompt_experiment(
    payload: PromptExperimentCreateDTO,
    db: Session = Depends(get_db),
) -> PromptExperiment:
    data = payload.model_dump()
    if data["total_tokens"] == 0 and (
        data["prompt_tokens"] or data["completion_tokens"]
    ):
        data["total_tokens"] = data["prompt_tokens"] + data["completion_tokens"]
    experiment = PromptExperiment(**data)
    return PostgresEvalsRepository(db).save_prompt_experiment(experiment)


@router.get("/prompts", response_model=list[PromptExperiment])
def get_prompt_experiments(
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> list[PromptExperiment]:
    return PostgresEvalsRepository(db).list_prompt_experiments(limit=limit)


@router.post(
    "/runs",
    response_model=EvalRun,
    status_code=status.HTTP_201_CREATED,
)
def create_eval_run(
    payload: EvalRunCreateDTO,
    db: Session = Depends(get_db),
) -> EvalRun:
    run_id = uuid4()
    results = [
        EvalCaseResult(run_id=run_id, **case.model_dump())
        for case in payload.results
    ]
    run = compute_eval_run(
        run_id=run_id,
        suite_name=payload.suite_name,
        prompt_version=payload.prompt_version,
        model=payload.model,
        provider=payload.provider,
        results=results,
        notes=payload.notes,
    )
    return PostgresEvalsRepository(db).save_eval_run(run)


@router.get("/runs", response_model=list[EvalRun])
def get_eval_runs(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[EvalRun]:
    return PostgresEvalsRepository(db).list_eval_runs(limit=limit)


@router.get("/runs/{run_id}/results", response_model=list[EvalCaseResult])
def get_eval_run_results(
    run_id: UUID,
    db: Session = Depends(get_db),
) -> list[EvalCaseResult]:
    return PostgresEvalsRepository(db).list_eval_results(run_id)
