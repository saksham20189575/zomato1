from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping


@dataclass(frozen=True, slots=True)
class Restaurant:
    """Canonical restaurant record (architecture §5)."""

    restaurant_id: str
    name: str
    city: str
    area: str | None
    cuisines: tuple[str, ...]
    aggregate_rating: float | None
    cost_for_two: float | None
    raw: Mapping[str, Any] = field(repr=False, hash=False, compare=False)

    def to_public_dict(self) -> dict[str, Any]:
        """Subset safe for API/prompts; numeric facts are catalog-sourced."""
        return {
            "restaurant_id": self.restaurant_id,
            "name": self.name,
            "city": self.city,
            "area": self.area,
            "cuisines": list(self.cuisines),
            "aggregate_rating": self.aggregate_rating,
            "cost_for_two": self.cost_for_two,
        }


@dataclass(frozen=True, slots=True)
class IngestionMetrics:
    dataset_id: str
    revision: str | None
    split: str
    rows_read: int
    rows_kept: int
    rows_dropped: int
    warnings: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True, slots=True)
class UserPreferences:
    """
    User constraints for filtering (implementation plan Phase 2; architecture §5).

    ``location``: empty string disables the location hard filter (match all).
    ``budget_band``: ``any`` | ``low`` | ``medium`` | ``high`` (case-insensitive).
    ``cuisines``: empty tuple means any cuisine (no cuisine hard filter).
    ``top_k``: desired final recommendation count (Phase 4); Phase 2 uses ``FilterEngineConfig.candidate_cap``.
    """

    location: str = ""
    budget_band: str = "any"
    cuisines: tuple[str, ...] = ()
    min_rating: float = 0.0
    free_text: str | None = None
    top_k: int = 10


@dataclass(frozen=True, slots=True)
class CandidateSet:
    """Restaurants after hard filters, optional heuristic sort, and cap (architecture §4.3)."""

    restaurants: tuple[Restaurant, ...]
    total_after_hard_filters: int
    capped_to: int | None


@dataclass(frozen=True, slots=True)
class RecommendationItem:
    """One grounded row returned to clients (catalog facts + LLM explanation)."""

    restaurant_id: str
    rank: int
    name: str
    city: str
    area: str | None
    cuisines: tuple[str, ...]
    aggregate_rating: float | None
    cost_for_two: float | None
    explanation: str
    backfilled: bool = False
