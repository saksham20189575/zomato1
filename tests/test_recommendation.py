from __future__ import annotations

from pathlib import Path

from zomato_recsys.catalog import InMemoryCatalog
from zomato_recsys.filters.config import BudgetConfig, FilterEngineConfig
from zomato_recsys.llm.config import GroqSettings
from zomato_recsys.llm.parse import parse_ranking_json
from zomato_recsys.llm.types import LLMResult, ParsedRanking, RankedPick
from zomato_recsys.models import Restaurant, UserPreferences
from zomato_recsys.recommendation import merge_rankings, run_recommendation


def _r(
    rid: str,
    *,
    name: str = "R",
    city: str = "Bangalore",
    cuisines: tuple[str, ...] = ("North Indian",),
    rating: float | None = 4.0,
    cost: float | None = 500.0,
) -> Restaurant:
    return Restaurant(
        restaurant_id=rid,
        name=name,
        city=city,
        area="Test Area",
        cuisines=cuisines,
        aggregate_rating=rating,
        cost_for_two=cost,
        raw={},
    )


def test_merge_rankings_drops_unknown_and_backfills() -> None:
    cands = (_r("a"), _r("b"), _r("c"))
    parsed = ParsedRanking(
        summary="s",
        picks=(
            RankedPick(restaurant_id="ghost", rank=1, explanation="x"),
            RankedPick(restaurant_id="b", rank=2, explanation="for b"),
            RankedPick(restaurant_id="a", rank=3, explanation="for a"),
        ),
    )
    items, drops = merge_rankings(cands, parsed, top_k=3)
    assert drops == 1
    ids = [i.restaurant_id for i in items]
    assert ids[:2] == ["b", "a"]
    assert not items[0].backfilled
    assert not items[1].backfilled
    assert ids[2] == "c"
    assert items[2].backfilled


def test_run_recommendation_no_candidates_skips_llm() -> None:
    catalog = InMemoryCatalog([_r("only", city="Delhi")])
    fcfg = FilterEngineConfig(candidate_cap=10, budget=BudgetConfig(policy="unconfigured"))

    gs = GroqSettings(
        api_key="",
        base_url="https://example.invalid",
        model="m",
        timeout_seconds=1.0,
        temperature=0.0,
        max_retries=0,
        max_free_text_chars=2000,
        max_candidate_name_chars=96,
        use_json_object=True,
    )

    called = {"n": 0}

    class _Fake:
        def __enter__(self) -> _Fake:
            return self

        def __exit__(self, *a: object) -> None:
            return None

        def complete(self, messages: list[dict[str, str]]) -> LLMResult:  # noqa: ARG002
            called["n"] += 1
            return LLMResult(raw_content="", latency_ms=0.0, model="m", parsed=None, error="should_not_run")

    out = run_recommendation(
        catalog=catalog,
        filter_cfg=fcfg,
        groq_settings=gs,
        preferences=UserPreferences(location="ZZZ_NOWHERE_XXX", top_k=5),
        llm=_Fake(),
        include_debug=True,
    )
    assert out.error_code == "NO_CANDIDATES"
    assert out.llm_called is False
    assert called["n"] == 0
    assert out.debug is not None
    assert out.debug.get("catalog_size") == 1


def test_run_recommendation_with_fake_llm_fixture() -> None:
    raw = Path(__file__).parent.joinpath("fixtures", "llm_ranking_valid.json").read_text(encoding="utf-8")
    parsed = parse_ranking_json(raw)
    assert parsed is not None

    r1 = _r("rec-test-1", name="One")
    r2 = _r("rec-test-2", name="Two")
    r3 = _r("rec-test-3", name="Three")
    catalog = InMemoryCatalog([r1, r2, r3])
    fcfg = FilterEngineConfig(candidate_cap=10, budget=BudgetConfig(policy="unconfigured"))

    gs = GroqSettings(
        api_key="",
        base_url="https://example.invalid",
        model="fixture-model",
        timeout_seconds=1.0,
        temperature=0.0,
        max_retries=0,
        max_free_text_chars=2000,
        max_candidate_name_chars=96,
        use_json_object=True,
    )

    class _Fake:
        def __enter__(self) -> _Fake:
            return self

        def __exit__(self, *a: object) -> None:
            return None

        def complete(self, messages: list[dict[str, str]]) -> LLMResult:  # noqa: ARG002
            return LLMResult(
                raw_content=raw,
                latency_ms=12.3,
                model="fixture-model",
                parsed=parsed,
                error=None,
                http_status=200,
            )

    out = run_recommendation(
        catalog=catalog,
        filter_cfg=fcfg,
        groq_settings=gs,
        preferences=UserPreferences(top_k=3),
        llm=_Fake(),
    )
    assert out.error_code is None
    assert len(out.items) == 3
    assert [i.restaurant_id for i in out.items[:2]] == ["rec-test-1", "rec-test-2"]
    assert out.items[2].restaurant_id == "rec-test-3"
    assert out.items[2].backfilled is True
