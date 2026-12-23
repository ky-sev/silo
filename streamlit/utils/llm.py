"""OpenAI-compatible local LLM helper supporting Ollama and Docker Model Runner."""

from __future__ import annotations

from dataclasses import dataclass
import time

import httpx
import streamlit as st

from utils.db import get_env_default

PROVIDER_PRESETS: dict[str, dict[str, str]] = {
    "Env default": {
        "base_url": get_env_default("OPENAI_BASE_URL", "http://localhost:11434/v1"),
        "api_key": get_env_default("OPENAI_API_KEY", "not-needed"),
        "model": get_env_default("COPILOTKIT_AGENT_MODEL", "llama3.2:3b"),
        "provider": "env-default",
    },
    "Local Ollama": {
        "base_url": "http://localhost:11434/v1",
        "api_key": "ollama",
        "model": "llama3.2:3b",
        "provider": "ollama",
    },
    "Docker Model Runner": {
        "base_url": "http://localhost:12434/engines/v1",
        "api_key": "not-needed",
        "model": "ai/qwen3:8b-q8_0",
        "provider": "docker-model-runner",
    },
}


@dataclass(frozen=True)
class CompletionResult:
    ok: bool
    content: str
    model: str
    latency_ms: int
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    error: str | None = None


def infer_provider_name(base_url: str) -> str:
    lower = base_url.lower()
    if "11434" in lower:
        return "ollama"
    if "12434" in lower:
        return "docker-model-runner"
    return "openai-compatible"


@st.cache_data(ttl="60s", show_spinner=False)
def list_available_models(base_url: str, api_key: str) -> tuple[list[str], str | None]:
    """Fetch `/models` from an OpenAI-compatible endpoint."""
    url = f"{base_url.rstrip('/')}/models"
    try:
        resp = httpx.get(
            url,
            headers={"Authorization": f"Bearer {api_key or 'not-needed'}"},
            timeout=3.0,
        )
        resp.raise_for_status()
        payload = resp.json()
        models = [
            str(item["id"])
            for item in payload.get("data", [])
            if isinstance(item, dict) and item.get("id")
        ]
        return sorted(set(models)), None
    except Exception as exc:
        return [], str(exc)


def run_chat_completion(
    *,
    base_url: str,
    api_key: str,
    model: str,
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.2,
    timeout: float = 60.0,
) -> CompletionResult:
    """Invoke `/chat/completions` and return latency, tokens, and text."""
    url = f"{base_url.rstrip('/')}/chat/completions"
    messages: list[dict[str, str]] = []
    if system_prompt.strip():
        messages.append({"role": "system", "content": system_prompt.strip()})
    messages.append({"role": "user", "content": user_prompt.strip()})

    started = time.perf_counter()
    try:
        resp = httpx.post(
            url,
            headers={
                "Authorization": f"Bearer {api_key or 'not-needed'}",
                "Content-Type": "application/json",
            },
            json={
                "model": model,
                "messages": messages,
                "temperature": temperature,
            },
            timeout=timeout,
        )
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        resp.raise_for_status()
        data = resp.json()
        choices = data.get("choices") or []
        content = ""
        if choices and isinstance(choices[0], dict):
            msg = choices[0].get("message") or {}
            content = str(msg.get("content") or "")
        usage = data.get("usage") or {}
        pt = int(usage.get("prompt_tokens") or 0)
        ct = int(usage.get("completion_tokens") or 0)
        tt = int(usage.get("total_tokens") or (pt + ct))
        return CompletionResult(
            ok=True,
            content=content,
            model=str(data.get("model") or model),
            latency_ms=elapsed_ms,
            prompt_tokens=pt,
            completion_tokens=ct,
            total_tokens=tt,
        )
    except Exception as exc:
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return CompletionResult(
            ok=False,
            content="",
            model=model,
            latency_ms=elapsed_ms,
            prompt_tokens=0,
            completion_tokens=0,
            total_tokens=0,
            error=str(exc),
        )
