"""Golden-style tests: HF-shaped row dict → canonical Restaurant."""

from __future__ import annotations

from zomato_recsys.bootstrap import find_repo_root
from zomato_recsys.ingestion.row_mapping import (
    build_restaurant,
    compute_restaurant_id,
    fingerprint_for_row,
    load_fields_map,
)


SAMPLE_HF_ROW = {
    "url": "https://www.zomato.com/bangalore/jalsa-banashankari",
    "address": "942, 21st Main Road, 2nd Stage, Banashankari, Bangalore",
    "name": "Jalsa",
    "online_order": "Yes",
    "book_table": "Yes",
    "rate": "4.1/5",
    "votes": 775,
    "phone": "080 42297555",
    "location": "Banashankari",
    "rest_type": "Casual Dining",
    "dish_liked": "Pasta",
    "cuisines": "North Indian, Mughlai, Chinese",
    "approx_cost(for two people)": "800",
    "reviews_list": "[]",
    "menu_item": "[]",
    "listed_in(type)": "Buffet",
    "listed_in(city)": "Bangalore",
}


def test_build_restaurant_golden():
    root = find_repo_root()
    fields = load_fields_map(root / "config" / "column_mapping.json")
    r = build_restaurant(SAMPLE_HF_ROW, fields)
    assert r.name == "Jalsa"
    assert r.city == "Bangalore"
    assert r.area == "Banashankari"
    assert r.aggregate_rating == 4.1
    assert r.cost_for_two == 800.0
    assert r.cuisines == ("north indian", "mughlai", "chinese")
    fp = fingerprint_for_row(SAMPLE_HF_ROW, fields, disambiguator=0)
    assert r.restaurant_id == compute_restaurant_id(fp)


def test_restaurant_id_stable_across_runs():
    root = find_repo_root()
    fields = load_fields_map(root / "config" / "column_mapping.json")
    a = build_restaurant(SAMPLE_HF_ROW, fields)
    b = build_restaurant(SAMPLE_HF_ROW, fields)
    assert a.restaurant_id == b.restaurant_id


def test_disambiguator_changes_id():
    root = find_repo_root()
    fields = load_fields_map(root / "config" / "column_mapping.json")
    a = build_restaurant(SAMPLE_HF_ROW, fields, disambiguator=0)
    b = build_restaurant(SAMPLE_HF_ROW, fields, disambiguator=1)
    assert a.restaurant_id != b.restaurant_id


def test_empty_city_uses_unknown_for_id_and_record():
    root = find_repo_root()
    fields = load_fields_map(root / "config" / "column_mapping.json")
    row = dict(SAMPLE_HF_ROW)
    row["listed_in(city)"] = "   "
    r = build_restaurant(row, fields)
    assert r.city == "Unknown"
    fp0 = fingerprint_for_row(row, fields, disambiguator=0)
    assert r.restaurant_id == compute_restaurant_id(fp0)
