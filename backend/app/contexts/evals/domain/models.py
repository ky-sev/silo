"""Pure Pydantic v2 domain models for the evals bounded context.

Zero FastAPI, SQLAlchemy, or LLM imports.
"""

from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

NonEmptyStr = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class PromptExperiment(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: UUID = Field(default_factory=uuid4)
    name: NonEmptyStr = Field(max_length=160)
    system_prompt: str = ""
    user_prompt: NonEmptyStr
    model: NonEmptyStr = Field(max_length=160)
    provider: NonEmptyStr = Field(default="local", max_length=80)
    temperature: Annotated[float, Field(ge=0.0, le=2.0)] = 0.2
    response_text: str = ""
    latency_ms: Annotated[int, Field(ge=0)] = 0
    prompt_tokens: Annotated[int, Field(ge=0)] = 0
    completion_tokens: Annotated[int, Field(ge=0)] = 0
    total_tokens: Annotated[int, Field(ge=0)] = 0
    rating: Annotated[int | None, Field(ge=1, le=5)] = None
    notes: str | None = None
    tags: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class EvalCaseResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: UUID = Field(default_factory=uuid4)
    run_id: UUID
    case_name: NonEmptyStr = Field(max_length=160)
    category: NonEmptyStr = Field(max_length=80)
    input_prompt: NonEmptyStr
    expected_criteria: NonEmptyStr
    actual_output: str = ""
    passed: bool
    score: Annotated[float, Field(ge=0.0, le=1.0)]
    latency_ms: Annotated[int, Field(ge=0)] = 0
    tokens: Annotated[int, Field(ge=0)] = 0
    qualitative_notes: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class EvalRun(BaseModel):
    model_config = ConfigDict(frozen=True)

    id: UUID = Field(default_factory=uuid4)
    suite_name: NonEmptyStr = Field(max_length=160)
    prompt_version: NonEmptyStr = Field(max_length=80)
    model: NonEmptyStr = Field(max_length=160)
    provider: NonEmptyStr = Field(default="local", max_length=80)
    total_cases: Annotated[int, Field(ge=0)]
    passed_cases: Annotated[int, Field(ge=0)]
    pass_rate: Annotated[float, Field(ge=0.0, le=1.0)]
    avg_latency_ms: Annotated[float, Field(ge=0.0)]
    avg_score: Annotated[float, Field(ge=0.0, le=1.0)]
    notes: str | None = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    results: list[EvalCaseResult] = Field(default_factory=list)
