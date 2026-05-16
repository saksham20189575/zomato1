from __future__ import annotations

from collections.abc import Iterator, Mapping
from typing import Any

from zomato_recsys.models import Restaurant


class InMemoryCatalog:
    """Read-only catalog over a snapshot list (architecture §4.2)."""

    __slots__ = ("_by_id", "_restaurants")

    def __init__(self, restaurants: list[Restaurant]) -> None:
        self._restaurants: tuple[Restaurant, ...] = tuple(restaurants)
        self._by_id: dict[str, Restaurant] = {r.restaurant_id: r for r in self._restaurants}
        if len(self._by_id) != len(self._restaurants):
            raise ValueError("Duplicate restaurant_id values in catalog snapshot.")

    def get_restaurant_by_id(self, restaurant_id: str) -> Restaurant | None:
        return self._by_id.get(restaurant_id)

    def stream_all(self) -> Iterator[Restaurant]:
        yield from self._restaurants

    def __len__(self) -> int:
        return len(self._restaurants)


def location_needle_options(
    catalog: InMemoryCatalog,
    *,
    limit: int | None = None,
) -> tuple[list[str], int, bool]:
    """
    Distinct location needles matching the filter (non-empty ``area`` then ``city``, each once).

    Returns ``(sorted_labels, total_distinct, truncated)``. If ``limit`` is set, ``labels`` is capped
    and ``truncated`` is True when any labels were dropped.
    """
    seen: set[str] = set()
    labels: list[str] = []
    for r in catalog.stream_all():
        for raw in (r.area, r.city):
            s = (raw or "").strip()
            if not s:
                continue
            key = s.casefold()
            if key in seen:
                continue
            seen.add(key)
            labels.append(s)
    total = len(labels)
    labels.sort(key=lambda x: x.casefold())
    truncated = False
    if limit is not None and len(labels) > limit:
        labels = labels[:limit]
        truncated = True
    return labels, total, truncated


def cuisine_label_options(
    catalog: InMemoryCatalog,
    *,
    limit: int | None = None,
) -> tuple[list[str], int, bool]:
    """Distinct cuisine tokens from the catalog (sorted, optional cap)."""
    seen: set[str] = set()
    labels: list[str] = []
    for r in catalog.stream_all():
        for raw in r.cuisines:
            s = str(raw).strip()
            if not s:
                continue
            key = s.casefold()
            if key in seen:
                continue
            seen.add(key)
            labels.append(s)
    total = len(labels)
    labels.sort(key=lambda x: x.casefold())
    truncated = False
    if limit is not None and len(labels) > limit:
        labels = labels[:limit]
        truncated = True
    return labels, total, truncated
