"""PostgreSQL connection and cached query helpers for the Silo Streamlit console.

Uses `st.connection("sql", ...)` for cached SQL reads and parameterized
SQLAlchemy sessions (or FastAPI endpoints) for writes.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
from typing import Any
from uuid import UUID, uuid4

import httpx
import pandas as pd
from sqlalchemy import text
import streamlit as st

_ROOT_ENV = Path(__file__).resolve().parents[2] / ".env"

_WRITE_KEYWORD_RE = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE|GRANT|REVOKE|COPY|CALL|DO)\b",
    re.IGNORECASE,
)


def _read_root_env() -> dict[str, str]:
    values: dict[str, str] = {}
    if not _ROOT_ENV.exists():
        return values
    try:
        for line in _ROOT_ENV.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            k, v = stripped.split("=", 1)
            values[k.strip()] = v.strip().strip('"').strip("'")
    except OSError:
        pass
    return values


def get_env_default(key: str, fallback: str) -> str:
    env_val = os.getenv(key)
    if env_val:
        return env_val
    file_vals = _read_root_env()
    return file_vals.get(key) or fallback


def get_database_url() -> str:
    return get_env_default(
        "DATABASE_URL",
        "postgresql+psycopg://silo:silo@localhost:5432/silo",
    )


def get_api_base_url() -> str:
    return get_env_default("API_BASE_URL", "http://localhost:8000").rstrip("/")


def get_sql_connection():
    """Return Streamlit's managed SQLConnection (already cached by Streamlit)."""
    return st.connection("silo_pg", type="sql", url=get_database_url())


def query_df(
    sql: str,
    *,
    params: dict[str, Any] | None = None,
    ttl: int | str = "30s",
) -> tuple[pd.DataFrame, str | None]:
    """Run a cached read query via `st.connection` and return `(df, error_message)`."""
    try:
        conn = get_sql_connection()
        df = conn.query(sql, params=params, ttl=ttl)
        return df, None
    except Exception as exc:
        return pd.DataFrame(), str(exc)


def check_db_status() -> tuple[bool, str]:
    """Check PostgreSQL health and return `(ok, version_or_error)`."""
    df, err = query_df("SELECT version() AS version", ttl="15s")
    if err:
        return False, err
    if df.empty:
        return False, "Empty response from PostgreSQL."
    return True, str(df.iloc[0]["version"])


def check_backend_health() -> tuple[bool, dict[str, Any] | str]:
    """Ping FastAPI `/health` endpoint."""
    url = f"{get_api_base_url()}/health"
    try:
        resp = httpx.get(url, timeout=3.0)
        resp.raise_for_status()
        return True, resp.json()
    except Exception as exc:
        return False, str(exc)


def get_sync_status() -> dict[str, Any]:
    """Fetch local self-hosted Langfuse status from FastAPI."""
    url = f"{get_api_base_url()}/api/telemetry/sync/status"
    try:
        resp = httpx.get(url, timeout=3.0)
        resp.raise_for_status()
        data = resp.json()
        if isinstance(data, dict):
            return data
    except Exception:
        pass
    public_url = get_env_default("LANGFUSE_PUBLIC_URL", "http://localhost:3000")
    return {
        "langfuse_configured": False,
        "langfuse_reachable": False,
        "langfuse_base_url": get_env_default("LANGFUSE_BASE_URL", "http://localhost:3000"),
        "langfuse_public_url": public_url,
    }


def trigger_langfuse_sync(*, limit: int = 50) -> tuple[bool, dict[str, Any] | str]:
    """Trigger FastAPI sync from local self-hosted Langfuse into PostgreSQL."""
    url = f"{get_api_base_url()}/api/telemetry/sync/langfuse"
    try:
        resp = httpx.post(url, json={"limit": limit}, timeout=25.0)
        if resp.status_code >= 400:
            try:
                detail = resp.json().get("detail") or resp.text
            except Exception:
                detail = resp.text
            return False, str(detail)
        st.cache_data.clear()
        return True, resp.json()
    except Exception as exc:
        return False, str(exc)


def insert_interaction_feedback(
    *,
    interaction_id: str | UUID,
    score: int,
    verdict: str,
    sentiment: str,
    tags: list[str],
    notes: str,
    reviewer: str = "owner",
) -> tuple[bool, str]:
    """Persist qualitative feedback for a CopilotChat interaction + domain event."""
    fb_id = str(uuid4())
    ev_id = str(uuid4())
    inter_id = str(interaction_id)
    try:
        conn = get_sql_connection()
        with conn.session as session:
            session.execute(
                text(
                    """
                    INSERT INTO telemetry.interaction_feedback
                        (id, interaction_id, score, verdict, sentiment, tags, notes, reviewer, created_at)
                    VALUES
                        (:id, :interaction_id, :score, :verdict, :sentiment, CAST(:tags AS jsonb), :notes, :reviewer, NOW())
                    """
                ),
                {
                    "id": fb_id,
                    "interaction_id": inter_id,
                    "score": score,
                    "verdict": verdict,
                    "sentiment": sentiment,
                    "tags": json.dumps(tags),
                    "notes": notes.strip() or None,
                    "reviewer": reviewer.strip() or "owner",
                },
            )
            session.execute(
                text(
                    """
                    INSERT INTO telemetry.domain_events
                        (id, event_type, aggregate_type, aggregate_id, context, payload, created_at)
                    VALUES
                        (:id, 'telemetry.feedback_submitted', 'interaction_feedback', :agg_id, 'telemetry', CAST(:payload AS jsonb), NOW())
                    """
                ),
                {
                    "id": ev_id,
                    "agg_id": fb_id,
                    "payload": json.dumps(
                        {
                            "interaction_id": inter_id,
                            "score": score,
                            "verdict": verdict,
                            "sentiment": sentiment,
                            "tags": tags,
                            "reviewer": reviewer,
                        }
                    ),
                },
            )
            session.commit()
        st.cache_data.clear()
        return True, fb_id
    except Exception as exc:
        return False, str(exc)


def save_prompt_experiment_row(
    *,
    name: str,
    system_prompt: str,
    user_prompt: str,
    model: str,
    provider: str,
    temperature: float,
    response_text: str,
    latency_ms: int,
    prompt_tokens: int,
    completion_tokens: int,
    total_tokens: int,
    rating: int | None,
    notes: str | None,
    tags: list[str],
) -> tuple[bool, str]:
    """Save a prompt lab experiment directly into `evals.prompt_experiments`."""
    exp_id = str(uuid4())
    try:
        conn = get_sql_connection()
        with conn.session as session:
            session.execute(
                text(
                    """
                    INSERT INTO evals.prompt_experiments
                        (id, name, system_prompt, user_prompt, model, provider, temperature,
                         response_text, latency_ms, prompt_tokens, completion_tokens,
                         total_tokens, rating, notes, tags, created_at)
                    VALUES
                        (:id, :name, :system_prompt, :user_prompt, :model, :provider, :temperature,
                         :response_text, :latency_ms, :prompt_tokens, :completion_tokens,
                         :total_tokens, :rating, :notes, CAST(:tags AS jsonb), NOW())
                    """
                ),
                {
                    "id": exp_id,
                    "name": name,
                    "system_prompt": system_prompt,
                    "user_prompt": user_prompt,
                    "model": model,
                    "provider": provider,
                    "temperature": temperature,
                    "response_text": response_text,
                    "latency_ms": latency_ms,
                    "prompt_tokens": prompt_tokens,
                    "completion_tokens": completion_tokens,
                    "total_tokens": total_tokens,
                    "rating": rating,
                    "notes": notes,
                    "tags": json.dumps(tags),
                },
            )
            session.commit()
        st.cache_data.clear()
        return True, exp_id
    except Exception as exc:
        return False, str(exc)


def save_eval_run_rows(
    *,
    suite_name: str,
    prompt_version: str,
    model: str,
    provider: str,
    notes: str | None,
    case_results: list[dict[str, Any]],
) -> tuple[bool, str]:
    """Persist an eval run + its case results into `evals.eval_runs` and `evals.eval_results`."""
    run_id = str(uuid4())
    total = len(case_results)
    passed = sum(1 for c in case_results if c["passed"])
    pass_rate = round(passed / total, 4) if total else 0.0
    avg_latency = round(sum(c["latency_ms"] for c in case_results) / total, 1) if total else 0.0
    avg_score = round(sum(c["score"] for c in case_results) / total, 4) if total else 0.0

    try:
        conn = get_sql_connection()
        with conn.session as session:
            session.execute(
                text(
                    """
                    INSERT INTO evals.eval_runs
                        (id, suite_name, prompt_version, model, provider, total_cases,
                         passed_cases, pass_rate, avg_latency_ms, avg_score, notes, created_at)
                    VALUES
                        (:id, :suite_name, :prompt_version, :model, :provider, :total_cases,
                         :passed_cases, :pass_rate, :avg_latency_ms, :avg_score, :notes, NOW())
                    """
                ),
                {
                    "id": run_id,
                    "suite_name": suite_name,
                    "prompt_version": prompt_version,
                    "model": model,
                    "provider": provider,
                    "total_cases": total,
                    "passed_cases": passed,
                    "pass_rate": pass_rate,
                    "avg_latency_ms": avg_latency,
                    "avg_score": avg_score,
                    "notes": notes,
                },
            )
            for case in case_results:
                session.execute(
                    text(
                        """
                        INSERT INTO evals.eval_results
                            (id, run_id, case_name, category, input_prompt, expected_criteria,
                             actual_output, passed, score, latency_ms, tokens, qualitative_notes, created_at)
                        VALUES
                            (:id, :run_id, :case_name, :category, :input_prompt, :expected_criteria,
                             :actual_output, :passed, :score, :latency_ms, :tokens, :qualitative_notes, NOW())
                        """
                    ),
                    {
                        "id": str(uuid4()),
                        "run_id": run_id,
                        "case_name": case["case_name"],
                        "category": case["category"],
                        "input_prompt": case["input_prompt"],
                        "expected_criteria": case["expected_criteria"],
                        "actual_output": case["actual_output"],
                        "passed": case["passed"],
                        "score": case["score"],
                        "latency_ms": case["latency_ms"],
                        "tokens": case["tokens"],
                        "qualitative_notes": case.get("qualitative_notes"),
                    },
                )
            session.execute(
                text(
                    """
                    INSERT INTO telemetry.domain_events
                        (id, event_type, aggregate_type, aggregate_id, context, payload, created_at)
                    VALUES
                        (:id, 'evals.run_completed', 'eval_run', :run_id, 'evals', CAST(:payload AS jsonb), NOW())
                    """
                ),
                {
                    "id": str(uuid4()),
                    "run_id": run_id,
                    "payload": json.dumps(
                        {
                            "suite_name": suite_name,
                            "prompt_version": prompt_version,
                            "model": model,
                            "pass_rate": pass_rate,
                            "avg_latency_ms": avg_latency,
                        }
                    ),
                },
            )
            session.commit()
        st.cache_data.clear()
        return True, run_id
    except Exception as exc:
        return False, str(exc)


def run_readonly_sql(sql: str) -> tuple[pd.DataFrame, str | None]:
    """Execute a read-only SQL query (`SELECT`, `WITH`, or `EXPLAIN`) safely."""
    cleaned = sql.strip().rstrip(";")
    if not cleaned:
        return pd.DataFrame(), "Enter a SQL query to run."
    first_word = cleaned.split(None, 1)[0].upper()
    if first_word not in {"SELECT", "WITH", "EXPLAIN", "SHOW"}:
        return (
            pd.DataFrame(),
            "Read-only inspector: only SELECT, WITH, SHOW, or EXPLAIN queries are permitted.",
        )
    if _WRITE_KEYWORD_RE.search(cleaned):
        return (
            pd.DataFrame(),
            "Write or DDL statements are blocked in the read-only SQL inspector.",
        )
    return query_df(cleaned, ttl=0)
