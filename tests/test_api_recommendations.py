from __future__ import annotations

from zomato_recsys.catalog import InMemoryCatalog
from zomato_recsys.models import IngestionMetrics, Restaurant
from zomato_recsys.llm.types import LLMResult, ParsedRanking, RankedPick


def _restaurant(
    rid: str,
    name: str,
    *,
    city: str = "Bangalore",
    area: str | None = "Indiranagar",
    cost_for_two: float = 800.0,
) -> Restaurant:
    return Restaurant(
        restaurant_id=rid,
        name=name,
        city=city,
        area=area,
        cuisines=("North Indian",),
        aggregate_rating=4.2,
        cost_for_two=cost_for_two,
        raw={},
    )


def test_health_endpoint(monkeypatch) -> None:
    from fastapi.testclient import TestClient

    import zomato_recsys.api.app as app_mod

    metrics = IngestionMetrics(
        dataset_id="test",
        revision=None,
        split="train",
        rows_read=2,
        rows_kept=2,
        rows_dropped=0,
    )
    catalog = InMemoryCatalog([_restaurant("rec-test-1", "One"), _restaurant("rec-test-2", "Two")])

    def _fake_ingestion(*_a, **_k):
        return catalog, metrics

    monkeypatch.setattr(app_mod, "run_ingestion", _fake_ingestion)

    from zomato_recsys.api.app import app

    with TestClient(app) as client:
        r = client.get("/health")
        assert r.status_code == 200
        assert r.json() == {"status": "ok"}


def test_post_recommendations_mocked_llm(monkeypatch) -> None:
    from fastapi.testclient import TestClient

    import zomato_recsys.api.app as app_mod

    metrics = IngestionMetrics(
        dataset_id="test",
        revision=None,
        split="train",
        rows_read=2,
        rows_kept=2,
        rows_dropped=0,
    )
    catalog = InMemoryCatalog([_restaurant("rec-test-1", "One"), _restaurant("rec-test-2", "Two")])

    monkeypatch.setattr(app_mod, "run_ingestion", lambda *_a, **_k: (catalog, metrics))

    parsed = ParsedRanking(
        summary="Great picks.",
        picks=(
            RankedPick(restaurant_id="rec-test-1", rank=1, explanation="Matches cuisine."),
            RankedPick(restaurant_id="rec-test-2", rank=2, explanation="Backup."),
        ),
    )

    class _FakeGroq:
        def __init__(self, *_a, **_k) -> None:
            pass

        def __enter__(self) -> _FakeGroq:
            return self

        def __exit__(self, *_a) -> None:
            return None

        def complete(self, messages: list[dict[str, str]]) -> LLMResult:  # noqa: ARG002
            return LLMResult(
                raw_content="{}",
                latency_ms=2.0,
                model="fake",
                parsed=parsed,
                error=None,
                http_status=200,
            )

    monkeypatch.setattr("zomato_recsys.recommendation.GroqChatClient", _FakeGroq)

    from zomato_recsys.api.app import app

    with TestClient(app) as client:
        r = client.post(
            "/recommendations",
            json={
                "location": "",
                "budget_band": "any",
                "cuisines": [],
                "min_rating": 0,
                "top_k": 2,
                "debug": False,
            },
        )
    assert r.status_code == 200
    data = r.json()
    assert data["ok"] is True
    assert data["empty"] is False
    assert len(data["items"]) == 2
    assert data["items"][0]["restaurant_id"] == "rec-test-1"
    assert data["summary"] == "Great picks."


def test_post_recommendations_no_candidates(monkeypatch) -> None:
    from fastapi.testclient import TestClient

    import zomato_recsys.api.app as app_mod

    metrics = IngestionMetrics(
        dataset_id="test",
        revision=None,
        split="train",
        rows_read=1,
        rows_kept=1,
        rows_dropped=0,
    )
    catalog = InMemoryCatalog([_restaurant("x", "Lonely")])

    monkeypatch.setattr(app_mod, "run_ingestion", lambda *_a, **_k: (catalog, metrics))

    class _FakeGroq:
        def __init__(self, *_a, **_k) -> None:
            pass

        def __enter__(self) -> _FakeGroq:
            return self

        def __exit__(self, *_a) -> None:
            return None

        def complete(self, messages: list[dict[str, str]]) -> LLMResult:  # noqa: ARG002
            raise AssertionError("LLM must not be called when there are zero candidates")

    monkeypatch.setattr("zomato_recsys.recommendation.GroqChatClient", _FakeGroq)

    from zomato_recsys.api.app import app

    with TestClient(app) as client:
        r = client.post(
            "/recommendations",
            json={
                "location": "___NO_MATCH_LOCATION___",
                "budget_band": "any",
                "cuisines": [],
                "min_rating": 0,
                "top_k": 5,
            },
        )
    assert r.status_code == 200
    data = r.json()
    assert data["ok"] is True
    assert data["empty"] is True
    assert data["error_code"] == "NO_CANDIDATES"


def test_get_locations_endpoint(monkeypatch) -> None:
    from fastapi.testclient import TestClient

    import zomato_recsys.api.app as app_mod

    metrics = IngestionMetrics(
        dataset_id="test",
        revision=None,
        split="train",
        rows_read=3,
        rows_kept=3,
        rows_dropped=0,
    )
    catalog = InMemoryCatalog(
        [
            _restaurant("1", "One", area="Koramangala", city="Bangalore"),
            _restaurant("2", "Two", area="Indiranagar", city="Bangalore"),
            _restaurant("3", "Three", area=None, city="Mysore"),
        ]
    )
    monkeypatch.setattr(app_mod, "run_ingestion", lambda *_a, **_k: (catalog, metrics))

    from zomato_recsys.api.app import app

    with TestClient(app) as client:
        r = client.get("/locations")
    assert r.status_code == 200
    data = r.json()
    assert data["truncated"] is False
    assert data["total_distinct"] == 4
    assert data["options"] == ["Bangalore", "Indiranagar", "Koramangala", "Mysore"]
