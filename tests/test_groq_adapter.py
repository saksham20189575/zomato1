from __future__ import annotations

import json

import httpx

from zomato_recsys.llm.config import GroqSettings
from zomato_recsys.llm.groq_adapter import GroqChatClient


def _ok_payload() -> dict:
    inner = {"summary": "ok", "rankings": [{"restaurant_id": "a", "rank": 1, "explanation": "x"}]}
    return {"choices": [{"message": {"content": json.dumps(inner)}}]}


def test_groq_client_success_with_mock_transport():
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        return httpx.Response(200, json=_ok_payload())

    transport = httpx.MockTransport(handler)
    settings = GroqSettings(
        api_key="dummy",
        base_url="https://api.groq.com/openai/v1",
        model="test-model",
        timeout_seconds=30.0,
        temperature=0.0,
        max_retries=0,
        max_free_text_chars=2000,
        max_candidate_name_chars=96,
        use_json_object=False,
    )
    with httpx.Client(transport=transport) as client:
        gc = GroqChatClient(settings, http_client=client)
        res = gc.complete([{"role": "user", "content": "hi"}])
    assert res.error is None
    assert res.parsed is not None
    assert res.parsed.picks[0].restaurant_id == "a"
    assert res.latency_ms >= 0.0
    assert len(calls) == 1


def test_groq_client_retries_429():
    state = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        state["n"] += 1
        if state["n"] < 3:
            return httpx.Response(429, json={"error": "rate"})
        return httpx.Response(200, json=_ok_payload())

    transport = httpx.MockTransport(handler)
    settings = GroqSettings(
        api_key="dummy",
        base_url="https://api.groq.com/openai/v1",
        model="test-model",
        timeout_seconds=30.0,
        temperature=0.0,
        max_retries=3,
        max_free_text_chars=2000,
        max_candidate_name_chars=96,
        use_json_object=False,
    )
    with httpx.Client(transport=transport) as client:
        gc = GroqChatClient(settings, http_client=client)
        res = gc.complete([{"role": "user", "content": "hi"}])
    assert res.error is None
    assert state["n"] == 3


def test_missing_api_key_short_circuits():
    settings = GroqSettings(
        api_key="",
        base_url="https://api.groq.com/openai/v1",
        model="m",
        timeout_seconds=5.0,
        temperature=0.0,
        max_retries=0,
        max_free_text_chars=2000,
        max_candidate_name_chars=96,
        use_json_object=False,
    )
    transport = httpx.MockTransport(lambda r: httpx.Response(500))
    with httpx.Client(transport=transport) as client:
        gc = GroqChatClient(settings, http_client=client)
        res = gc.complete([{"role": "user", "content": "x"}])
    assert res.parsed is None
    assert res.error is not None
    assert "missing_api_key" in res.error
