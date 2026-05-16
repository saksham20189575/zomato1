"""Load Groq-related settings from ``config/app.toml`` and environment."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from zomato_recsys.bootstrap import find_repo_root, load_app_config


@dataclass(frozen=True, slots=True)
class GroqSettings:
    api_key: str
    base_url: str
    model: str
    timeout_seconds: float
    temperature: float
    max_retries: int
    max_free_text_chars: int
    max_candidate_name_chars: int
    use_json_object: bool


def _env_str(name: str, default: str) -> str:
    v = os.environ.get(name)
    return (v.strip() if isinstance(v, str) and v.strip() else default)


def _env_float(name: str, default: float) -> float:
    v = os.environ.get(name)
    if v is None or not str(v).strip():
        return default
    return float(v)


def _env_int(name: str, default: int) -> int:
    v = os.environ.get(name)
    if v is None or not str(v).strip():
        return default
    return int(v)


def _env_bool(name: str, default: bool) -> bool:
    v = os.environ.get(name)
    if v is None or not str(v).strip():
        return default
    return str(v).strip().lower() in ("1", "true", "yes", "on")


def load_groq_settings(repo_root: Path | None = None) -> GroqSettings:
    root = repo_root or find_repo_root()
    cfg = load_app_config(root / "config" / "app.toml")
    g: dict[str, Any] = cfg.get("groq", {}) or {}

    api_key = os.environ.get("GROQ_API_KEY", "").strip() or os.environ.get("LLM_API_KEY", "").strip()
    base_url = _env_str("GROQ_BASE_URL", str(g.get("base_url", "https://api.groq.com/openai/v1")))
    model = _env_str("GROQ_MODEL", str(g.get("model", "llama-3.3-70b-versatile")))
    timeout_seconds = _env_float("GROQ_TIMEOUT_SECONDS", float(g.get("timeout_seconds", 45)))
    temperature = _env_float("GROQ_TEMPERATURE", float(g.get("temperature", 0.2)))
    max_retries = _env_int("GROQ_MAX_RETRIES", int(g.get("max_retries", 2)))
    max_free_text = _env_int("GROQ_MAX_FREE_TEXT_CHARS", int(g.get("max_free_text_chars", 2000)))
    max_name = _env_int("GROQ_MAX_CANDIDATE_NAME_CHARS", int(g.get("max_candidate_name_chars", 96)))
    raw_json = g.get("use_json_object", True)
    if isinstance(raw_json, bool):
        default_json = raw_json
    else:
        default_json = str(raw_json).strip().lower() in ("1", "true", "yes")
    use_json = _env_bool("GROQ_JSON_OBJECT", default_json)

    return GroqSettings(
        api_key=api_key,
        base_url=base_url.rstrip("/"),
        model=model,
        timeout_seconds=timeout_seconds,
        temperature=temperature,
        max_retries=max(0, max_retries),
        max_free_text_chars=max(64, max_free_text),
        max_candidate_name_chars=max(16, max_name),
        use_json_object=use_json,
    )
