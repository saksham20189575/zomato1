from __future__ import annotations

import hashlib
import json
from pathlib import Path
from types import MappingProxyType
from typing import Any, Mapping

from zomato_recsys.ingestion.normalize import (
    normalize_cuisines,
    normalize_metro_or_listed_city,
    parse_aggregate_rating,
    parse_cost_for_two,
    trim_str,
)
from zomato_recsys.models import Restaurant


def load_fields_map(path: Path) -> dict[str, str]:
    """Load `fields` from column_mapping.json (canonical_key -> hub_column)."""
    data = json.loads(path.read_text(encoding="utf-8"))
    fields = data.get("fields")
    if not isinstance(fields, dict) or not fields:
        raise ValueError(f"{path}: expected non-empty top-level 'fields' object.")
    out: dict[str, str] = {}
    for k, v in fields.items():
        if isinstance(k, str) and k.startswith("_"):
            continue
        if not isinstance(k, str) or not isinstance(v, str):
            raise ValueError(f"{path}: field keys and hub column names must be strings.")
        out[k] = v
    return out


def _get(row: Mapping[str, Any], hub_column: str) -> Any:
    if hub_column not in row:
        raise KeyError(f"Row missing expected column {hub_column!r}.")
    return row[hub_column]


def stable_fingerprint_parts(
    *,
    name: str,
    city: str,
    area: str | None,
    address: str,
    url: str,
) -> str:
    """Normalized identity tuple for hashing (architecture §4.1, docs/decisions.md)."""
    parts = (
        name.casefold(),
        city.casefold(),
        (area or "").casefold(),
        address.casefold(),
        url.strip(),
    )
    return "\x1f".join(parts)


def compute_restaurant_id(fingerprint: str) -> str:
    """Stable surrogate id from SHA-256 over UTF-8 fingerprint."""
    digest = hashlib.sha256(fingerprint.encode("utf-8")).hexdigest()
    return f"rec-{digest}"


def _canonical_city_and_area(row: Mapping[str, Any], fields: dict[str, str]) -> tuple[str, str | None]:
    city_raw = trim_str(_get(row, fields["city"]))
    city = normalize_metro_or_listed_city(city_raw) or "Unknown"
    area_raw = _get(row, fields["area"])
    area_s = trim_str(area_raw)
    area = area_s if area_s else None
    return city, area


def fingerprint_for_row(row: Mapping[str, Any], fields: dict[str, str], *, disambiguator: int = 0) -> str:
    """
    Fingerprint used for ``restaurant_id``.

    City falls back to ``Unknown`` when empty so ids stay stable and rows remain filterable.
    """
    name = trim_str(_get(row, fields["name"]))
    city, area = _canonical_city_and_area(row, fields)
    address = trim_str(_get(row, fields["address"])) if "address" in fields else ""
    url = trim_str(_get(row, fields["url"])) if "url" in fields else ""
    base = stable_fingerprint_parts(name=name, city=city, area=area, address=address, url=url)
    if disambiguator:
        return f"{base}\x1f{disambiguator}"
    return base


def build_restaurant(row: Mapping[str, Any], fields: dict[str, str], *, disambiguator: int = 0) -> Restaurant:
    """Map one HF row + fields map → Restaurant."""
    name = trim_str(_get(row, fields["name"]))
    city, area = _canonical_city_and_area(row, fields)

    cuisines = normalize_cuisines(_get(row, fields["cuisines"]))
    rating = parse_aggregate_rating(_get(row, fields["aggregate_rating"]))
    cost = parse_cost_for_two(_get(row, fields["cost_for_two"]))

    fp = fingerprint_for_row(row, fields, disambiguator=disambiguator)
    rid = compute_restaurant_id(fp)

    raw = MappingProxyType(dict(row))
    return Restaurant(
        restaurant_id=rid,
        name=name,
        city=city,
        area=area,
        cuisines=cuisines,
        aggregate_rating=rating,
        cost_for_two=cost,
        raw=raw,
    )
