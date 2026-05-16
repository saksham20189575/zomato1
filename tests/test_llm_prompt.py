from __future__ import annotations

import json

from zomato_recsys.llm.prompt import build_recommendation_messages
from zomato_recsys.models import CandidateSet, Restaurant, UserPreferences


def _r(rid: str, name: str = "Short") -> Restaurant:
    return Restaurant(
        restaurant_id=rid,
        name=name,
        city="Bangalore",
        area="Koramangala",
        cuisines=("cafe",),
        aggregate_rating=4.1,
        cost_for_two=400.0,
        raw={},
    )


def test_prompt_contains_grounding_rules():
    prefs = UserPreferences(location="Bangalore", top_k=3)
    cs = CandidateSet(restaurants=(_r("rec-1"), _r("rec-2")), total_after_hard_filters=2, capped_to=None)
    msgs = build_recommendation_messages(prefs, cs, max_free_text_chars=2000, max_candidate_name_chars=80)
    assert msgs[0]["role"] == "system"
    assert "MUST only rank" in msgs[0]["content"]
    user = json.loads(msgs[1]["content"])
    assert user["preferences"]["location"] == "Bangalore"
    c0 = user["candidates"][0]
    assert "locality_label" in c0
    assert "neighborhood" in c0
    assert "metro" in c0
    assert c0["metro"] == "Bangalore"
    assert c0["locality_label"] == "Koramangala, Bangalore"
    ids = {c["restaurant_id"] for c in user["candidates"]}
    assert ids == {"rec-1", "rec-2"}


def test_free_text_truncated_and_collapsed():
    long = "a " * 5000
    prefs = UserPreferences(free_text="line1\nline2\t" + long, location="")
    cs = CandidateSet(restaurants=(_r("rec-1"),), total_after_hard_filters=1, capped_to=None)
    msgs = build_recommendation_messages(prefs, cs, max_free_text_chars=120, max_candidate_name_chars=80)
    user = json.loads(msgs[1]["content"])
    soft = user["preferences"]["soft_preferences"]
    assert soft is not None
    assert "\n" not in soft
    assert len(soft) <= 120


def test_candidate_name_truncated():
    long_name = "X" * 200
    cs = CandidateSet(
        restaurants=(_r("rec-1", name=long_name),),
        total_after_hard_filters=1,
        capped_to=None,
    )
    prefs = UserPreferences()
    msgs = build_recommendation_messages(prefs, cs, max_free_text_chars=2000, max_candidate_name_chars=20)
    user = json.loads(msgs[1]["content"])
    assert len(user["candidates"][0]["name"]) <= 20
