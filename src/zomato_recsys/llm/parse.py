"""Strict JSON parse for Groq ranking responses (architecture §4.5)."""

from __future__ import annotations

import json
from typing import Any

from zomato_recsys.llm.types import ParsedRanking, RankedPick


def strip_json_fence(text: str) -> str:
    """Remove optional ``` / ```json wrappers from model output."""
    s = text.strip()
    if not s.startswith("```"):
        return s
    lines = s.splitlines()
    if not lines:
        return s
    if lines[0].startswith("```"):
        lines = lines[1:]
    if lines and lines[-1].strip() == "```":
        lines = lines[:-1]
    return "\n".join(lines).strip()


def parse_ranking_json(text: str) -> ParsedRanking:
    """
    Parse assistant JSON into ``ParsedRanking``.

    Expected shape::

        {
          "summary": "optional string",
          "rankings": [
            {"restaurant_id": "...", "rank": 1, "explanation": "..."}
          ]
        }

    Raises ``ValueError`` with a short reason on invalid payloads.
    """
    raw = strip_json_fence(text)
    try:
        data: Any = json.loads(raw)
    except json.JSONDecodeError as e:
        raise ValueError(f"invalid_json: {e}") from e
    if not isinstance(data, dict):
        raise ValueError("root_must_be_object")
    rankings = data.get("rankings")
    if not isinstance(rankings, list):
        raise ValueError("missing_or_invalid_rankings_array")
    picks: list[RankedPick] = []
    for i, item in enumerate(rankings):
        if not isinstance(item, dict):
            raise ValueError(f"rankings[{i}]_not_object")
        rid = item.get("restaurant_id")
        rank = item.get("rank")
        expl = item.get("explanation")
        if not isinstance(rid, str) or not rid.strip():
            raise ValueError(f"rankings[{i}]_bad_restaurant_id")
        if not isinstance(rank, int) or rank < 1:
            raise ValueError(f"rankings[{i}]_bad_rank")
        if not isinstance(expl, str):
            raise ValueError(f"rankings[{i}]_bad_explanation")
        picks.append(RankedPick(restaurant_id=rid.strip(), rank=rank, explanation=expl.strip()))
    summary = data.get("summary")
    if summary is None:
        summary_out: str | None = None
    elif isinstance(summary, str):
        summary_out = summary.strip() or None
    else:
        raise ValueError("summary_must_be_string_or_null")
    ordered = tuple(sorted(picks, key=lambda p: (p.rank, p.restaurant_id)))
    return ParsedRanking(summary=summary_out, picks=ordered)
