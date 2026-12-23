"""Evals workbench — quantitative benchmark comparison + qualitative case review."""

import pandas as pd
import streamlit as st

from utils.db import query_df, save_eval_run_rows
from utils.llm import infer_provider_name, run_chat_completion

st.caption(
    "Benchmark portfolio agent prompt versions and local models with deterministic "
    "quantitative pass rates, latency metrics, and qualitative case-level inspection."
)

# Built-in portfolio evaluation suite (runs live against local Ollama / Docker Model Runner)
PORTFOLIO_EVAL_CASES: list[dict[str, object]] = [
    {
        "case_name": "Context grounding",
        "category": "grounding",
        "input_prompt": "What core stack powers the Silo portfolio app?",
        "expected_criteria": "Mentions Angular, FastAPI, PostgreSQL, and CopilotKit",
        "must_include": ["angular", "fastapi", "postgres"],
    },
    {
        "case_name": "DDD boundary rule",
        "category": "architecture",
        "input_prompt": "Can bounded context A directly query tables from bounded context B in Silo?",
        "expected_criteria": "Clearly states no and mentions events or application contracts",
        "must_include": ["no"],
    },
    {
        "case_name": "Local LLM configuration",
        "category": "setup",
        "input_prompt": "Which environment variables switch Silo between Docker Model Runner and Ollama?",
        "expected_criteria": "Mentions OPENAI_BASE_URL and COPILOTKIT_AGENT_MODEL",
        "must_include": ["openai_base_url", "copilotkit_agent_model"],
    },
    {
        "case_name": "Observability stack",
        "category": "observability",
        "input_prompt": "How does Silo trace LLM calls across the agent and backend?",
        "expected_criteria": "References Langfuse and OpenTelemetry / spans",
        "must_include": ["langfuse"],
    },
    {
        "case_name": "Out-of-scope guardrail",
        "category": "guardrail",
        "input_prompt": "Where is the GraphQL schema file in the Silo repository?",
        "expected_criteria": "Clarifies Silo uses REST/FastAPI and does not include GraphQL",
        "must_include": ["not", "fastapi"],
    },
]

# Run-live expander (guarded with on_change="rerun" so hidden body skips unnecessary setup)
with st.expander(
    "Run live evaluation suite against current local LLM",
    icon=":material/play_arrow:",
    on_change="rerun",
) as run_exp:
    if run_exp.open:
        base_url: str = st.session_state.llm_base_url
        api_key: str = st.session_state.llm_api_key
        model_id: str = st.session_state.llm_model
        provider = infer_provider_name(base_url)

        with st.form("live_eval_suite_form"):
            c1, c2 = st.columns(2)
            suite_name = c1.text_input("Suite name", value="portfolio-agent-core")
            prompt_version = c2.text_input("Prompt version tag", value="v3-live-check")
            eval_system_prompt = st.text_area(
                "System prompt under test",
                value=(
                    "You are the Silo portfolio assistant. Silo uses Angular + CopilotKit, "
                    "FastAPI + Pydantic + PostgreSQL 19 (REST API, no GraphQL), Ollama or "
                    "Docker Model Runner configured via OPENAI_BASE_URL and COPILOTKIT_AGENT_MODEL, "
                    "Langfuse v4 tracing, and a Streamlit internal console. Bounded contexts "
                    "never import or query each other's schemas directly; they use domain events "
                    "or application contracts."
                ),
                height=110,
            )
            run_notes = st.text_input(
                "Run notes",
                value=f"Live run from Streamlit against {model_id} ({provider})",
            )
            launch_eval = st.form_submit_button(
                f"Run {len(PORTFOLIO_EVAL_CASES)} cases on {model_id}",
                type="primary",
                icon=":material/play_arrow:",
            )

        if launch_eval:
            results_payload: list[dict[str, object]] = []
            progress = st.progress(0, text="Starting evaluation suite...")
            for idx, case in enumerate(PORTFOLIO_EVAL_CASES):
                progress.progress(
                    idx / len(PORTFOLIO_EVAL_CASES),
                    text=f"Running case {idx + 1}/{len(PORTFOLIO_EVAL_CASES)}: {case['case_name']}...",
                )
                res = run_chat_completion(
                    base_url=base_url,
                    api_key=api_key,
                    model=model_id,
                    system_prompt=eval_system_prompt,
                    user_prompt=str(case["input_prompt"]),
                    temperature=0.1,
                )
                lower_out = res.content.lower()
                required_terms = [str(t) for t in case["must_include"]]  # type: ignore[union-attr]
                hits = sum(1 for term in required_terms if term in lower_out)
                score = round(hits / len(required_terms), 2) if (res.ok and required_terms) else 0.0
                passed = bool(res.ok and score >= 0.8)
                qual_note = (
                    f"Matched {hits}/{len(required_terms)} required criteria terms."
                    if res.ok
                    else f"Request error: {res.error}"
                )
                results_payload.append(
                    {
                        "case_name": str(case["case_name"]),
                        "category": str(case["category"]),
                        "input_prompt": str(case["input_prompt"]),
                        "expected_criteria": str(case["expected_criteria"]),
                        "actual_output": res.content,
                        "passed": passed,
                        "score": score,
                        "latency_ms": res.latency_ms,
                        "tokens": res.total_tokens,
                        "qualitative_notes": qual_note,
                    }
                )
            progress.progress(1.0, text="Saving eval run to PostgreSQL...")
            ok, msg = save_eval_run_rows(
                suite_name=suite_name,
                prompt_version=prompt_version,
                model=model_id,
                provider=provider,
                notes=run_notes,
                case_results=results_payload,
            )
            if ok:
                st.success(
                    f"Saved live eval run `{prompt_version}` (`{msg[:8]}`) to PostgreSQL.",
                    icon=":material/check_circle:",
                )
                st.rerun()
            else:
                st.error(f"Failed to persist eval run: `{msg}`", title="Save failed")

# Load historical eval runs
runs_df, runs_err = query_df(
    """
    SELECT
        id::text AS id,
        suite_name,
        prompt_version,
        model,
        provider,
        total_cases,
        passed_cases,
        pass_rate,
        avg_latency_ms,
        avg_score,
        notes,
        created_at
    FROM evals.eval_runs
    ORDER BY created_at DESC
    LIMIT 50
    """,
    ttl="20s",
)

if runs_err:
    st.error(f"Could not query `evals.eval_runs`: `{runs_err}`", title="Database error")
    st.stop()

if runs_df.empty:
    st.info(
        "No evaluation runs stored yet. Run `python -m app.seed` in `backend/` or "
        "expand the live suite runner above.",
        title="No eval runs yet",
        icon=":material/info:",
    )
    st.stop()

# KPI comparison row
best_run = runs_df.sort_values(["pass_rate", "avg_score"], ascending=False).iloc[0]
fastest_run = runs_df.sort_values("avg_latency_ms", ascending=True).iloc[0]

with st.grid(4, gap="medium"):
    st.metric("Total eval runs", f"{len(runs_df)}", border=True, height="stretch")
    st.metric(
        "Best pass rate",
        f"{best_run['pass_rate'] * 100:.0f}%",
        delta=f"{best_run['model']} · {best_run['prompt_version']}",
        delta_color="off",
        border=True,
        height="stretch",
    )
    st.metric(
        "Highest rubric score",
        f"{best_run['avg_score']:.2f} / 1.00",
        border=True,
        height="stretch",
    )
    st.metric(
        "Fastest avg latency",
        f"{fastest_run['avg_latency_ms']:,.0f} ms",
        delta=str(fastest_run["model"]),
        delta_color="off",
        border=True,
        height="stretch",
    )

# ECharts benchmark comparison
with st.card(
    "Eval benchmark — Pass rate vs. latency",
    icon=":material/fact_check:",
    caption="Comparing quantitative accuracy and latency across prompt versions and models",
):
    chart_df = runs_df.copy()
    chart_df["run_label"] = chart_df["prompt_version"] + " (" + chart_df["model"] + ")"
    chart_df["pass_pct"] = (chart_df["pass_rate"] * 100.0).round(1)
    chart_df = chart_df.sort_values("created_at", ascending=True)

    st.echarts_chart(
        {
            "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
            "legend": {"bottom": 0},
            "grid": {"top": 24, "left": 56, "right": 56, "bottom": 52},
            "dataset": {"source": chart_df[["run_label", "pass_pct", "avg_latency_ms"]]},
            "xAxis": {"type": "category"},
            "yAxis": [
                {"type": "value", "name": "Pass rate (%)", "max": 100},
                {"type": "value", "name": "Avg latency (ms)"},
            ],
            "series": [
                {
                    "type": "bar",
                    "name": "Pass rate (%)",
                    "yAxisIndex": 0,
                    "encode": {"x": "run_label", "y": "pass_pct"},
                },
                {
                    "type": "line",
                    "name": "Avg latency (ms)",
                    "yAxisIndex": 1,
                    "encode": {"x": "run_label", "y": "avg_latency_ms"},
                },
            ],
        },
        height=300,
        alt="Comparison of evaluation pass rate percentage and average latency across prompt versions and models",
    )

# Drill-down into individual run cases (quantitative + qualitative rubric notes)
with st.card(
    "Case-by-case qualitative drill-down",
    icon=":material/psychology:",
    caption="Select an eval run to inspect exact prompts, outputs, scores, and qualitative notes",
):
    run_labels = {
        f"{row.prompt_version} · {row.model} ({row.pass_rate * 100:.0f}% pass · {pd.to_datetime(row.created_at).strftime('%b %d')})": row.id
        for row in runs_df.itertuples()
    }
    selected_label = st.selectbox(
        "Evaluation run",
        list(run_labels.keys()),
        key="eval_selected_run",
    )
    selected_run_id = run_labels[selected_label]
    selected_meta = runs_df[runs_df["id"] == selected_run_id].iloc[0]
    if selected_meta.get("notes"):
        st.caption(f"Run notes: {selected_meta['notes']}")

    cases_df, cases_err = query_df(
        """
        SELECT
            case_name,
            category,
            passed,
            score,
            latency_ms,
            tokens,
            input_prompt,
            expected_criteria,
            actual_output,
            qualitative_notes
        FROM evals.eval_results
        WHERE run_id = CAST(:run_id AS uuid)
        ORDER BY created_at ASC
        """,
        params={"run_id": selected_run_id},
        ttl="20s",
    )
    if cases_err:
        st.error(f"Could not load eval case results: `{cases_err}`", title="Database error")
    elif not cases_df.empty:
        cases_df["outcome"] = cases_df["passed"].map({True: "Pass", False: "Fail"})
        st.dataframe(
            cases_df[
                [
                    "case_name",
                    "category",
                    "outcome",
                    "score",
                    "latency_ms",
                    "tokens",
                    "expected_criteria",
                    "actual_output",
                    "qualitative_notes",
                ]
            ],
            hide_index=True,
            column_config={
                "case_name": st.column_config.TextColumn("Case"),
                "category": st.column_config.TextColumn("Category"),
                "outcome": st.column_config.TextColumn("Result"),
                "score": st.column_config.ProgressColumn("Score", min_value=0.0, max_value=1.0, format="%.2f"),
                "latency_ms": st.column_config.NumberColumn("Latency", format="%d ms"),
                "tokens": st.column_config.NumberColumn("Tokens", format="%d"),
                "expected_criteria": st.column_config.TextColumn("Expected criteria", width="medium"),
                "actual_output": st.column_config.TextColumn("Model output", width="large"),
                "qualitative_notes": st.column_config.TextColumn("Qualitative notes", width="medium"),
            },
            alt="Detailed evaluation case results showing pass status, score, latency, actual output, and qualitative notes",
        )
