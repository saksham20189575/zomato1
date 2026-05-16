from __future__ import annotations

import pytest

from zomato_recsys.filters.config import BudgetConfig, FilterEngineConfig, load_filter_engine_config
from zomato_recsys.filters.engine import filter_candidates, location_matches
from zomato_recsys.models import Restaurant, UserPreferences


def _r(
    *,
    rid: str,
    name: str = "N",
    city: str = "Bangalore",
    area: str | None = "Indiranagar",
    cuisines: tuple[str, ...] = ("north indian",),
    rating: float | None = 4.0,
    cost: float | None = 800.0,
) -> Restaurant:
    return Restaurant(
        restaurant_id=rid,
        name=name,
        city=city,
        area=area,
        cuisines=cuisines,
        aggregate_rating=rating,
        cost_for_two=cost,
        raw={},
    )


def test_location_empty_matches_all():
    assert location_matches(_r(rid="a", city="X"), "") is True


def test_location_substring_city():
    assert location_matches(_r(rid="a", city="Bangalore"), "bang") is True


def test_location_substring_area():
    assert location_matches(_r(rid="a", city="Bangalore", area="Banashankari"), "banash") is True


def test_location_city_contained_in_user_query():
    assert location_matches(_r(rid="a", city="Delhi"), "New Delhi central") is True


def test_location_unknown_no_match():
    assert location_matches(_r(rid="a", city="Bangalore"), "chennai") is False


def test_min_rating_excludes_null_when_positive():
    cfg = FilterEngineConfig(candidate_cap=10, budget=BudgetConfig(policy="unconfigured"))
    prefs = UserPreferences(min_rating=3.5, location="", budget_band="any")
    rows = [_r(rid="1", rating=None, cost=500.0), _r(rid="2", rating=4.0, cost=500.0)]
    cs = filter_candidates(prefs, rows, engine_config=cfg)
    assert [x.restaurant_id for x in cs.restaurants] == ["2"]


def test_min_rating_zero_allows_null():
    cfg = FilterEngineConfig(candidate_cap=10, budget=BudgetConfig(policy="unconfigured"))
    prefs = UserPreferences(min_rating=0.0, location="", budget_band="any")
    rows = [_r(rid="1", rating=None, cost=500.0)]
    cs = filter_candidates(prefs, rows, engine_config=cfg)
    assert len(cs.restaurants) == 1


def test_cuisine_any_of():
    cfg = FilterEngineConfig(candidate_cap=10, budget=BudgetConfig(policy="unconfigured"))
    prefs = UserPreferences(cuisines=("chinese", "italian"), location="", budget_band="any")
    rows = [
        _r(rid="1", cuisines=("mexican",)),
        _r(rid="2", cuisines=("north indian", "chinese")),
    ]
    cs = filter_candidates(prefs, rows, engine_config=cfg)
    assert [x.restaurant_id for x in cs.restaurants] == ["2"]


def test_cuisine_casefold_matches_user_titlecase():
    """UI/API often send Title Case; dataset tokens may be lower case."""
    cfg = FilterEngineConfig(candidate_cap=10, budget=BudgetConfig(policy="unconfigured"))
    prefs = UserPreferences(cuisines=("North Indian",), location="", budget_band="any")
    rows = [_r(rid="1", cuisines=("north indian", "chinese"))]
    cs = filter_candidates(prefs, rows, engine_config=cfg)
    assert [x.restaurant_id for x in cs.restaurants] == ["1"]
    cfg = FilterEngineConfig(candidate_cap=10, budget=BudgetConfig(policy="unconfigured"))
    prefs = UserPreferences(cuisines=(), location="", budget_band="any")
    rows = [_r(rid="1", cuisines=("mexican",))]
    cs = filter_candidates(prefs, rows, engine_config=cfg)
    assert len(cs.restaurants) == 1


@pytest.mark.parametrize(
    ("cost", "band", "expected"),
    [
        (400.0, "low", True),
        (600.0, "low", True),
        (601.0, "low", False),
        (600.0, "medium", False),
        (601.0, "medium", True),
        (1200.0, "medium", True),
        (1200.1, "medium", False),
        (1200.1, "high", True),
    ],
)
def test_budget_fixed_bands(cost: float, band: str, expected: bool):
    cfg = FilterEngineConfig(
        candidate_cap=10,
        budget=BudgetConfig(policy="fixed_bands", low_max=600.0, medium_max=1200.0),
    )
    prefs = UserPreferences(budget_band=band, location="", cuisines=())
    rows = [_r(rid="1", cost=cost)]
    cs = filter_candidates(prefs, rows, engine_config=cfg)
    assert (len(cs.restaurants) == 1) is expected


def test_budget_null_cost_fails_when_band_set():
    cfg = FilterEngineConfig(
        candidate_cap=10,
        budget=BudgetConfig(policy="fixed_bands", low_max=600.0, medium_max=1200.0),
    )
    prefs = UserPreferences(budget_band="low", location="", cuisines=())
    rows = [_r(rid="1", cost=None)]
    cs = filter_candidates(prefs, rows, engine_config=cfg)
    assert cs.restaurants == ()


def test_budget_unconfigured_skips_band_filter():
    cfg = FilterEngineConfig(candidate_cap=10, budget=BudgetConfig(policy="unconfigured"))
    prefs = UserPreferences(budget_band="medium", location="", cuisines=())
    rows = [_r(rid="1", cost=99999.0)]
    cs = filter_candidates(prefs, rows, engine_config=cfg)
    assert len(cs.restaurants) == 1


def test_candidate_cap_and_metadata():
    cfg = FilterEngineConfig(
        candidate_cap=2,
        budget=BudgetConfig(policy="unconfigured"),
    )
    prefs = UserPreferences(location="", budget_band="any")
    rows = [
        _r(rid="z", rating=3.0),
        _r(rid="a", rating=5.0),
        _r(rid="m", rating=4.0),
    ]
    cs = filter_candidates(prefs, rows, engine_config=cfg)
    assert cs.total_after_hard_filters == 3
    assert cs.capped_to == 2
    assert len(cs.restaurants) == 2


def test_deterministic_ordering_same_inputs_twice():
    cfg = FilterEngineConfig(candidate_cap=10, budget=BudgetConfig(policy="unconfigured"))
    prefs = UserPreferences(location="", budget_band="any")
    rows = [_r(rid="b", rating=4.0), _r(rid="a", rating=4.0)]
    a = filter_candidates(prefs, rows, engine_config=cfg)
    b = filter_candidates(prefs, list(reversed(rows)), engine_config=cfg)
    assert [x.restaurant_id for x in a.restaurants] == [x.restaurant_id for x in b.restaurants]


def test_empty_candidate_set():
    cfg = FilterEngineConfig(candidate_cap=10, budget=BudgetConfig(policy="unconfigured"))
    prefs = UserPreferences(location="NoSuchPlace", budget_band="any")
    rows = [_r(rid="1")]
    cs = filter_candidates(prefs, rows, engine_config=cfg)
    assert cs.total_after_hard_filters == 0
    assert cs.restaurants == ()
    assert cs.capped_to is None


def test_unknown_budget_band_raises():
    cfg = FilterEngineConfig(
        candidate_cap=10,
        budget=BudgetConfig(policy="fixed_bands", low_max=600.0, medium_max=1200.0),
    )
    prefs = UserPreferences(budget_band="luxury", location="", cuisines=())
    rows = [_r(rid="1", cost=500.0)]
    with pytest.raises(ValueError):
        filter_candidates(prefs, rows, engine_config=cfg)


def test_load_filter_engine_config_from_app_toml():
    from zomato_recsys.bootstrap import find_repo_root, load_app_config

    root = find_repo_root()
    cfg = load_app_config(root / "config" / "app.toml")
    fcfg = load_filter_engine_config(cfg)
    assert fcfg.candidate_cap == 60
    assert fcfg.budget.policy == "fixed_bands"
