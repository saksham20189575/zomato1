"""Groq Chat Completions client (OpenAI-compatible HTTP API)."""

from __future__ import annotations

import time
from typing import Any

import httpx

from zomato_recsys.llm.config import GroqSettings
from zomato_recsys.llm.parse import parse_ranking_json
from zomato_recsys.llm.types import LLMResult


_RETRYABLE = {429, 502, 503, 504}


class GroqChatClient:
    """
    Minimal Groq client using HTTPX (Phase 3).

    Swappable ``http_client`` for tests (``httpx.MockTransport``).
    """

    __slots__ = ("_settings", "_client", "_own_client")

    def __init__(self, settings: GroqSettings, http_client: httpx.Client | None = None) -> None:
        self._settings = settings
        self._own_client = http_client is None
        timeout = httpx.Timeout(settings.timeout_seconds)
        self._client = http_client or httpx.Client(timeout=timeout)

    def close(self) -> None:
        if self._own_client:
            self._client.close()

    def __enter__(self) -> GroqChatClient:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def complete(self, messages: list[dict[str, str]]) -> LLMResult:
        if not self._settings.api_key:
            return LLMResult(
                raw_content="",
                latency_ms=0.0,
                model=self._settings.model,
                parsed=None,
                error="missing_api_key: set GROQ_API_KEY (or LLM_API_KEY) in the environment",
                http_status=None,
            )

        url = f"{self._settings.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self._settings.api_key}",
            "Content-Type": "application/json",
        }
        body: dict[str, Any] = {
            "model": self._settings.model,
            "messages": messages,
            "temperature": self._settings.temperature,
        }
        if self._settings.use_json_object:
            body["response_format"] = {"type": "json_object"}

        t0 = time.perf_counter()
        last_status: int | None = None
        last_text = ""
        for attempt in range(self._settings.max_retries + 1):
            try:
                resp = self._client.post(url, headers=headers, json=body)
            except httpx.TimeoutException:
                return LLMResult(
                    raw_content="",
                    latency_ms=(time.perf_counter() - t0) * 1000.0,
                    model=self._settings.model,
                    parsed=None,
                    error="http_timeout",
                    http_status=None,
                )
            last_status = resp.status_code
            last_text = resp.text
            if resp.status_code in _RETRYABLE and attempt < self._settings.max_retries:
                delay = min(8.0, 0.5 * (2**attempt))
                time.sleep(delay)
                continue
            if resp.status_code >= 400:
                return LLMResult(
                    raw_content=last_text[:4000],
                    latency_ms=(time.perf_counter() - t0) * 1000.0,
                    model=self._settings.model,
                    parsed=None,
                    error=f"http_{resp.status_code}",
                    http_status=resp.status_code,
                )
            break

        latency_ms = (time.perf_counter() - t0) * 1000.0
        try:
            data = resp.json()
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, ValueError, TypeError) as e:
            return LLMResult(
                raw_content=last_text[:4000],
                latency_ms=latency_ms,
                model=self._settings.model,
                parsed=None,
                error=f"bad_response_shape: {e}",
                http_status=last_status,
            )
        if not isinstance(content, str):
            return LLMResult(
                raw_content=str(content),
                latency_ms=latency_ms,
                model=self._settings.model,
                parsed=None,
                error="bad_message_content_type",
                http_status=last_status,
            )
        try:
            parsed = parse_ranking_json(content)
        except ValueError as e:
            return LLMResult(
                raw_content=content,
                latency_ms=latency_ms,
                model=self._settings.model,
                parsed=None,
                error=f"parse_error: {e}",
                http_status=last_status,
            )
        return LLMResult(
            raw_content=content,
            latency_ms=latency_ms,
            model=self._settings.model,
            parsed=parsed,
            error=None,
            http_status=last_status,
        )
