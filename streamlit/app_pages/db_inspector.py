"""Events & DB inspector — PostgreSQL schema browser, domain event stream, and read-only SQL."""

import json

import pandas as pd
import streamlit as st

from utils.db import query_df, run_readonly_sql

st.caption(
    "Inspect Silo's per-context PostgreSQL schemas (`telemetry`, `evals`), filter the "
    "immutable domain event log, and run safe read-only SQL queries."
)

view_mode = st.segmented_control(
    "Inspector section",
    ["Schema & tables", "Domain events", "Read-only SQL"],
    default="Schema & tables",
    required=True,
    key="db_inspector_section",
    bind="query-params",
    label_visibility="collapsed",
)

if view_mode == "Schema & tables":
    tables_df, err = query_df(
        """
        SELECT
            schemaname AS schema_name,
            relname AS table_name,
            n_live_tup AS est_rows
        FROM pg_stat_user_tables
        WHERE schemaname IN ('telemetry', 'evals', 'public')
        ORDER BY schemaname, relname
        """,
        ttl="15s",
    )
    if err:
        st.error(f"Could not inspect PostgreSQL tables: `{err}`", title="Database error")
        st.stop()

    col_meta, col_preview = st.columns([2, 3], gap="medium")

    with col_meta.card(
        "Bounded-context tables",
        icon=":material/database:",
        caption="Tables organized by PostgreSQL schema",
    ):
        if tables_df.empty:
            st.info(
                "No tables found in `telemetry` or `evals`. Start FastAPI or run `python -m app.seed`.",
                icon=":material/info:",
            )
        else:
            st.dataframe(
                tables_df,
                hide_index=True,
                column_config={
                    "schema_name": st.column_config.TextColumn("Schema"),
                    "table_name": st.column_config.TextColumn("Table"),
                    "est_rows": st.column_config.NumberColumn("Est. rows", format="%d"),
                },
                alt="List of PostgreSQL tables grouped by bounded-context schema with estimated row counts",
            )

    with col_preview.card(
        "Table preview",
        icon=":material/table_rows:",
        caption="Inspect the latest 50 rows of any bounded-context table",
    ):
        if not tables_df.empty:
            table_choices = [
                f"{row.schema_name}.{row.table_name}" for row in tables_df.itertuples()
            ]
            selected_table = st.selectbox(
                "Table to preview",
                table_choices,
                key="inspector_selected_table",
            )
            # Safe allowlist check against discovered pg_stat_user_tables entries
            if selected_table in table_choices:
                schema_part, table_part = selected_table.split(".", 1)
                preview_df, prev_err = query_df(
                    f'SELECT * FROM "{schema_part}"."{table_part}" ORDER BY created_at DESC LIMIT 50',
                    ttl="10s",
                )
                if prev_err:
                    # Fallback if a table doesn't have created_at
                    preview_df, prev_err = query_df(
                        f'SELECT * FROM "{schema_part}"."{table_part}" LIMIT 50',
                        ttl="10s",
                    )
                if prev_err:
                    st.error(f"Failed to preview `{selected_table}`: `{prev_err}`")
                else:
                    st.dataframe(
                        preview_df,
                        hide_index=True,
                        alt=f"Latest 50 rows from PostgreSQL table {selected_table}",
                    )

elif view_mode == "Domain events":
    events_df, ev_err = query_df(
        """
        SELECT
            id::text AS id,
            created_at,
            context,
            event_type,
            aggregate_type,
            aggregate_id,
            payload
        FROM telemetry.domain_events
        ORDER BY created_at DESC
        LIMIT 250
        """,
        ttl="15s",
    )
    if ev_err:
        st.error(f"Could not query `telemetry.domain_events`: `{ev_err}`", title="Database error")
        st.stop()

    if events_df.empty:
        st.info("No domain events recorded yet.", icon=":material/info:")
        st.stop()

    with st.container(horizontal=True, vertical_alignment="bottom"):
        contexts = sorted(events_df["context"].dropna().unique().tolist())
        chosen_contexts = st.pills(
            "Bounded context",
            contexts,
            selection_mode="multi",
            key="domain_events_contexts",
        )
        event_types = sorted(events_df["event_type"].dropna().unique().tolist())
        chosen_types = st.multiselect(
            "Event types",
            event_types,
            key="domain_events_types",
        )

    filtered = events_df.copy()
    if chosen_contexts:
        filtered = filtered[filtered["context"].isin(chosen_contexts)]
    if chosen_types:
        filtered = filtered[filtered["event_type"].isin(chosen_types)]

    filtered["payload_preview"] = filtered["payload"].apply(
        lambda p: json.dumps(p, ensure_ascii=False) if isinstance(p, (dict, list)) else str(p)
    )

    with st.card(
        "Immutable domain event stream",
        icon=":material/event_note:",
        caption=f"Showing {len(filtered)} most recent domain events across Silo contexts",
    ):
        st.dataframe(
            filtered[
                [
                    "created_at",
                    "context",
                    "event_type",
                    "aggregate_type",
                    "aggregate_id",
                    "payload_preview",
                ]
            ],
            hide_index=True,
            column_config={
                "created_at": st.column_config.DatetimeColumn("Timestamp", format="MMM DD, HH:mm:ss"),
                "context": st.column_config.TextColumn("Context"),
                "event_type": st.column_config.TextColumn("Event type"),
                "aggregate_type": st.column_config.TextColumn("Aggregate"),
                "aggregate_id": st.column_config.TextColumn("Aggregate ID"),
                "payload_preview": st.column_config.TextColumn("Payload JSON", width="large"),
            },
            alt="Domain event log showing timestamps, bounded contexts, event types, aggregates, and JSON payloads",
        )

else:
    PRESET_QUERIES: dict[str, str] = {
        "Top clicked functionalities": (
            "SELECT element_label, category, COUNT(*) AS clicks, "
            "ROUND(AVG(duration_ms) / 1000.0, 1) AS avg_dwell_sec\n"
            "FROM telemetry.page_events\n"
            "WHERE event_type = 'functionality_click'\n"
            "GROUP BY element_label, category\n"
            "ORDER BY clicks DESC;"
        ),
        "Model performance & qualitative score": (
            "SELECT c.model, c.provider, COUNT(*) AS turns, "
            "ROUND(AVG(c.latency_ms), 1) AS avg_latency_ms, "
            "ROUND(AVG(c.total_tokens), 1) AS avg_tokens, "
            "ROUND(AVG(f.score), 2) AS avg_qual_score\n"
            "FROM telemetry.chat_interactions c\n"
            "LEFT JOIN telemetry.interaction_feedback f ON f.interaction_id = c.id\n"
            "GROUP BY c.model, c.provider\n"
            "ORDER BY turns DESC;"
        ),
        "Eval pass rate progression": (
            "SELECT created_at, suite_name, prompt_version, model, "
            "ROUND((pass_rate * 100)::numeric, 1) AS pass_pct, avg_latency_ms\n"
            "FROM evals.eval_runs\n"
            "ORDER BY created_at DESC;"
        ),
    }

    with st.card(
        "Read-only SQL runner",
        icon=":material/terminal:",
        caption="Only SELECT, WITH, SHOW, and EXPLAIN statements are permitted",
    ):
        preset_name = st.selectbox(
            "Starter query",
            list(PRESET_QUERIES.keys()),
            key="sql_preset_choice",
        )
        sql_input = st.text_area(
            "SQL query",
            value=PRESET_QUERIES[preset_name],
            height=150,
            key=f"sql_editor_{preset_name}",
        )
        run_sql = st.button(
            "Run query",
            type="primary",
            icon=":material/play_arrow:",
            key="run_readonly_sql_btn",
        )

        if run_sql:
            result_df, sql_err = run_readonly_sql(sql_input)
            if sql_err:
                st.error(sql_err, title="Query blocked or failed", icon=":material/error:")
            else:
                st.caption(f"Returned {len(result_df)} rows.")
                st.dataframe(
                    result_df,
                    hide_index=True,
                    alt="Read-only SQL query results from PostgreSQL",
                )
                if not result_df.empty:
                    csv_bytes = result_df.to_csv(index=False).encode("utf-8")
                    st.download_button(
                        "Download CSV",
                        data=csv_bytes,
                        file_name="silo_query_results.csv",
                        mime="text/csv",
                        icon=":material/download:",
                    )
