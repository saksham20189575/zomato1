from __future__ import annotations

import json
import re
from typing import Any


_WS_RATE = re.compile(r"^(\d+(?:\.\d+)?)\s*/\s*5", re.IGNORECASE)
_NON_NUMERIC_RATE = re.compile(r"^(new|nan|-+|—+)$", re.IGNORECASE)


def trim_str(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def parse_aggregate_rating(raw: Any) -> float | None:
    """Parse HF `rate` strings like '4.1/5' into a float; unknown tokens -> None."""
    s = trim_str(raw)
    if not s:
        return None
    if _NON_NUMERIC_RATE.match(s):
        return None
    m = _WS_RATE.match(s)
    if m:
        return float(m.group(1))
    try:
        return float(s)
    except ValueError:
        return None


def parse_cost_for_two(raw: Any) -> float | None:
    """Parse `approx_cost(for two people)` which is often digits or currency-like text."""
    s = trim_str(raw)
    if not s:
        return None
    digits = re.sub(r"[^\d.]", "", s)
    if not digits:
        return None
    try:
        return float(digits)
    except ValueError:
        return None


def normalize_cuisines(raw: Any) -> tuple[str, ...]:
    """Split comma-separated cuisines; lowercase; drop empties (architecture: normalized tokens)."""
    s = trim_str(raw)
    if not s:
        return ()
    parts = [p.strip().lower() for p in s.split(",")]
    return tuple(p for p in parts if p)


# ``listed_in(city)`` sometimes uses abbreviations; expand for display + LLM context.
_METRO_ALIASES: dict[str, str] = {
    "blr": "Bangalore",
    "b'lore": "Bangalore",
    "blore": "Bangalore",
    "bengaluru": "Bangalore",
}


def normalize_metro_or_listed_city(raw: str) -> str:
    """
    Normalize Hugging Face ``listed_in(city)`` strings for canonical ``Restaurant.city``.

    Expands common abbreviations (e.g. BLR → Bangalore) so prompts and filters read naturally.
    """
    s = trim_str(raw)
    if not s:
        return ""
    key = re.sub(r"\s+", "", s.casefold())
    return _METRO_ALIASES.get(key, s)
