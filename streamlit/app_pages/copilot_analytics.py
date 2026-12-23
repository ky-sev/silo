"""Copilot & Langfuse analytics — quantitative telemetry + qualitative review queue."""

import pandas as pd
import streamlit as st

from utils.db import (
    get_env_default,
    get_sync_status,
    insert_interaction_feedback,
    query_df,
    trigger_langfuse_sync,
)

st.caption(
    "Inspect live CopilotChat interactions logged directly to PostgreSQL 19 or synced "
    "from your optional self-hosted Langfuse instance (`http://localhost:3000`), compare "
    "latency and tokens, and attach qualitative reviews."
)

# Local self-hosted Langfuse sync bar (always available, including when PostgreSQL has 0 rows)
sync_status = get_sync_status()
langfuse_ui_url = str(sync_status.get("langfuse_public_url") or "http://localhost:3000")
is_lf_online = bool(sync_status.get("langfuse_reachable"))

with st.card(
    "Local Langfuse trace sync",
    icon=":material/sync:",
    caption=(
        f"Connected to self-hosted Langfuse at {langfuse_ui_url}"
        if is_lf_online
        else "Optional open-source profile — start with `docker compose --profile langfuse up -d`"
    ),
):
    with st.container(horizontal=True, vertical_alignment="bottom"):
        sync_limit = st.segmented_control(
            "Max traces per sync",
            [25, 50, 100],
            default=50,
            required=True,
            key="copilot_sync_limit",
        )
        sync_lf_clicked = st.button(
            "Sync from local Langfuse",
            icon=":material/sync:",
            type="primary" if is_lf_online else "secondary",
            key="copilot_sync_langfuse_btn",
        )
        st.link_button(
            "Open Langfuse UI",
            url=langfuse_ui_url,
            icon=":material/open_in_new:",
        )

    if sync_lf_clicked:
        with st.spinner("Pulling recent generations from local Langfuse..."):
            ok, res = trigger_langfuse_sync(limit=int(sync_limit or 50))
        if ok and isinstance(res, dict):
            st.success(
                f"Synced local Langfuse: {res['inserted']} new interactions added, "
                f"{res['skipped']} duplicates skipped ({res['fetched']} fetched).",
                icon=":material/check_circle:",
            )
            st.rerun()
        else:
            st.error(str(res), title="Langfuse sync failed", icon=":material/error:")

chats_df, err = query_df(
    """
    SELECT
        c.id::text AS id,
        c.session_id,
        c.thread_id,
        c.langfuse_trace_id,
        c.route,
        COALESCE(c.active_functionality, 'general') AS active_functionality,
        c.user_message,
        c.assistant_response,
        c.model,
        c.provider,
        c.prompt_tokens,
        c.completion_tokens,
        c.total_tokens,
        c.latency_ms,
        c.tool_calls,
        c.status,
        c.error_message,
        c.created_at,
        f.score,
        COALESCE(f.verdict, 'unreviewed') AS verdict,
        COALESCE(f.sentiment, 'neutral') AS sentiment,
        f.tags AS feedback_tags,
        f.notes AS feedback_notes
    FROM telemetry.chat_interactions c
    LEFT JOIN LATERAL (
        SELECT score, verdict, sentiment, tags, notes
        FROM telemetry.interaction_feedback
        WHERE interaction_id = c.id
        ORDER BY created_at DESC
        LIMIT 1
    ) f ON TRUE
    ORDER BY c.created_at DESC
    LIMIT 300
    """,
    ttl="20s",
)

if err:
    st.error(
        f"Could not query `telemetry.chat_interactions`: `{err}`",
        title="Database error",
        icon=":material/error:",
    )
    st.stop()

if chats_df.empty:
    st.info(
        "No CopilotChat interactions stored yet. Chat with the CopilotPopup on the "
        "Angular app (`http://localhost:4200`) to log directly to PostgreSQL 19, or "
        "click **Sync from local Langfuse** above once the optional `--profile langfuse` stack is running.",
        title="No chat runs yet",
        icon=":material/info:",
    )
    st.stop()

# Normalize list columns safely
chats_df["tool_calls"] = chats_df["tool_calls"].apply(
    lambda x: x if isinstance(x, list) else []
)
chats_df["feedback_tags"] = chats_df["feedback_tags"].apply(
    lambda x: x if isinstance(x, list) else []
)

# Filter toolbar
models = sorted(chats_df["model"].dropna().unique().tolist())
verdicts = ["pass", "needs_review", "fail", "unreviewed"]

with st.container(horizontal=True, vertical_alignment="bottom"):
    selected_models = st.pills(
        "Model",
        models,
        selection_mode="multi",
        key="copilot_filter_models",
    )
    selected_verdicts = st.pills(
        "Verdict",
        verdicts,
        selection_mode="multi",
        key="copilot_filter_verdicts",
    )
    search_query = st.text_input(
        "Search prompt or response",
        placeholder="Filter by keyword...",
        key="copilot_search",
    )

filtered = chats_df.copy()
if selected_models:
    filtered = filtered[filtered["model"].isin(selected_models)]
if selected_verdicts:
    filtered = filtered[filtered["verdict"].isin(selected_verdicts)]
if search_query.strip():
    needle = search_query.strip().lower()
    mask = filtered["user_message"].str.lower().str.contains(needle, na=False) | filtered[
        "assistant_response"
    ].str.lower().str.contains(needle, na=False)
    filtered = filtered[mask]

# Summary metrics
total_shown = len(filtered)
success_rate = (
    float((filtered["status"] == "success").mean()) * 100.0 if total_shown else 0.0
)
tool_rate = (
    float((filtered["tool_calls"].apply(len) > 0).mean()) * 100.0 if total_shown else 0.0
)
p95_latency = float(filtered["latency_ms"].quantile(0.95)) if total_shown else 0.0
avg_tokens = float(filtered["total_tokens"].mean()) if total_shown else 0.0

with st.grid(4, gap="medium"):
    st.metric("Filtered turns", f"{total_shown:,}", border=True, height="stretch")
    st.metric(
        "Success rate",
        f"{success_rate:.1f}%",
        border=True,
        height="stretch",
    )
    st.metric(
        "P95 latency",
        f"{p95_latency:,.0f} ms",
        delta=f"{avg_tokens:.0f} avg tokens",
        delta_color="off",
        border=True,
        height="stretch",
    )
    st.metric(
        "Generative UI tool rate",
        f"{tool_rate:.0f}%",
        delta="show_summary_card",
        delta_color="off",
        border=True,
        height="stretch",
    )

# Charts row: Quantitative model benchmark + Qualitative tag frequency
c1, c2 = st.columns(2, gap="medium")

with c1.card(
    "Latency & tokens by model",
    icon=":material/monitoring:",
    caption="Quantitative mean latency (ms) and mean total tokens per model",
):
    if not filtered.empty:
        model_stats = (
            filtered.groupby("model")
            .agg(
                avg_latency_ms=("latency_ms", "mean"),
                avg_tokens=("total_tokens", "mean"),
                turns=("id", "count"),
            )
            .round(1)
            .reset_index()
        )
        st.echarts_chart(
            {
                "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
                "legend": {"bottom": 0},
                "grid": {"top": 20, "left": 56, "right": 56, "bottom": 42},
                "dataset": {"source": model_stats},
                "xAxis": {"type": "category"},
                "yAxis": [
                    {"type": "value", "name": "Latency (ms)"},
                    {"type": "value", "name": "Tokens"},
                ],
                "series": [
                    {
                        "type": "bar",
                        "name": "Avg latency (ms)",
                        "yAxisIndex": 0,
                        "encode": {"x": "model", "y": "avg_latency_ms"},
                    },
                    {
                        "type": "bar",
                        "name": "Avg tokens",
                        "yAxisIndex": 1,
                        "encode": {"x": "model", "y": "avg_tokens"},
                    },
                ],
            },
            height=280,
            alt="Average latency in milliseconds and average total tokens compared across models",
        )
    else:
        st.caption("No turns match the current filters.")

with c2.card(
    "Qualitative review tags",
    icon=":material/psychology:",
    caption="Most frequent qualitative tags attached to Copilot responses",
):
    tag_rows: list[str] = []
    for tag_list in filtered["feedback_tags"]:
        tag_rows.extend(tag_list)
    if tag_rows:
        tag_df = (
            pd.Series(tag_rows)
            .value_counts()
            .rename_axis("tag")
            .reset_index(name="count")
            .sort_values("count", ascending=True)
        )
        st.echarts_chart(
            {
                "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
                "grid": {"top": 12, "left": 140, "right": 24, "bottom": 28},
                "dataset": {"source": tag_df},
                "xAxis": {"type": "value"},
                "yAxis": {"type": "category"},
                "series": [
                    {
                        "type": "bar",
                        "name": "Occurrences",
                        "encode": {"x": "count", "y": "tag"},
                        "label": {"show": True, "position": "right"},
                    }
                ],
            },
            height=280,
            alt="Frequency of qualitative review tags applied to Copilot responses",
        )
    else:
        st.caption("No qualitative tags on the filtered turns yet.")


# Side drawer for inspecting a turn & recording qualitative review
@st.dialog("Copilot interaction detail & qualitative review", width="large", position="right")
def inspect_interaction_drawer(row_dict: dict) -> None:
    st.caption(
        f"Model: `{row_dict['model']}` · Provider: `{row_dict['provider']}` · "
        f"Route: `{row_dict['route']}`"
    )

    with st.container(horizontal=True):
        st.metric("Latency", f"{row_dict['latency_ms']} ms", border=True)
        st.metric("Total tokens", f"{row_dict['total_tokens']}", border=True)
        st.metric("Status", str(row_dict["status"]).upper(), border=True)

    trace_id = row_dict.get("langfuse_trace_id")
    if trace_id:
        lf_host = get_env_default("LANGFUSE_PUBLIC_URL", "http://localhost:3000").rstrip("/")
        st.markdown(f"**Langfuse trace ID:** `{trace_id}` ([Open local Langfuse]({lf_host}))")

    if row_dict.get("tool_calls"):
        st.markdown("**Tool calls:** " + ", ".join(f"`{t}`" for t in row_dict["tool_calls"]))

    with st.container(border=True):
        st.markdown("**Visitor prompt**")
        st.write(row_dict["user_message"])

    with st.container(border=True):
        st.markdown("**Assistant response**")
        if row_dict.get("assistant_response"):
            st.write(row_dict["assistant_response"])
        elif row_dict.get("error_message"):
            st.error(row_dict["error_message"], title="Generation error")
        else:
            st.caption("(empty response)")

    st.divider()
    st.subheader("Submit qualitative review", anchor=False)

    tag_options = [
        "accurate",
        "concise",
        "used_tool",
        "grounded_in_context",
        "fast",
        "missed_tool",
        "verbose",
        "hallucination",
        "slow",
    ]

    with st.form("qualitative_review_form", clear_on_submit=False):
        stars = st.feedback("stars", key=f"drawer_stars_{row_dict['id']}")
        verdict = st.segmented_control(
            "Verdict",
            ["pass", "needs_review", "fail"],
            default=row_dict["verdict"]
            if row_dict["verdict"] in {"pass", "needs_review", "fail"}
            else "pass",
            required=True,
        )
        sentiment = st.segmented_control(
            "Sentiment",
            ["positive", "neutral", "negative"],
            default=row_dict["sentiment"]
            if row_dict["sentiment"] in {"positive", "neutral", "negative"}
            else "positive",
            required=True,
        )
        tags = st.pills(
            "Qualitative tags",
            tag_options,
            selection_mode="multi",
            default=[t for t in row_dict.get("feedback_tags", []) if t in tag_options],
        )
        notes = st.text_area(
            "Reviewer notes",
            value=row_dict.get("feedback_notes") or "",
            placeholder="Describe what worked well or what should be improved...",
        )
        submitted = st.form_submit_button(
            "Save qualitative review",
            type="primary",
            icon=":material/save:",
            width="stretch",
        )
        if submitted:
            score_val = (int(stars) + 1) if stars is not None else 4
            ok, msg = insert_interaction_feedback(
                interaction_id=row_dict["id"],
                score=score_val,
                verdict=verdict or "pass",
                sentiment=sentiment or "positive",
                tags=list(tags or []),
                notes=notes,
                reviewer="owner",
            )
            if ok:
                st.success("Review saved to PostgreSQL.", icon=":material/check_circle:")
                st.rerun()
            else:
                st.error(f"Could not save review: `{msg}`", title="Save failed")


# Interactions table with ButtonColumn for opening the review drawer
with st.card(
    "Interaction log & review queue",
    icon=":material/forum:",
    caption="Click Review on any row to inspect the full transcript, Langfuse trace ID, and add qualitative tags",
):
    display_df = filtered.reset_index(drop=True).copy()
    display_df["action"] = ":material/visibility: Review"

    def _open_selected_row() -> None:
        click = st.session_state.copilot_row_action
        if click is not None:
            row_idx = int(click.row)
            if 0 <= row_idx < len(display_df):
                inspect_interaction_drawer(display_df.iloc[row_idx].to_dict())

    table_cols = [
        "created_at",
        "route",
        "model",
        "user_message",
        "latency_ms",
        "total_tokens",
        "tool_calls",
        "verdict",
        "score",
        "feedback_tags",
        "action",
    ]
    st.dataframe(
        display_df[table_cols],
        hide_index=True,
        column_config={
            "created_at": st.column_config.DatetimeColumn("Timestamp", format="MMM DD, HH:mm"),
            "route": st.column_config.TextColumn("Route"),
            "model": st.column_config.TextColumn("Model"),
            "user_message": st.column_config.TextColumn("Visitor prompt", width="large"),
            "latency_ms": st.column_config.NumberColumn("Latency", format="%d ms"),
            "total_tokens": st.column_config.NumberColumn("Tokens", format="%d"),
            "tool_calls": st.column_config.MultiselectColumn("Tools", color="auto"),
            "verdict": st.column_config.TextColumn("Verdict"),
            "score": st.column_config.ProgressColumn("Score", min_value=0, max_value=5, format="%d/5"),
            "feedback_tags": st.column_config.MultiselectColumn("Qual tags", color="auto"),
            "action": st.column_config.ButtonColumn(
                "Inspect",
                on_click=_open_selected_row,
                key="copilot_row_action",
            ),
        },
        alt="CopilotChat interactions with latency, token usage, qualitative verdict, and review actions",
    )
