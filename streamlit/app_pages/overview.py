"""Portfolio overview — quantitative engagement & qualitative AI quality summary."""

import pandas as pd
import streamlit as st

from utils.db import query_df

st.caption(
    "Unified view of Silo portfolio site engagement (quantitative) and CopilotChat "
    "response quality (qualitative) backed by PostgreSQL."
)

# Global date-range toolbar bound to URL query params
with st.container(horizontal=True, vertical_alignment="center"):
    days_label = st.segmented_control(
        "Time window",
        ["7 days", "14 days", "All time"],
        default="14 days",
        required=True,
        key="overview_window",
        bind="query-params",
        label_visibility="collapsed",
    )

days_map = {"7 days": 7, "14 days": 14, "All time": 3650}
window_days = days_map[days_label or "14 days"]

page_events_df, pe_err = query_df(
    """
    SELECT
        id::text AS id,
        session_id,
        visitor_id,
        event_type,
        route,
        element_id,
        element_label,
        category,
        referrer,
        duration_ms,
        created_at
    FROM telemetry.page_events
    WHERE created_at >= NOW() - (:days * INTERVAL '1 day')
    ORDER BY created_at DESC
    """,
    params={"days": window_days},
    ttl="30s",
)

chats_df, ch_err = query_df(
    """
    SELECT
        c.id::text AS id,
        c.route,
        c.active_functionality,
        c.model,
        c.provider,
        c.total_tokens,
        c.latency_ms,
        c.tool_calls,
        c.status,
        c.created_at,
        f.score,
        f.verdict,
        f.sentiment,
        f.tags
    FROM telemetry.chat_interactions c
    LEFT JOIN LATERAL (
        SELECT score, verdict, sentiment, tags
        FROM telemetry.interaction_feedback
        WHERE interaction_id = c.id
        ORDER BY created_at DESC
        LIMIT 1
    ) f ON TRUE
    WHERE c.created_at >= NOW() - (:days * INTERVAL '1 day')
    ORDER BY c.created_at DESC
    """,
    params={"days": window_days},
    ttl="30s",
)

evals_df, ev_err = query_df(
    """
    SELECT
        suite_name,
        prompt_version,
        model,
        pass_rate,
        avg_latency_ms,
        avg_score,
        created_at
    FROM evals.eval_runs
    ORDER BY created_at DESC
    LIMIT 20
    """,
    ttl="30s",
)

if pe_err or ch_err or ev_err:
    err_text = pe_err or ch_err or ev_err
    st.error(
        f"Unable to query PostgreSQL telemetry schemas. Make sure Postgres is running "
        f"and seeded (`cd backend && python -m app.seed`).\n\nDetails: `{err_text}`",
        title="Database connection unavailable",
        icon=":material/error:",
    )
    st.stop()

if page_events_df.empty and chats_df.empty:
    st.info(
        "PostgreSQL is clean and ready for live local data. Browse the Angular portfolio app "
        "(`http://localhost:4200`), chat with the Copilot assistant, or start the optional "
        "self-hosted Langfuse profile (`docker compose --profile langfuse up -d`) and sync traces.",
        title="Waiting for live portfolio data",
        icon=":material/info:",
    )
    st.stop()

# Compute quantitative & qualitative KPIs
total_events = len(page_events_df)
unique_visitors = int(page_events_df["visitor_id"].nunique()) if not page_events_df.empty else 0
copilot_opens = (
    int((page_events_df["event_type"] == "copilot_open").sum())
    if not page_events_df.empty
    else 0
)
total_chats = len(chats_df)
avg_latency = float(chats_df["latency_ms"].mean()) if not chats_df.empty else 0.0
reviewed = chats_df.dropna(subset=["score"]) if not chats_df.empty else pd.DataFrame()
avg_rating = float(reviewed["score"].mean()) if not reviewed.empty else 0.0
pass_rate_qual = (
    float((reviewed["verdict"] == "pass").mean()) * 100.0 if not reviewed.empty else 0.0
)
latest_eval_pass = (
    float(evals_df.iloc[0]["pass_rate"]) * 100.0 if not evals_df.empty else 0.0
)

# Daily sparklines
daily_events_spark: list[int] = []
if not page_events_df.empty:
    pe_dates = pd.to_datetime(page_events_df["created_at"]).dt.floor("D")
    daily_events_spark = [int(v) for v in pe_dates.value_counts().sort_index().tolist()]

daily_chats_spark: list[int] = []
if not chats_df.empty:
    ch_dates = pd.to_datetime(chats_df["created_at"]).dt.floor("D")
    daily_chats_spark = [int(v) for v in ch_dates.value_counts().sort_index().tolist()]

# KPI Grid
with st.grid(4, gap="medium"):
    st.metric(
        "Site interactions",
        f"{total_events:,}",
        delta=f"{unique_visitors} unique visitors",
        delta_color="off",
        chart_data=daily_events_spark or None,
        chart_type="area",
        border=True,
        height="stretch",
        help="Total page views, functionality clicks, CTAs, and Copilot launcher opens.",
    )
    st.metric(
        "Copilot chat turns",
        f"{total_chats:,}",
        delta=f"{copilot_opens} popup opens",
        delta_color="off",
        chart_data=daily_chats_spark or None,
        chart_type="bar",
        border=True,
        height="stretch",
        help="Total LLM agent turns recorded from CopilotKit + LangGraph.",
    )
    st.metric(
        "Avg response latency",
        f"{avg_latency:,.0f} ms",
        delta="Local inference",
        delta_color="off",
        border=True,
        height="stretch",
        help="Mean end-to-end latency across Ollama and Docker Model Runner.",
    )
    st.metric(
        "Qualitative pass rate",
        f"{pass_rate_qual:.0f}%",
        delta=f"{avg_rating:.1f} / 5 avg score · Eval {latest_eval_pass:.0f}%",
        delta_color="off",
        border=True,
        height="stretch",
        help="Share of reviewed Copilot answers marked Pass, paired with mean 1–5 score.",
    )

# Row 2: Daily Activity Trend + Functionality Engagement
col_left, col_right = st.columns([3, 2], gap="medium")

with col_left.card(
    "Daily portfolio activity",
    icon=":material/monitoring:",
    caption="Quantitative page interactions vs. Copilot chat turns by day",
):
    pe_daily = (
        pd.DataFrame(
            {"day": pd.to_datetime(page_events_df["created_at"]).dt.strftime("%Y-%m-%d")}
        )
        .value_counts("day")
        .rename("Page events")
        if not page_events_df.empty
        else pd.Series(dtype="int64", name="Page events")
    )
    ch_daily = (
        pd.DataFrame(
            {"day": pd.to_datetime(chats_df["created_at"]).dt.strftime("%Y-%m-%d")}
        )
        .value_counts("day")
        .rename("Copilot turns")
        if not chats_df.empty
        else pd.Series(dtype="int64", name="Copilot turns")
    )
    trend_df = (
        pd.concat([pe_daily, ch_daily], axis=1)
        .fillna(0)
        .astype(int)
        .sort_index()
        .reset_index()
        .rename(columns={"index": "day"})
    )
    if not trend_df.empty:
        st.echarts_chart(
            {
                "tooltip": {"trigger": "axis"},
                "legend": {"bottom": 0},
                "grid": {"top": 24, "left": 44, "right": 20, "bottom": 42},
                "dataset": {"source": trend_df},
                "xAxis": {"type": "category"},
                "yAxis": {"type": "value"},
                "series": [
                    {
                        "type": "bar",
                        "name": "Page events",
                        "encode": {"x": "day", "y": "Page events"},
                    },
                    {
                        "type": "line",
                        "name": "Copilot turns",
                        "smooth": True,
                        "encode": {"x": "day", "y": "Copilot turns"},
                    },
                ],
            },
            height=300,
            alt="Daily count of portfolio page events and Copilot chat turns over the selected window",
        )
    else:
        st.caption("No daily trend points available.")

with col_right.card(
    "Top clicked capabilities",
    icon=":material/bar_chart:",
    caption="Which portfolio capabilities visitors explore most",
):
    func_clicks = page_events_df[
        page_events_df["event_type"] == "functionality_click"
    ].copy()
    if not func_clicks.empty:
        func_summary = (
            func_clicks.groupby("element_label", dropna=True)
            .size()
            .reset_index(name="clicks")
            .sort_values("clicks", ascending=True)
        )
        st.echarts_chart(
            {
                "tooltip": {"trigger": "axis", "axisPointer": {"type": "shadow"}},
                "grid": {"top": 12, "left": 150, "right": 24, "bottom": 28},
                "dataset": {"source": func_summary},
                "xAxis": {"type": "value"},
                "yAxis": {"type": "category"},
                "series": [
                    {
                        "type": "bar",
                        "name": "Clicks",
                        "encode": {"x": "clicks", "y": "element_label"},
                        "label": {"show": True, "position": "right"},
                    }
                ],
            },
            height=300,
            alt="Horizontal bar chart of visitor clicks per Silo portfolio capability",
        )
    else:
        st.caption("No functionality click events recorded yet.")

# Row 3: Quantitative vs Qualitative Breakdown
q_left, q_right = st.columns(2, gap="medium")

with q_left.card(
    "Quantitative breakdown — Traffic & models",
    icon=":material/table_rows:",
    caption="Referrer sources and event mix across the portfolio",
):
    if not page_events_df.empty:
        ref_df = (
            page_events_df.fillna({"referrer": "direct"})
            .groupby("referrer")
            .agg(
                events=("id", "count"),
                visitors=("visitor_id", "nunique"),
                avg_dwell_s=("duration_ms", lambda s: round(s.dropna().mean() / 1000, 1) if not s.dropna().empty else 0.0),
            )
            .sort_values("events", ascending=False)
            .reset_index()
        )
        st.dataframe(
            ref_df,
            hide_index=True,
            column_config={
                "referrer": st.column_config.TextColumn("Referrer"),
                "events": st.column_config.NumberColumn("Events", format="%d"),
                "visitors": st.column_config.NumberColumn("Visitors", format="%d"),
                "avg_dwell_s": st.column_config.NumberColumn("Avg dwell (s)", format="%.1f s"),
            },
            alt="Portfolio traffic metrics grouped by referrer source",
        )

with q_right.card(
    "Qualitative breakdown — Copilot verdict & tags",
    icon=":material/psychology:",
    caption="Human and automated qualitative signals from CopilotChat reviews",
):
    if not reviewed.empty:
        verdict_counts = (
            reviewed["verdict"]
            .value_counts()
            .rename_axis("verdict")
            .reset_index(name="count")
        )
        st.echarts_chart(
            {
                "tooltip": {"trigger": "item", "formatter": "{b}: {c} ({d}%)"},
                "legend": {"bottom": 0},
                "dataset": {"source": verdict_counts},
                "series": [
                    {
                        "type": "pie",
                        "radius": ["45%", "72%"],
                        "encode": {"itemName": "verdict", "value": "count"},
                        "label": {"formatter": "{b}: {c} ({d}%)"},
                    }
                ],
            },
            height=240,
            alt="Share of reviewed Copilot responses by qualitative verdict: pass, needs review, and fail",
        )
    else:
        st.caption("No qualitative feedback recorded yet. Add reviews on the Copilot & Langfuse page.")
