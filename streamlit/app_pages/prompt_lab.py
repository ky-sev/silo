"""Prompt testing lab — run local LLM prompts, rate outputs, and store in PostgreSQL."""

import streamlit as st

from utils.db import query_df, save_prompt_experiment_row
from utils.llm import (
    infer_provider_name,
    list_available_models,
    run_chat_completion,
)

st.caption(
    "Iterate on Silo's Copilot system prompt against Local Ollama or Docker Model Runner, "
    "capture quantitative latency/tokens alongside qualitative notes, and persist experiments."
)

base_url: str = st.session_state.llm_base_url
api_key: str = st.session_state.llm_api_key
active_model: str = st.session_state.llm_model
provider_name = infer_provider_name(base_url)

# Live model discovery bar
discovered_models, models_err = list_available_models(base_url, api_key)
with st.container(horizontal=True, vertical_alignment="bottom"):
    if discovered_models:
        default_idx = (
            discovered_models.index(active_model)
            if active_model in discovered_models
            else 0
        )
        chosen_model = st.selectbox(
            "Discovered model",
            discovered_models,
            index=default_idx,
            key="prompt_lab_discovered_model",
        )
        st.badge(
            f"{len(discovered_models)} models ready at {provider_name}",
            icon=":material/check_circle:",
            color="green",
        )
    else:
        chosen_model = st.text_input(
            "Model ID (endpoint unreachable for auto-discovery)",
            value=active_model,
            key="prompt_lab_manual_model",
        )
        st.badge(
            f"Endpoint offline ({provider_name})",
            icon=":material/info:",
            color="orange",
        )

if "prompt_lab_last_result" not in st.session_state:
    st.session_state.prompt_lab_last_result = None

DEFAULT_SYSTEM_PROMPT = (
    "You are a helpful, concise assistant for the Silo portfolio application. "
    "Answer strictly from the provided workspace context (Angular + CopilotKit, "
    "FastAPI + Pydantic + PostgreSQL 19, Ollama / Docker Model Runner, Langfuse v4, "
    "Streamlit internal console). If something is not part of Silo, say so clearly."
)

col_input, col_output = st.columns([1, 1], gap="medium")

with col_input.card(
    "Prompt runner",
    icon=":material/science:",
    caption=f"Target: {base_url}",
):
    with st.form("prompt_runner_form"):
        exp_name = st.text_input(
            "Experiment name",
            value="Portfolio context grounding test",
        )
        system_prompt = st.text_area(
            "System prompt",
            value=DEFAULT_SYSTEM_PROMPT,
            height=130,
        )
        user_prompt = st.text_area(
            "User prompt",
            value="Summarize Silo's bounded-context database design in 3 short bullet points.",
            height=110,
        )
        temperature = st.slider(
            "Temperature",
            min_value=0.0,
            max_value=1.5,
            value=0.2,
            step=0.1,
        )
        run_clicked = st.form_submit_button(
            "Run prompt",
            type="primary",
            icon=":material/play_arrow:",
            width="stretch",
        )

    if run_clicked:
        with st.spinner(f"Calling {chosen_model} at {base_url}..."):
            result = run_chat_completion(
                base_url=base_url,
                api_key=api_key,
                model=chosen_model,
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                temperature=temperature,
            )
        st.session_state.prompt_lab_last_result = {
            "name": exp_name,
            "system_prompt": system_prompt,
            "user_prompt": user_prompt,
            "temperature": temperature,
            "provider": provider_name,
            "result": result,
        }

with col_output.card(
    "Latest output & qualitative rating",
    icon=":material/auto_awesome:",
    caption="Rate the output and persist it to evals.prompt_experiments",
):
    last = st.session_state.prompt_lab_last_result
    if last is None:
        st.info(
            "Submit a prompt on the left to test your local LLM and capture latency, "
            "token usage, and qualitative notes.",
            icon=":material/info:",
        )
    else:
        res = last["result"]
        if not res.ok:
            st.error(
                f"LLM call failed after {res.latency_ms} ms:\n\n`{res.error}`\n\n"
                "Verify Ollama (`ollama serve`) or Docker Model Runner (`:12434`) is running.",
                title="Model request failed",
                icon=":material/error:",
            )
        else:
            with st.container(horizontal=True):
                st.metric("Latency", f"{res.latency_ms} ms", border=True)
                st.metric("Prompt tokens", f"{res.prompt_tokens}", border=True)
                st.metric("Completion tokens", f"{res.completion_tokens}", border=True)

            with st.container(border=True):
                st.markdown(res.content or "_(empty response)_")

            with st.form("save_prompt_experiment_form"):
                stars = st.feedback("stars", key="prompt_lab_stars")
                tags = st.pills(
                    "Qualitative tags",
                    ["accurate", "concise", "grounded_in_context", "guardrail_pass", "verbose", "hallucination"],
                    selection_mode="multi",
                )
                notes = st.text_area(
                    "Qualitative notes",
                    placeholder="What stood out about phrasing, accuracy, or speed?",
                )
                save_clicked = st.form_submit_button(
                    "Save experiment to PostgreSQL",
                    type="primary",
                    icon=":material/save:",
                    width="stretch",
                )
                if save_clicked:
                    rating_val = (int(stars) + 1) if stars is not None else None
                    ok, msg = save_prompt_experiment_row(
                        name=last["name"],
                        system_prompt=last["system_prompt"],
                        user_prompt=last["user_prompt"],
                        model=res.model,
                        provider=last["provider"],
                        temperature=float(last["temperature"]),
                        response_text=res.content,
                        latency_ms=res.latency_ms,
                        prompt_tokens=res.prompt_tokens,
                        completion_tokens=res.completion_tokens,
                        total_tokens=res.total_tokens,
                        rating=rating_val,
                        notes=notes.strip() or None,
                        tags=list(tags or []),
                    )
                    if ok:
                        st.success("Experiment saved to `evals.prompt_experiments`.", icon=":material/check_circle:")
                    else:
                        st.error(f"Could not save experiment: `{msg}`", title="Save failed")

# Historical prompt experiments from PostgreSQL
with st.card(
    "Saved prompt experiments",
    icon=":material/table_rows:",
    caption="History persisted in evals.prompt_experiments",
):
    history_df, hist_err = query_df(
        """
        SELECT
            created_at,
            name,
            model,
            provider,
            temperature,
            latency_ms,
            total_tokens,
            rating,
            tags,
            user_prompt,
            response_text,
            notes
        FROM evals.prompt_experiments
        ORDER BY created_at DESC
        LIMIT 100
        """,
        ttl="20s",
    )
    if hist_err:
        st.error(f"Could not load experiments: `{hist_err}`", title="Database error")
    elif history_df.empty:
        st.caption("No saved prompt experiments yet.")
    else:
        history_df["tags"] = history_df["tags"].apply(
            lambda x: x if isinstance(x, list) else []
        )
        st.dataframe(
            history_df,
            hide_index=True,
            column_config={
                "created_at": st.column_config.DatetimeColumn("Saved", format="MMM DD, HH:mm"),
                "name": st.column_config.TextColumn("Experiment"),
                "model": st.column_config.TextColumn("Model"),
                "provider": st.column_config.TextColumn("Provider"),
                "temperature": st.column_config.NumberColumn("Temp", format="%.1f"),
                "latency_ms": st.column_config.NumberColumn("Latency", format="%d ms"),
                "total_tokens": st.column_config.NumberColumn("Tokens", format="%d"),
                "rating": st.column_config.ProgressColumn("Rating", min_value=0, max_value=5, format="%d/5"),
                "tags": st.column_config.MultiselectColumn("Tags", color="auto"),
                "user_prompt": st.column_config.TextColumn("Prompt", width="medium"),
                "response_text": st.column_config.TextColumn("Output", width="large"),
                "notes": st.column_config.TextColumn("Notes", width="medium"),
            },
            alt="Saved prompt testing experiments with latency, token usage, ratings, and qualitative notes",
        )
