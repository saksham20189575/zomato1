from __future__ import annotations

import pytest

from zomato_recsys.ingestion.normalize import (
    normalize_cuisines,
    normalize_metro_or_listed_city,
    parse_aggregate_rating,
    parse_cost_for_two,
    trim_str,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("4.1/5", 4.1),
        ("4.5 / 5", 4.5),
        ("NEW", None),
        ("", None),
        ("-", None),
    ],
)
def test_parse_aggregate_rating(raw: str, expected: float | None) -> None:
    assert parse_aggregate_rating(raw) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("800", 800.0),
        ("₹1,200", 1200.0),
        ("", None),
        ("n/a", None),
    ],
)
def test_parse_cost_for_two(raw: str, expected: float | None) -> None:
    assert parse_cost_for_two(raw) == expected


def test_normalize_cuisines() -> None:
    assert normalize_cuisines("A, B ,c") == ("a", "b", "c")


def test_trim_str() -> None:
    assert trim_str(None) == ""
    assert trim_str("  x  ") == "x"


def test_normalize_metro_blr() -> None:
    assert normalize_metro_or_listed_city("BLR") == "Bangalore"
    assert normalize_metro_or_listed_city("  blr ") == "Bangalore"
    assert normalize_metro_or_listed_city("Bengaluru") == "Bangalore"
