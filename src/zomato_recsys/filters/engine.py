"""
Deterministic filter engine (implementation plan Phase 2; architecture §4.3).

Null rating policy:
- If ``preferences.min_rating > 0``, restaurants with ``aggregate_rating is None`` are excluded.
- If ``preferences.min_rating <= 0``, null ratings pass the rating filter.

Location:
- Empty ``preferences.location`` disables the location hard filter.
- Otherwise case-insensitive substring / containment between user text and ``city`` / ``area``.

Budget (``[budget] policy = "fixed_bands"`` in ``config/app.toml``):
- ``low``: ``0 <= cost <= low_max``
- ``medium``: ``low_max < cost <= medium_max``
- ``high``: ``cost > medium_max``
- Null ``cost_for_two`` fails the budget filter when a non-``any`` band is selected.
"""

from __future__ import annotations

from typing import Sequence

from zomato_recsys.filters.config import FilterEngineConfig
from zomato_recsys.models import CandidateSet, Restaurant, UserPreferences


def _norm_band(band: str) -> str:
    return band.strip().casefold()


def location_matches(restaurant: Restaurant, needle: str) -> bool:
    n = needle.strip().casefold()
    if not n:
        return True
    city = restaurant.city.strip().casefold()
    area = (restaurant.area or "").strip().casefold()
    hay = f"{city} {area}".strip()
    if n in city or n in area:
        return True
    if city and city in n:
        return True
    if area and area in n:
        return True
    return n in hay


def _cuisine_overlap(user_cuisines: tuple[str, ...], restaurant_cuisines: tuple[str, ...]) -> int:
    if not user_cuisines:
        return 0
    want = {c.strip().casefold() for c in user_cuisines if c.strip()}
    have = {c.strip().casefold() for c in restaurant_cuisines if c and str(c).strip()}
    return len(want & have)


def _passes_cuisine_filter(prefs: UserPreferences, r: Restaurant) -> bool:
    if not prefs.cuisines:
        return True
    return _cuisine_overlap(prefs.cuisines, r.cuisines) > 0


def _passes_rating_filter(prefs: UserPreferences, r: Restaurant) -> bool:
    if prefs.min_rating <= 0:
        return True
    if r.aggregate_rating is None:
        return False
    return r.aggregate_rating >= prefs.min_rating


def _passes_budget_filter(prefs: UserPreferences, cfg: FilterEngineConfig, r: Restaurant) -> bool:
    band = _norm_band(prefs.budget_band)
    if band in {"", "any"}:
        return True
    if cfg.budget.policy != "fixed_bands":
        return True
    low_max = cfg.budget.low_max
    medium_max = cfg.budget.medium_max
    if low_max is None or medium_max is None:
        return True
    if r.cost_for_two is None:
        return False
    c = float(r.cost_for_two)
    if band == "low":
        return 0.0 <= c <= float(low_max)
    if band == "medium":
        return float(low_max) < c <= float(medium_max)
    if band == "high":
        return c > float(medium_max)
    raise ValueError(f"Unknown budget_band: {prefs.budget_band!r} (expected any|low|medium|high).")


def _band_midpoint(prefs: UserPreferences, cfg: FilterEngineConfig) -> float | None:
    band = _norm_band(prefs.budget_band)
    if band in {"", "any"} or cfg.budget.policy != "fixed_bands":
        return None
    low_max = cfg.budget.low_max
    medium_max = cfg.budget.medium_max
    if low_max is None or medium_max is None:
        return None
    if band == "low":
        return float(low_max) / 2.0
    if band == "medium":
        return (float(low_max) + float(medium_max)) / 2.0
    if band == "high":
        return float(medium_max) + 500.0
    return None


def _sort_key(prefs: UserPreferences, cfg: FilterEngineConfig, r: Restaurant) -> tuple[float, float, float, str]:
    overlap = float(_cuisine_overlap(prefs.cuisines, r.cuisines))
    rating = float(r.aggregate_rating) if r.aggregate_rating is not None else -1.0
    mid = _band_midpoint(prefs, cfg)
    if mid is None or r.cost_for_two is None:
        dist = 1.0e12
    else:
        dist = abs(float(r.cost_for_two) - float(mid))
    return (-overlap, -rating, dist, r.restaurant_id)


def filter_candidates(
    preferences: UserPreferences,
    restaurants: Sequence[Restaurant],
    *,
    engine_config: FilterEngineConfig,
) -> CandidateSet:
    """
    Apply hard filters, sort by heuristic, then cap to ``engine_config.candidate_cap``.

    Deterministic: ``restaurant_id`` is the final tie-breaker (ascending).
    """
    kept: list[Restaurant] = []
    for r in restaurants:
        if not location_matches(r, preferences.location):
            continue
        if not _passes_rating_filter(preferences, r):
            continue
        if not _passes_cuisine_filter(preferences, r):
            continue
        if not _passes_budget_filter(preferences, engine_config, r):
            continue
        kept.append(r)

    total = len(kept)
    cap = engine_config.candidate_cap
    if total == 0:
        return CandidateSet(restaurants=(), total_after_hard_filters=0, capped_to=None)

    ordered = sorted(kept, key=lambda rr: _sort_key(preferences, engine_config, rr))
    capped_applied = total > cap
    final = ordered[:cap] if capped_applied else ordered
    capped_to = cap if capped_applied else None
    return CandidateSet(
        restaurants=tuple(final),
        total_after_hard_filters=total,
        capped_to=capped_to,
    )
