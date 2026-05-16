from __future__ import annotations

from zomato_recsys.bootstrap import find_repo_root
from zomato_recsys.catalog import InMemoryCatalog, cuisine_label_options, location_needle_options
from zomato_recsys.ingestion.row_mapping import build_restaurant, load_fields_map
from zomato_recsys.models import Restaurant


def test_catalog_lookup():
    root = find_repo_root()
    fields = load_fields_map(root / "config" / "column_mapping.json")
    row = {
        "url": "u1",
        "address": "a1",
        "name": "Test Cafe",
        "online_order": "No",
        "book_table": "No",
        "rate": "3.0/5",
        "votes": 1,
        "phone": "",
        "location": "Indiranagar",
        "rest_type": "Cafe",
        "dish_liked": "",
        "cuisines": "Cafe",
        "approx_cost(for two people)": "400",
        "reviews_list": "[]",
        "menu_item": "[]",
        "listed_in(type)": "x",
        "listed_in(city)": "Bangalore",
    }
    r = build_restaurant(row, fields)
    cat = InMemoryCatalog([r])
    assert len(cat) == 1
    assert cat.get_restaurant_by_id(r.restaurant_id) == r
    assert cat.get_restaurant_by_id("missing") is None
    assert [x.name for x in cat.stream_all()] == ["Test Cafe"]


def test_location_needle_options_sorts_and_truncates() -> None:
    rows = [
        Restaurant("1", "N", "Zeta", "B", ("x",), None, None, {}),
        Restaurant("2", "N", "Zeta", "A", ("x",), None, None, {}),
        Restaurant("3", "N", "Alpha", None, ("x",), None, None, {}),
    ]
    cat = InMemoryCatalog(list(rows))
    opts, total, truncated = location_needle_options(cat, limit=2)
    assert total == 4
    assert truncated is True
    assert opts == ["A", "Alpha"]

    full, total2, trunc2 = location_needle_options(cat, limit=None)
    assert total2 == 4
    assert trunc2 is False
    assert full == ["A", "Alpha", "B", "Zeta"]


def test_cuisine_label_options_dedupes_and_sorts() -> None:
    rows = [
        Restaurant("1", "N", "City", None, ("North Indian", "Chinese"), None, None, {}),
        Restaurant("2", "N", "City", None, ("north indian",), None, None, {}),
    ]
    cat = InMemoryCatalog(list(rows))
    opts, total, truncated = cuisine_label_options(cat, limit=None)
    assert total == 2
    assert truncated is False
    assert opts == ["Chinese", "North Indian"]
