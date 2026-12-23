"""Self-hosted / open-source Langfuse trace sync adapter."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import httpx

from app.contexts.telemetry.domain.models import ChatInteraction


def _parse_iso_dt(value: Any) -> datetime:
    if isinstance(value, str) and value.strip():
        try:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
        except ValueError:
            pass
    return datetime.now(UTC)


def _extract_text_from_payload(payload: Any) -> str:
    """Extract readable user/assistant text from LangChain/OpenAI/raw JSON payloads."""
    if payload is None:
        return ""
    if isinstance(payload, str):
        return payload.strip()
    if isinstance(payload, list):
        for item in reversed(payload):
            if isinstance(item, dict):
                role = str(item.get("role") or item.get("type") or "").lower()
                if role in {"user", "human", "assistant", "ai"} and item.get("content"):
                    return _extract_text_from_payload(item["content"])
                if "kwargs" in item and isinstance(item["kwargs"], dict):
                    content = item["kwargs"].get("content")
                    if content:
                        return _extract_text_from_payload(content)
        return str(payload)[:2000]
    if isinstance(payload, dict):
        if "generations" in payload and isinstance(payload["generations"], list):
            for gen_group in payload["generations"]:
                if isinstance(gen_group, list) and gen_group:
                    first = gen_group[0]
                    if isinstance(first, dict):
                        if first.get("text"):
                            return str(first["text"]).strip()
                        if first.get("message"):
                            return _extract_text_from_payload(first["message"])
        for key in ("messages", "content", "text", "output", "input", "prompt", "response"):
            if key in payload and payload[key]:
                return _extract_text_from_payload(payload[key])
        return str(payload)[:2000]
    return str(payload)[:2000]


def _extract_tool_names(output_payload: Any) -> list[str]:
    names: list[str] = []
    if isinstance(output_payload, dict):
        if isinstance(output_payload.get("tool_calls"), list):
            for tc in output_payload["tool_calls"]:
                if isinstance(tc, dict) and tc.get("name"):
                    names.append(str(tc["name"]))
        if isinstance(output_payload.get("generations"), list):
            for grp in output_payload["generations"]:
                if isinstance(grp, list):
                    for item in grp:
                        if isinstance(item, dict):
                            msg = item.get("message") or {}
                            if isinstance(msg, dict):
                                kwargs = msg.get("kwargs") or msg
                                if isinstance(kwargs, dict):
                                    tcs = kwargs.get("tool_calls") or []
                                    if isinstance(tcs, list):
                                        for tc in tcs:
                                            if isinstance(tc, dict) and tc.get("name"):
                                                names.append(str(tc["name"]))
    return list(dict.fromkeys(names))


def check_langfuse_reachable(base_url: str) -> bool:
    """Check whether the local/self-hosted Langfuse server responds to its health endpoint."""
    try:
        resp = httpx.get(f"{base_url.rstrip('/')}/api/public/health", timeout=2.0)
        return resp.status_code == 200
    except Exception:
        return False


def fetch_langfuse_interactions(
    *,
    public_key: str,
    secret_key: str,
    base_url: str,
    limit: int = 50,
) -> list[ChatInteraction]:
    """Fetch recent GENERATION observations from Langfuse (v2 API with v1 fallback)."""
    base = base_url.rstrip("/")
    capped_limit = max(1, min(limit, 100))

    resp = httpx.get(
        f"{base}/api/public/v2/observations",
        params={
            "type": "GENERATION",
            "limit": capped_limit,
            "fields": "core,basic,time,io,metadata,model,usage,trace_context",
        },
        auth=(public_key, secret_key),
        timeout=15.0,
    )
    if resp.status_code == 404:
        # Fallback for self-hosted builds serving v1 observations endpoint
        resp = httpx.get(
            f"{base}/api/public/observations",
            params={"type": "GENERATION", "limit": capped_limit},
            auth=(public_key, secret_key),
            timeout=15.0,
        )
    resp.raise_for_status()
    data = resp.json()
    items = data.get("data", []) if isinstance(data, dict) else []

    interactions: list[ChatInteraction] = []
    for obs in items:
        if not isinstance(obs, dict):
            continue
        obs_id = str(obs.get("id") or "")
        trace_id = str(obs.get("traceId") or obs_id)
        if not trace_id:
            continue

        start_dt = _parse_iso_dt(obs.get("startTime"))
        end_raw = obs.get("endTime")
        latency_ms = 0
        if obs.get("latency") is not None:
            try:
                latency_ms = max(0, int(float(obs["latency"]) * 1000))
            except (TypeError, ValueError):
                latency_ms = 0
        elif end_raw:
            end_dt = _parse_iso_dt(end_raw)
            latency_ms = max(0, int((end_dt - start_dt).total_seconds() * 1000))

        usage = obs.get("usageDetails") or obs.get("usage") or {}
        if not isinstance(usage, dict):
            usage = {}
        pt = int(usage.get("input") or usage.get("promptTokens") or usage.get("input_tokens") or 0)
        ct = int(usage.get("output") or usage.get("completionTokens") or usage.get("output_tokens") or 0)
        tt = int(usage.get("total") or usage.get("totalTokens") or usage.get("total_tokens") or (pt + ct))

        metadata = obs.get("metadata") if isinstance(obs.get("metadata"), dict) else {}
        route = str(metadata.get("route") or "/")
        active_func = metadata.get("active_functionality")
        session_id = str(
            obs.get("sessionId")
            or metadata.get("langfuse_session_id")
            or metadata.get("session_id")
            or f"lf_{trace_id[:12]}"
        )
        level = str(obs.get("level") or "DEFAULT").upper()
        status = "error" if level == "ERROR" else "success"

        user_text = (
            _extract_text_from_payload(obs.get("input"))
            or f"(Langfuse generation: {obs.get('name') or obs_id[:8]})"
        )
        assistant_text = _extract_text_from_payload(obs.get("output"))

        interactions.append(
            ChatInteraction(
                session_id=session_id[:128],
                thread_id=session_id[:128],
                langfuse_trace_id=f"lf:{obs_id or trace_id}"[:128],
                route=route[:255],
                active_functionality=str(active_func)[:128] if active_func else None,
                user_message=user_text,
                assistant_response=assistant_text,
                model=str(obs.get("model") or obs.get("name") or "unknown")[:160],
                provider="langfuse",
                prompt_tokens=max(0, pt),
                completion_tokens=max(0, ct),
                total_tokens=max(0, tt),
                latency_ms=latency_ms,
                tool_calls=_extract_tool_names(obs.get("output")),
                status=status,
                error_message=str(obs.get("statusMessage"))
                if status == "error" and obs.get("statusMessage")
                else None,
                created_at=start_dt,
            )
        )
    return interactions
