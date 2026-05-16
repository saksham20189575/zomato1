"""
Recommendation orchestrator + merge (implementation plan Phase 4; architecture §6, §4.6).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any, Protocol

from zomato_recsys.catalog import InMemoryCatalog
from zomato_recsys.filters.config import FilterEngineConfig
from zomato_recsys.filters.engine import filter_candidates
from zomato_recsys.llm.config import GroqSettings
from zomato_recsys.llm.groq_adapter import GroqChatClient
from zomato_recsys.llm.prompt import build_recommendation_messages
from zomato_recsys.llm.types import LLMResult, ParsedRanking
from zomato_recsys.models import RecommendationItem, Restaurant, UserPreferences

BACKFILL_EXPLANATION = (
    "Included from your filtered shortlist after ranked picks (deterministic catalog order); "
    "no additional AI text for this slot."
)


class _RankingLLMClient(Protocol):
    """Swappable client for tests (``complete`` + context manager optional for Groq)."""

    def __enter__(self) -> object: ...
    def __exit__(self, *args: object) -> None: ...
    def complete(self, messages: list[dict[str, str]]) -> LLMResult: ...


def _item_from_restaurant(
    r: Restaurant,
    *,
    rank: int,
    explanation: str,
    backfilled: bool,
) -> RecommendationItem:
    return RecommendationItem(
        restaurant_id=r.restaurant_id,
        rank=rank,
        name=r.name,
        city=r.city,
        area=r.area,
        cuisines=r.cuisines,
        aggregate_rating=r.aggregate_rating,
        cost_for_two=r.cost_for_two,
        explanation=explanation,
        backfilled=backfilled,
    )


def merge_rankings(
    candidates: tuple[Restaurant, ...],
    parsed: ParsedRanking,
    *,
    top_k: int,
) -> tuple[tuple[RecommendationItem, ...], int]:
    """
    Join LLM picks to catalog rows; drop unknown ids; optional deterministic backfill.

    Returns ``(items, unknown_id_drop_count)``.
    """
    by_id = {r.restaurant_id: r for r in candidates}
    merged: list[RecommendationItem] = []
    seen: set[str] = set()
    drops = 0

    picks_ordered = sorted(parsed.picks, key=lambda p: (p.rank, p.restaurant_id))
    for pick in picks_ordered:
        r = by_id.get(pick.restaurant_id)
        if r is None:
            drops += 1
            continue
        if pick.restaurant_id in seen:
            continue
        seen.add(pick.restaurant_id)
        merged.append(
            _item_from_restaurant(
                r,
                rank=len(merged) + 1,
                explanation=pick.explanation,
                backfilled=False,
            )
        )
        if len(merged) >= top_k:
            return _rerank_sequential(merged), drops

    for r in candidates:
        if len(merged) >= top_k:
            break
        if r.restaurant_id in seen:
            continue
        seen.add(r.restaurant_id)
        merged.append(
            _item_from_restaurant(
                r,
                rank=len(merged) + 1,
                explanation=BACKFILL_EXPLANATION,
                backfilled=True,
            )
        )
    return _rerank_sequential(merged), drops


def _rerank_sequential(items: list[RecommendationItem]) -> tuple[RecommendationItem, ...]:
    out: list[RecommendationItem] = []
    for i, it in enumerate(items, start=1):
        out.append(replace(it, rank=i))
    return tuple(out)


@dataclass(frozen=True, slots=True)
class RecommendationOutcome:
    """Structured result for HTTP layer mapping."""

    status_code: int
    error_code: str | None
    message: str | None
    summary: str | None
    items: tuple[RecommendationItem, ...]
    llm_called: bool
    debug: dict[str, Any] | None


def run_recommendation(
    *,
    catalog: InMemoryCatalog,
    filter_cfg: FilterEngineConfig,
    groq_settings: GroqSettings,
    preferences: UserPreferences,
    llm: _RankingLLMClient | None = None,
    include_debug: bool = False,
) -> RecommendationOutcome:
    """
    Full pipeline: filter → Groq → merge grounded items.

    If ``llm`` is None, a short-lived ``GroqChatClient`` is used.
    """
    rows = list(catalog.stream_all())
    cs = filter_candidates(preferences, rows, engine_config=filter_cfg)

    base_debug: dict[str, Any] = {
        "catalog_size": len(catalog),
        "total_after_hard_filters": cs.total_after_hard_filters,
        "capped_to": cs.capped_to,
    }

    if not cs.restaurants:
        dbg = dict(base_debug) if include_debug else None
        return RecommendationOutcome(
            status_code=200,
            error_code="NO_CANDIDATES",
            message="No restaurants matched your filters. Try a wider location, lower minimum rating, or fewer cuisine filters.",
            summary=None,
            items=(),
            llm_called=False,
            debug=dbg,
        )

    top_k = max(1, min(int(preferences.top_k), 50))
    prefs_for_llm = replace(preferences, top_k=min(top_k, len(cs.restaurants)))

    msgs = build_recommendation_messages(
        prefs_for_llm,
        cs,
        max_free_text_chars=groq_settings.max_free_text_chars,
        max_candidate_name_chars=groq_settings.max_candidate_name_chars,
    )

    client = llm or GroqChatClient(groq_settings)
    close_client = llm is None
    try:
        if close_client:
            with client as c:
                result = c.complete(msgs)
        else:
            result = client.complete(msgs)
    except Exception as e:  # pragma: no cover - defensive
        dbg = {**base_debug, "exception": str(e)} if include_debug else None
        return RecommendationOutcome(
            status_code=502,
            error_code="LLM_EXCEPTION",
            message="The recommendation service hit an unexpected error calling the model.",
            summary=None,
            items=(),
            llm_called=True,
            debug=dbg,
        )

    assert isinstance(result, LLMResult)
    dbg = dict(base_debug)
    dbg["llm_latency_ms"] = result.latency_ms
    dbg["llm_http_status"] = result.http_status
    dbg["llm_model"] = result.model
    if include_debug:
        dbg["llm_error"] = result.error

    if result.error or result.parsed is None:
        return RecommendationOutcome(
            status_code=502,
            error_code="LLM_FAILURE",
            message=result.error or "Model output could not be parsed as JSON.",
            summary=None,
            items=(),
            llm_called=True,
            debug=dbg if include_debug else None,
        )

    items, drops = merge_rankings(cs.restaurants, result.parsed, top_k=top_k)
    dbg["validation_drops"] = drops
    summary = result.parsed.summary

    return RecommendationOutcome(
        status_code=200,
        error_code=None,
        message=None,
        summary=summary,
        items=items,
        llm_called=True,
        debug=dbg if include_debug else None,
    )
