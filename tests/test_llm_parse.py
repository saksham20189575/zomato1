from __future__ import annotations

import json
from pathlib import Path

import pytest

from zomato_recsys.llm.parse import parse_ranking_json, strip_json_fence
from zomato_recsys.models import Restaurant


def test_strip_json_fence():
    raw = '```json\n{"rankings":[], "summary": null}\n```'
    s = strip_json_fence(raw)
    assert json.loads(s) == {"rankings": [], "summary": None}


def test_parse_fixture_file():
    p = Path(__file__).resolve().parent / "fixtures" / "llm_ranking_valid.json"
    text = p.read_text(encoding="utf-8")
    pr = parse_ranking_json(text)
    assert pr.summary == "Great North Indian picks."
    assert len(pr.picks) == 2
    assert pr.picks[0].restaurant_id == "rec-test-1"
    assert pr.picks[0].rank == 1


def test_parse_invalid_json_raises():
    with pytest.raises(ValueError, match="invalid_json"):
        parse_ranking_json("not json")


def test_parse_join_dry_run_to_catalog():
    """Phase 3 exit: fixture IDs can be joined to synthetic catalog rows."""
    p = Path(__file__).resolve().parent / "fixtures" / "llm_ranking_valid.json"
    pr = parse_ranking_json(p.read_text(encoding="utf-8"))
    catalog = {
        "rec-test-1": Restaurant(
            restaurant_id="rec-test-1",
            name="A",
            city="Bangalore",
            area=None,
            cuisines=("north indian",),
            aggregate_rating=4.2,
            cost_for_two=500.0,
            raw={},
        ),
        "rec-test-2": Restaurant(
            restaurant_id="rec-test-2",
            name="B",
            city="Bangalore",
            area=None,
            cuisines=("north indian",),
            aggregate_rating=4.0,
            cost_for_two=550.0,
            raw={},
        ),
    }
    for pick in pr.picks:
        assert pick.restaurant_id in catalog
