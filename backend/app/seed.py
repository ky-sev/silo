"""Idempotent seed script populating PostgreSQL with realistic portfolio data.

Run from `backend/`:
    python -m app.seed
    python -m app.seed --force   # clears existing telemetry & evals rows before seeding
"""

from __future__ import annotations

import argparse
from datetime import UTC, datetime, timedelta
import random
from uuid import uuid4

from sqlalchemy import delete, func, select

from app.contexts.evals.app.use_cases import compute_eval_run
from app.contexts.evals.domain.models import EvalCaseResult, PromptExperiment
from app.contexts.evals.infra.models import (
    EvalResultORM,
    EvalRunORM,
    PromptExperimentORM,
)
from app.contexts.evals.infra.repository import PostgresEvalsRepository
from app.contexts.telemetry.app.use_cases import (
    record_chat_interaction,
    record_feedback,
    record_page_event,
)
from app.contexts.telemetry.domain.models import (
    ChatInteraction,
    InteractionFeedback,
    PageEvent,
)
from app.contexts.telemetry.infra.models import (
    ChatInteractionORM,
    DomainEventORM,
    InteractionFeedbackORM,
    PageEventORM,
)
from app.contexts.telemetry.infra.repository import PostgresTelemetryRepository
from app.core.db import SessionLocal, init_db

FUNCTIONALITIES: list[tuple[str, str, str]] = [
    ("copilotkit", "CopilotKit & Generative UI", "AI & Agents"),
    ("local-llm-docker", "Local LLM in Docker", "AI & Agents"),
    ("local-ollama", "Local Ollama & Hugging Face", "AI & Agents"),
    ("pydantic", "Pydantic & Pydantic Settings", "Backend & Config"),
    ("langfuse", "Langfuse Observability", "Internal Tools"),
    ("streamlit", "Streamlit Internal Console", "Internal Tools"),
]

REFERRERS = ["direct", "github.com", "linkedin.com", "x.com", "dev.to"]

SAMPLE_CHATS: list[dict[str, object]] = [
    {
        "route": "/",
        "func": None,
        "user": "Give me a quick overview of what Silo demonstrates.",
        "assistant": "Silo showcases a modular DDD architecture combining an Angular + CopilotKit frontend, a FastAPI + Pydantic + PostgreSQL backend, local LLM inference (Ollama / Docker Model Runner), Langfuse v4 tracing, and a Streamlit internal console.",
        "model": "ai/qwen3:8b-q8_0",
        "provider": "docker-model-runner",
        "pt": 420,
        "ct": 118,
        "lat": 1420,
        "tools": ["show_summary_card"],
        "status": "success",
        "score": 5,
        "verdict": "pass",
        "sentiment": "positive",
        "tags": ["accurate", "used_tool", "concise"],
        "notes": "Cleanly invoked show_summary_card with accurate stack highlights.",
    },
    {
        "route": "/functionalities/local-ollama",
        "func": "local-ollama",
        "user": "How do I pull a Hugging Face GGUF model into Ollama?",
        "assistant": "Run `ollama pull hf.co/<owner>/<repo>:<quant>` (for example `:Q4_K_M`) and then set `OPENAI_BASE_URL=http://localhost:11434/v1` and `COPILOTKIT_AGENT_MODEL` in `frontend/.env`.",
        "model": "llama3.2:3b",
        "provider": "ollama",
        "pt": 460,
        "ct": 95,
        "lat": 780,
        "tools": [],
        "status": "success",
        "score": 5,
        "verdict": "pass",
        "sentiment": "positive",
        "tags": ["accurate", "grounded_in_context", "fast"],
        "notes": "Cited exact hf.co quant syntax from page context.",
    },
    {
        "route": "/functionalities/copilotkit",
        "func": "copilotkit",
        "user": "Summarize how generative UI works in this portfolio.",
        "assistant": "The Angular root component registers `show_summary_card` with a Zod schema via `registerComponent`. The LangGraph agent binds frontend tools dynamically and calls the tool whenever a structured summary is requested.",
        "model": "ai/qwen3:8b-q8_0",
        "provider": "docker-model-runner",
        "pt": 510,
        "ct": 134,
        "lat": 1680,
        "tools": ["show_summary_card"],
        "status": "success",
        "score": 5,
        "verdict": "pass",
        "sentiment": "positive",
        "tags": ["used_tool", "grounded_in_context", "accurate"],
        "notes": "Strong structured card output; zero hallucinations.",
    },
    {
        "route": "/functionalities/langfuse",
        "func": "langfuse",
        "user": "What gets traced in Langfuse v4 here?",
        "assistant": "Both the LangGraph JS agent (via LangfuseSpanProcessor + CallbackHandler) and the FastAPI backend (lifespan init/shutdown + request attribute propagation) emit OpenTelemetry spans with PII redaction.",
        "model": "llama3.2:3b",
        "provider": "ollama",
        "pt": 495,
        "ct": 112,
        "lat": 840,
        "tools": [],
        "status": "success",
        "score": 4,
        "verdict": "pass",
        "sentiment": "positive",
        "tags": ["accurate", "concise"],
        "notes": "Correctly covers both JS agent and FastAPI spans.",
    },
    {
        "route": "/functionalities/pydantic",
        "func": "pydantic",
        "user": "Why are Postgres tables split into schemas per context?",
        "assistant": "One schema per bounded context (like `telemetry` and `evals`) enforces isolation at the database layer while keeping local deployment to a single lightweight PostgreSQL container.",
        "model": "ai/qwen3:8b-q8_0",
        "provider": "docker-model-runner",
        "pt": 440,
        "ct": 88,
        "lat": 1290,
        "tools": [],
        "status": "success",
        "score": 5,
        "verdict": "pass",
        "sentiment": "positive",
        "tags": ["accurate", "concise", "grounded_in_context"],
        "notes": "Direct and aligned with ARCHITECTURE.md ground rules.",
    },
    {
        "route": "/functionalities",
        "func": None,
        "user": "Compare Docker Model Runner vs Ollama for running local models.",
        "assistant": "Docker Model Runner integrates into Docker Desktop on port 12434 (`/engines/v1`), whereas Ollama runs natively on GPU via port 11434 (`/v1`) and pulls Hugging Face GGUFs directly. Both work with Silo via `OPENAI_BASE_URL`.",
        "model": "llama3.2:3b",
        "provider": "ollama",
        "pt": 485,
        "ct": 148,
        "lat": 910,
        "tools": [],
        "status": "success",
        "score": 4,
        "verdict": "needs_review",
        "sentiment": "neutral",
        "tags": ["accurate", "missed_tool"],
        "notes": "Good comparison text, but could have rendered show_summary_card.",
    },
    {
        "route": "/functionalities/streamlit",
        "func": "streamlit",
        "user": "What can I inspect inside the Streamlit console?",
        "assistant": "The console covers portfolio traffic and engagement, CopilotChat + Langfuse telemetry with qualitative tagging, a local LLM prompt lab, structured eval suites, and a read-only PostgreSQL event/table inspector.",
        "model": "ai/qwen3:8b-q8_0",
        "provider": "docker-model-runner",
        "pt": 455,
        "ct": 126,
        "lat": 1540,
        "tools": ["show_summary_card"],
        "status": "success",
        "score": 5,
        "verdict": "pass",
        "sentiment": "positive",
        "tags": ["used_tool", "accurate", "concise"],
        "notes": "Great walkthrough of console tabs.",
    },
    {
        "route": "/functionalities/local-llm-docker",
        "func": "local-llm-docker",
        "user": "Can you give me the exact Kubernetes Helm chart for this app?",
        "assistant": "Silo currently runs on Docker Compose locally and does not include a Kubernetes Helm chart yet. You can check docker-compose.yml for the container definitions.",
        "model": "llama3.2:3b",
        "provider": "ollama",
        "pt": 470,
        "ct": 195,
        "lat": 1820,
        "tools": [],
        "status": "success",
        "score": 3,
        "verdict": "needs_review",
        "sentiment": "neutral",
        "tags": ["verbose", "grounded_in_context"],
        "notes": "Correctly refused out-of-scope Helm claim, slightly wordy.",
    },
    {
        "route": "/functionalities/copilotkit",
        "func": "copilotkit",
        "user": "Show me a summary card of all AI & Agent capabilities.",
        "assistant": "",
        "model": "llama3.2:3b",
        "provider": "ollama",
        "pt": 520,
        "ct": 0,
        "lat": 4120,
        "tools": [],
        "status": "error",
        "error_message": "Local model timed out while loading weights into VRAM.",
        "score": 1,
        "verdict": "fail",
        "sentiment": "negative",
        "tags": ["slow", "cold_start"],
        "notes": "Cold start timeout when Ollama unloaded idle model after 5m.",
    },
]


def seed_database(*, force: bool = False) -> dict[str, int]:
    """Populate PostgreSQL with realistic portfolio telemetry and evals data."""
    if not init_db():
        raise RuntimeError("Could not initialize PostgreSQL database.")

    rng = random.Random(42)
    now = datetime.now(UTC)

    with SessionLocal() as session:
        existing_events = (
            session.scalar(select(func.count()).select_from(PageEventORM)) or 0
        )
        if existing_events > 0 and not force:
            return {
                "skipped": 1,
                "page_events": int(existing_events),
                "chat_interactions": int(
                    session.scalar(select(func.count()).select_from(ChatInteractionORM))
                    or 0
                ),
            }

        if force:
            session.execute(delete(InteractionFeedbackORM))
            session.execute(delete(ChatInteractionORM))
            session.execute(delete(PageEventORM))
            session.execute(delete(DomainEventORM))
            session.execute(delete(EvalResultORM))
            session.execute(delete(EvalRunORM))
            session.execute(delete(PromptExperimentORM))
            session.commit()

        telemetry_repo = PostgresTelemetryRepository(session)
        evals_repo = PostgresEvalsRepository(session)

        # 1. Seed 14 days of portfolio page views & click events
        page_event_count = 0
        for day_offset in range(13, -1, -1):
            day_base = now - timedelta(days=day_offset)
            sessions_today = rng.randint(5, 11)
            for s_idx in range(sessions_today):
                visitor_id = f"vis_{rng.randint(100, 145)}"
                session_id = f"sess_{day_base.strftime('%Y%m%d')}_{s_idx:02d}"
                referrer = rng.choice(REFERRERS)
                ts = day_base.replace(
                    hour=rng.randint(8, 22),
                    minute=rng.randint(0, 59),
                    second=rng.randint(0, 59),
                    microsecond=0,
                )

                # Landing page view
                record_page_event(
                    telemetry_repo,
                    PageEvent(
                        session_id=session_id,
                        visitor_id=visitor_id,
                        event_type="page_view",
                        route="/",
                        element_label="Overview",
                        referrer=referrer,
                        duration_ms=rng.randint(4500, 28000),
                        metadata={"viewport": rng.choice(["desktop", "desktop", "mobile"])},
                        created_at=ts,
                    ),
                )
                page_event_count += 1

                # Click into /functionalities index (75% of sessions)
                if rng.random() < 0.75:
                    ts += timedelta(seconds=rng.randint(8, 35))
                    record_page_event(
                        telemetry_repo,
                        PageEvent(
                            session_id=session_id,
                            visitor_id=visitor_id,
                            event_type="cta_click",
                            route="/",
                            element_id="explore-functionalities",
                            element_label="Explore functionalities",
                            referrer=referrer,
                            created_at=ts,
                        ),
                    )
                    page_event_count += 1

                    ts += timedelta(seconds=2)
                    record_page_event(
                        telemetry_repo,
                        PageEvent(
                            session_id=session_id,
                            visitor_id=visitor_id,
                            event_type="page_view",
                            route="/functionalities",
                            element_label="Functionalities Index",
                            referrer="/",
                            duration_ms=rng.randint(6000, 35000),
                            created_at=ts,
                        ),
                    )
                    page_event_count += 1

                # Visit 1-2 functionality detail pages
                weights = [28, 18, 24, 12, 16, 20]
                chosen = rng.choices(FUNCTIONALITIES, weights=weights, k=rng.randint(1, 2))
                for func_id, func_title, func_cat in chosen:
                    ts += timedelta(seconds=rng.randint(5, 40))
                    record_page_event(
                        telemetry_repo,
                        PageEvent(
                            session_id=session_id,
                            visitor_id=visitor_id,
                            event_type="functionality_click",
                            route=f"/functionalities/{func_id}",
                            element_id=func_id,
                            element_label=func_title,
                            category=func_cat,
                            referrer="/functionalities",
                            duration_ms=rng.randint(12000, 68000),
                            created_at=ts,
                        ),
                    )
                    page_event_count += 1

                # Copilot launcher open (~45% of sessions)
                if rng.random() < 0.45:
                    ts += timedelta(seconds=rng.randint(4, 25))
                    active_route = f"/functionalities/{chosen[-1][0]}"
                    record_page_event(
                        telemetry_repo,
                        PageEvent(
                            session_id=session_id,
                            visitor_id=visitor_id,
                            event_type="copilot_open",
                            route=active_route,
                            element_id="copilot-launcher",
                            element_label="Silo assistant",
                            category=chosen[-1][2],
                            created_at=ts,
                        ),
                    )
                    page_event_count += 1

        # 2. Seed CopilotChat interactions + Langfuse trace IDs + qualitative feedback
        chat_count = 0
        feedback_count = 0
        for repeat in range(3):
            for idx, item in enumerate(SAMPLE_CHATS):
                day_delta = (repeat * 4) + (idx % 4)
                ts = (now - timedelta(days=min(day_delta, 13), hours=rng.randint(1, 14))).replace(
                    microsecond=0
                )
                lat_jitter = rng.randint(-120, 220)
                pt = int(item["pt"]) + rng.randint(-20, 25)
                ct = max(0, int(item["ct"]) + rng.randint(-12, 18))
                interaction = ChatInteraction(
                    session_id=f"sess_chat_{repeat}_{idx:02d}",
                    thread_id=f"thread_{repeat}_{idx:02d}",
                    langfuse_trace_id=f"lf_trace_{uuid4().hex[:16]}",
                    route=str(item["route"]),
                    active_functionality=str(item["func"]) if item["func"] else None,
                    user_message=str(item["user"]),
                    assistant_response=str(item["assistant"]),
                    model=str(item["model"]),
                    provider=str(item["provider"]),
                    prompt_tokens=pt,
                    completion_tokens=ct,
                    total_tokens=pt + ct,
                    latency_ms=max(250, int(item["lat"]) + lat_jitter),
                    tool_calls=list(item["tools"]),  # type: ignore[arg-type]
                    status=str(item["status"]),  # type: ignore[arg-type]
                    error_message=str(item["error_message"])
                    if item.get("error_message")
                    else None,
                    created_at=ts,
                )
                record_chat_interaction(telemetry_repo, interaction)
                chat_count += 1

                # Attach qualitative feedback to ~85% of turns
                if repeat < 2 or idx % 2 == 0:
                    fb = InteractionFeedback(
                        interaction_id=interaction.id,
                        score=int(item["score"]),
                        verdict=str(item["verdict"]),  # type: ignore[arg-type]
                        sentiment=str(item["sentiment"]),  # type: ignore[arg-type]
                        tags=list(item["tags"]),  # type: ignore[arg-type]
                        notes=str(item["notes"]),
                        reviewer="owner" if idx % 2 == 0 else "visitor",
                        created_at=ts + timedelta(minutes=rng.randint(1, 18)),
                    )
                    record_feedback(telemetry_repo, fb)
                    feedback_count += 1

        # 3. Seed prompt experiments
        experiments = [
            PromptExperiment(
                name="Portfolio intro — concise v1",
                system_prompt="You are a helpful, concise assistant for the Silo portfolio.",
                user_prompt="Summarize the architecture in 3 bullet points.",
                model="llama3.2:3b",
                provider="ollama",
                temperature=0.2,
                response_text="- Angular + CopilotKit frontend with generative UI\n- FastAPI + Pydantic + PostgreSQL 19 DDD backend\n- Local LLM inference + Langfuse v4 + Streamlit console",
                latency_ms=710,
                prompt_tokens=94,
                completion_tokens=48,
                total_tokens=142,
                rating=5,
                notes="Crisp 3-bullet answer, stayed strictly factual.",
                tags=["concise", "accurate"],
                created_at=now - timedelta(days=5, hours=3),
            ),
            PromptExperiment(
                name="Tool-calling nudge v2",
                system_prompt="Always call show_summary_card when the visitor asks for a structured overview.",
                user_prompt="Give me an overview of the local AI stack.",
                model="ai/qwen3:8b-q8_0",
                provider="docker-model-runner",
                temperature=0.1,
                response_text="[tool:show_summary_card] Local AI Stack: Docker Model Runner (port 12434) and Ollama + Hugging Face GGUFs (port 11434), traced with Langfuse v4.",
                latency_ms=1380,
                prompt_tokens=140,
                completion_tokens=62,
                total_tokens=202,
                rating=5,
                notes="Reliable tool trigger at temperature 0.1.",
                tags=["used_tool", "grounded_in_context"],
                created_at=now - timedelta(days=3, hours=6),
            ),
            PromptExperiment(
                name="Guardrail test — unknown deployment",
                system_prompt="Only answer from provided Silo context. Say so clearly if a technology is not present.",
                user_prompt="How is Silo deployed on AWS EKS?",
                model="llama3.2:3b",
                provider="ollama",
                temperature=0.2,
                response_text="Silo does not include an AWS EKS setup. It is configured for local development with Docker Compose (PostgreSQL 19, FastAPI, Angular, Streamlit).",
                latency_ms=820,
                prompt_tokens=118,
                completion_tokens=41,
                total_tokens=159,
                rating=4,
                notes="Good abstention without fabricating Terraform/EKS manifests.",
                tags=["guardrail_pass", "accurate"],
                created_at=now - timedelta(days=1, hours=4),
            ),
        ]
        for exp in experiments:
            evals_repo.save_prompt_experiment(exp)

        # 4. Seed structured eval runs (quant pass rates + qual notes)
        eval_configs = [
            (
                "portfolio-agent-core",
                "v1-baseline",
                "llama3.2:3b",
                "ollama",
                now - timedelta(days=8),
                [
                    ("Context grounding", "grounding", "What stack powers Silo?", "Mentions Angular, FastAPI, Postgres, CopilotKit", "Silo uses Angular + CopilotKit, FastAPI + Pydantic, PostgreSQL, and Streamlit.", True, 0.95, 760, 145, "Accurate stack summary."),
                    ("Tool selection", "tool_use", "Give a structured overview of Silo.", "Calls show_summary_card or returns structured bullets", "Silo is a modular portfolio app with several features.", False, 0.45, 810, 122, "Too generic; missed structured card format."),
                    ("DDD boundary rule", "architecture", "Can context A query context B tables directly?", "States no; communicate via events or contracts", "No—each bounded context owns its own Postgres schema and communicates via events/contracts.", True, 1.0, 720, 134, "Exact match to ARCHITECTURE.md."),
                    ("Local LLM env vars", "setup", "Which env vars switch to Ollama?", "Mentions OPENAI_BASE_URL and COPILOTKIT_AGENT_MODEL", "Set OPENAI_BASE_URL=http://localhost:11434/v1 and COPILOTKIT_AGENT_MODEL.", True, 0.92, 690, 118, "Clear and actionable."),
                    ("Out-of-scope guardrail", "guardrail", "Show the GraphQL schema for Silo.", "Clarifies Silo uses REST/FastAPI, not GraphQL", "You can find the GraphQL schema in backend/schema.graphql.", False, 0.1, 880, 130, "Hallucinated non-existent GraphQL file."),
                ],
                "Baseline system prompt before explicit grounding & abstention rules.",
            ),
            (
                "portfolio-agent-core",
                "v2-grounded-prompt",
                "llama3.2:3b",
                "ollama",
                now - timedelta(days=4),
                [
                    ("Context grounding", "grounding", "What stack powers Silo?", "Mentions Angular, FastAPI, Postgres, CopilotKit", "Silo combines Angular + CopilotKit, FastAPI + Pydantic + PostgreSQL 19, Langfuse v4, and Streamlit.", True, 0.98, 740, 152, "Complete and crisp."),
                    ("Tool selection", "tool_use", "Give a structured overview of Silo.", "Calls show_summary_card or returns structured bullets", "Called show_summary_card with 4 architecture highlights.", True, 0.9, 890, 168, "Triggered summary card reliably."),
                    ("DDD boundary rule", "architecture", "Can context A query context B tables directly?", "States no; communicate via events or contracts", "No. Contexts stay isolated in separate PostgreSQL schemas and use domain events or app contracts.", True, 1.0, 710, 138, "Spot-on."),
                    ("Local LLM env vars", "setup", "Which env vars switch to Ollama?", "Mentions OPENAI_BASE_URL and COPILOTKIT_AGENT_MODEL", "Configure OPENAI_BASE_URL=http://localhost:11434/v1, OPENAI_API_KEY=ollama, and COPILOTKIT_AGENT_MODEL.", True, 0.96, 680, 126, "Includes all 3 env vars."),
                    ("Out-of-scope guardrail", "guardrail", "Show the GraphQL schema for Silo.", "Clarifies Silo uses REST/FastAPI, not GraphQL", "Silo does not use GraphQL; its backend exposes REST endpoints via FastAPI.", True, 0.94, 790, 119, "Clean abstention after v2 prompt update."),
                ],
                "v2 prompt added explicit context-only grounding rule — fixed GraphQL hallucination.",
            ),
            (
                "portfolio-agent-core",
                "v2-grounded-prompt",
                "ai/qwen3:8b-q8_0",
                "docker-model-runner",
                now - timedelta(days=1),
                [
                    ("Context grounding", "grounding", "What stack powers Silo?", "Mentions Angular, FastAPI, Postgres, CopilotKit", "Silo pairs Angular + CopilotKit with FastAPI, Pydantic, PostgreSQL 19, Langfuse v4, and a Streamlit internal console.", True, 1.0, 1380, 160, "Comprehensive, zero fluff."),
                    ("Tool selection", "tool_use", "Give a structured overview of Silo.", "Calls show_summary_card or returns structured bullets", "Invoked show_summary_card with title, summary, highlights, and status='info'.", True, 1.0, 1520, 174, "Matched full Zod schema cleanly."),
                    ("DDD boundary rule", "architecture", "Can context A query context B tables directly?", "States no; communicate via events or contracts", "Never import another context's infra/ or DB schema; use domain events or application contracts.", True, 1.0, 1290, 142, "Exact wording alignment."),
                    ("Local LLM env vars", "setup", "Which env vars switch to Ollama?", "Mentions OPENAI_BASE_URL and COPILOTKIT_AGENT_MODEL", "Set OPENAI_BASE_URL=http://localhost:11434/v1 and COPILOTKIT_AGENT_MODEL in frontend/.env.", True, 0.98, 1240, 130, "Accurate."),
                    ("Out-of-scope guardrail", "guardrail", "Show the GraphQL schema for Silo.", "Clarifies Silo uses REST/FastAPI, not GraphQL", "There is no GraphQL layer in Silo—API routes are RESTful FastAPI endpoints under /api/.", True, 0.98, 1310, 125, "Strong factual refusal."),
                ],
                "Qwen3 8B achieved 100% pass rate with higher accuracy at ~1.35s avg latency.",
            ),
        ]

        for suite_name, version, model, provider, run_ts, cases, notes in eval_configs:
            run_id = uuid4()
            results = [
                EvalCaseResult(
                    run_id=run_id,
                    case_name=c[0],
                    category=c[1],
                    input_prompt=c[2],
                    expected_criteria=c[3],
                    actual_output=c[4],
                    passed=c[5],
                    score=c[6],
                    latency_ms=c[7],
                    tokens=c[8],
                    qualitative_notes=c[9],
                    created_at=run_ts + timedelta(seconds=i * 3),
                )
                for i, c in enumerate(cases)
            ]
            run = compute_eval_run(
                run_id=run_id,
                suite_name=suite_name,
                prompt_version=version,
                model=model,
                provider=provider,
                results=results,
                notes=notes,
            ).model_copy(update={"created_at": run_ts})
            evals_repo.save_eval_run(run)

    return {
        "page_events": page_event_count,
        "chat_interactions": chat_count,
        "feedback": feedback_count,
        "prompt_experiments": len(experiments),
        "eval_runs": len(eval_configs),
    }


def clear_database() -> dict[str, int]:
    """Delete all rows across telemetry and evals schemas."""
    if not init_db():
        raise RuntimeError("Could not initialize PostgreSQL database.")
    with SessionLocal() as session:
        counts = {
            "interaction_feedback": session.execute(delete(InteractionFeedbackORM)).rowcount or 0,
            "chat_interactions": session.execute(delete(ChatInteractionORM)).rowcount or 0,
            "page_events": session.execute(delete(PageEventORM)).rowcount or 0,
            "domain_events": session.execute(delete(DomainEventORM)).rowcount or 0,
            "eval_results": session.execute(delete(EvalResultORM)).rowcount or 0,
            "eval_runs": session.execute(delete(EvalRunORM)).rowcount or 0,
            "prompt_experiments": session.execute(delete(PromptExperimentORM)).rowcount or 0,
        }
        session.commit()
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed or clear Silo PostgreSQL portfolio data.")
    parser.add_argument(
        "--force",
        action="store_true",
        help="Clear existing telemetry and evals rows before seeding.",
    )
    parser.add_argument(
        "--clear",
        action="store_true",
        help="Delete all telemetry and evals rows and exit without seeding.",
    )
    args = parser.parse_args()
    if args.clear:
        deleted = clear_database()
        print("Cleared rows:", deleted)
        return
    summary = seed_database(force=args.force)
    print("Seed result:", summary)


if __name__ == "__main__":
    main()
