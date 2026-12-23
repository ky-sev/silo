"""Silo internal console — multipage Streamlit entrypoint."""

import streamlit as st

from utils.db import (
    check_backend_health,
    check_db_status,
    get_sync_status,
    trigger_langfuse_sync,
)
from utils.llm import PROVIDER_PRESETS

st.set_page_config(layout="wide")

# Initialize shared LLM configuration once per session
if "llm_preset" not in st.session_state:
    st.session_state.llm_preset = "Env default"
if "llm_base_url" not in st.session_state:
    st.session_state.llm_base_url = PROVIDER_PRESETS["Env default"]["base_url"]
if "llm_api_key" not in st.session_state:
    st.session_state.llm_api_key = PROVIDER_PRESETS["Env default"]["api_key"]
if "llm_model" not in st.session_state:
    st.session_state.llm_model = PROVIDER_PRESETS["Env default"]["model"]

page = st.navigation(
    [
        st.Page(
            "app_pages/overview.py",
            title="Portfolio overview",
            icon=":material/monitoring:",
            help=(
                "High-level quantitative and qualitative portfolio metrics: "
                "page traffic, Copilot engagement, latency, and feedback quality."
            ),
        ),
        st.Page(
            "app_pages/copilot_analytics.py",
            title="Copilot & Langfuse",
            icon=":material/forum:",
            help=(
                "Inspect CopilotChat runs, latency and token trends, Langfuse "
                "trace links, and submit qualitative review tags and notes."
            ),
        ),
        st.Page(
            "app_pages/prompt_lab.py",
            title="Prompt testing",
            icon=":material/science:",
            help=(
                "Run live prompt experiments against Ollama or Docker Model Runner, "
                "rate outputs qualitatively, and save results to PostgreSQL."
            ),
        ),
        st.Page(
            "app_pages/evals.py",
            title="Evals workbench",
            icon=":material/fact_check:",
            help=(
                "Compare quantitative pass rates and latency across prompt versions "
                "and models, or run the portfolio eval suite live."
            ),
        ),
        st.Page(
            "app_pages/db_inspector.py",
            title="Events & DB inspector",
            icon=":material/database:",
            help=(
                "Browse PostgreSQL schemas and tables, filter domain events, "
                "and execute safe read-only SQL queries."
            ),
        ),
    ],
    position="top",
)

with st.sidebar:
    st.subheader("System status", anchor=False)
    db_ok, db_detail = check_db_status()
    api_ok, api_detail = check_backend_health()

    if db_ok:
        pg_short = db_detail.split(",")[0]
        st.badge("PostgreSQL connected", icon=":material/check_circle:", color="green")
        st.caption(pg_short)
    else:
        st.badge("PostgreSQL offline", icon=":material/error:", color="red")
        st.caption("Start Postgres via `docker compose up -d postgres`.")

    if api_ok:
        st.badge("FastAPI online", icon=":material/check_circle:", color="green")
    else:
        st.badge("FastAPI offline", icon=":material/info:", color="orange")
        st.caption("Reads still work directly against PostgreSQL.")

    st.divider()
    st.subheader("Local LLM target", anchor=False)

    def _apply_preset() -> None:
        preset = PROVIDER_PRESETS[st.session_state.llm_preset]
        st.session_state.llm_base_url = preset["base_url"]
        st.session_state.llm_api_key = preset["api_key"]
        st.session_state.llm_model = preset["model"]

    st.selectbox(
        "Endpoint preset",
        list(PROVIDER_PRESETS.keys()),
        key="llm_preset",
        on_change=_apply_preset,
    )
    st.text_input("OpenAI-compatible base URL", key="llm_base_url")
    st.text_input("Model ID", key="llm_model")

    st.divider()
    st.subheader("Local Langfuse (optional)", anchor=False)
    sync_info = get_sync_status()
    langfuse_ui_url = str(sync_info.get("langfuse_public_url") or "http://localhost:3000")

    if sync_info.get("langfuse_reachable"):
        st.badge("Langfuse online (:3000)", icon=":material/check_circle:", color="green")
    else:
        st.badge("Langfuse profile stopped", icon=":material/info:", color="gray")
        st.caption("Start with `docker compose --profile langfuse up -d`")

    if st.button(
        "Sync local Langfuse",
        icon=":material/sync:",
        width="stretch",
        key="sidebar_sync_langfuse",
    ):
        with st.spinner("Syncing recent generations from local Langfuse..."):
            ok, res = trigger_langfuse_sync(limit=50)
        if ok and isinstance(res, dict):
            st.session_state.last_sync_banner = (
                "success",
                f"Langfuse sync complete: {res['inserted']} added, {res['skipped']} already stored ({res['fetched']} fetched).",
            )
            st.rerun()
        else:
            st.session_state.last_sync_banner = ("error", f"Langfuse sync failed: {res}")

    st.link_button(
        "Open Langfuse UI",
        url=langfuse_ui_url,
        icon=":material/open_in_new:",
        width="stretch",
    )

    banner = st.session_state.get("last_sync_banner")
    if isinstance(banner, tuple) and len(banner) == 2:
        kind, msg = banner
        if kind == "success":
            st.success(msg, icon=":material/check_circle:")
        else:
            st.error(msg, title="Langfuse sync error", icon=":material/error:")

    st.divider()
    if st.button(
        "Refresh cached data",
        icon=":material/refresh:",
        width="stretch",
        key="sidebar_refresh_cache",
    ):
        st.cache_data.clear()
        st.rerun()

st.title(page.title, icon=page.icon, anchor=False)
page.run()
