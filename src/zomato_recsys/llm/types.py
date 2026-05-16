"""LLM types for ranking output (Phase 3; feeds Phase 4 validator)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RankedPick:
    """One model pick aligned to a catalog ``restaurant_id``."""

    restaurant_id: str
    rank: int
    explanation: str


@dataclass(frozen=True, slots=True)
class ParsedRanking:
    """Structured assistant JSON after successful parse."""

    summary: str | None
    picks: tuple[RankedPick, ...]


@dataclass(frozen=True, slots=True)
class LLMResult:
    """Outcome of a single chat completion call."""

    raw_content: str
    latency_ms: float
    model: str
    parsed: ParsedRanking | None
    error: str | None
    http_status: int | None = None
