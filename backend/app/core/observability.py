"""Langfuse v4 observability setup for the Silo FastAPI backend.

Follows Silo's DDD boundaries:
- Keep `backend/app/contexts/<context>/domain/` free of Langfuse imports.
- Use `observe` and `trace_request_context` at `api/` and `infra/` boundaries.
"""

from __future__ import annotations

import logging
import os
import re
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

logger = logging.getLogger(__name__)

_SENSITIVE_KEYS = frozenset(
    {
        "api_key",
        "apikey",
        "authorization",
        "password",
        "secret",
        "secret_key",
        "token",
        "access_token",
        "refresh_token",
    }
)
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")


def is_langfuse_configured() -> bool:
    """Return True when required Langfuse API credentials are set in env."""
    return bool(
        os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY")
    )


def _normalize_langfuse_host_env() -> None:
    """Support both LANGFUSE_BASE_URL (v4 standard) and LANGFUSE_HOST."""
    base_url = os.getenv("LANGFUSE_BASE_URL")
    host = os.getenv("LANGFUSE_HOST")
    if base_url and not host:
        os.environ["LANGFUSE_HOST"] = base_url
    elif host and not base_url:
        os.environ["LANGFUSE_BASE_URL"] = host


def mask_sensitive_data(data: Any) -> Any:
    """Recursively redact secrets and emails before sending payloads to Langfuse."""
    if isinstance(data, dict):
        return {
            k: "[REDACTED]"
            if str(k).lower() in _SENSITIVE_KEYS
            else mask_sensitive_data(v)
            for k, v in data.items()
        }
    if isinstance(data, list):
        return [mask_sensitive_data(item) for item in data]
    if isinstance(data, str):
        return _EMAIL_RE.sub("[REDACTED_EMAIL]", data)
    return data


def init_langfuse() -> bool:
    """Initialize the Langfuse v4 singleton client and verify auth when configured."""
    if not is_langfuse_configured():
        logger.info(
            "Langfuse credentials not configured; tracing is disabled."
        )
        return False

    _normalize_langfuse_host_env()

    base_url = os.getenv("LANGFUSE_BASE_URL", "http://localhost:3000").rstrip("/")
    try:
        import httpx

        probe = httpx.get(f"{base_url}/api/public/health", timeout=1.5)
        if probe.status_code != 200:
            logger.info(
                "Langfuse at %s returned %s; tracing disabled until started with `docker compose --profile langfuse up -d`.",
                base_url,
                probe.status_code,
            )
            return False
    except Exception:
        logger.info(
            "Langfuse at %s is not running; tracing disabled (optional profile: `docker compose --profile langfuse up -d`).",
            base_url,
        )
        return False

    try:
        from langfuse import get_client

        client = get_client()
        if client.auth_check():
            logger.info("Langfuse tracing initialized and authenticated.")
            return True
        logger.warning(
            "Langfuse auth_check failed; check LANGFUSE_PUBLIC_KEY, "
            "LANGFUSE_SECRET_KEY, and LANGFUSE_BASE_URL."
        )
        return False
    except Exception:
        logger.warning("Failed to initialize Langfuse client cleanly.")
        return False


def shutdown_langfuse() -> None:
    """Flush buffered telemetry and shut down Langfuse background workers."""
    if not is_langfuse_configured():
        return

    try:
        from langfuse import get_client

        get_client().shutdown()
    except Exception:
        logger.exception("Failed to shut down Langfuse client cleanly.")


@contextmanager
def trace_request_context(
    *,
    feature: str,
    user_id: str | None = None,
    session_id: str | None = None,
    tags: list[str] | None = None,
    metadata: dict[str, Any] | None = None,
) -> Iterator[None]:
    """Propagate Langfuse v4 attributes across nested spans/generations.

    Safe no-op when Langfuse credentials are not configured.
    """
    if not is_langfuse_configured():
        yield
        return

    from langfuse import propagate_attributes

    safe_metadata = mask_sensitive_data({"feature": feature, **(metadata or {})})
    merged_tags = ["silo", "fastapi", *(tags or [])]

    kwargs: dict[str, Any] = {
        "tags": merged_tags,
        "metadata": safe_metadata,
    }
    if user_id:
        kwargs["user_id"] = user_id
    if session_id:
        kwargs["session_id"] = session_id

    with propagate_attributes(**kwargs):
        yield
