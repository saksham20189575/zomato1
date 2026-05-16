"""
Streamlit UI for zomato-recsys (production deploy on Streamlit Community Cloud).

Run locally: streamlit run streamlit_app.py
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import streamlit as st

from zomato_recsys.bootstrap import find_repo_root, load_app_config
from zomato_recsys.catalog import (
    InMemoryCatalog,
    cuisine_label_options,
    location_needle_options,
)
from zomato_recsys.filters import load_filter_engine_config
from zomato_recsys.ingestion.pipeline import run_ingestion
from zomato_recsys.llm.config import GroqSettings, load_groq_settings
from zomato_recsys.models import IngestionMetrics, UserPreferences
from zomato_recsys.recommendation import RecommendationOutcome, run_recommendation

_BUDGET_OPTIONS = ("any", "low", "medium", "high")
_SECRET_KEYS = ("GROQ_API_KEY", "GROQ_MODEL", "GROQ_BASE_URL", "LLM_API_KEY", "HF_TOKEN")


def _apply_secrets() -> None:
    """Map Streamlit Cloud secrets into os.environ for load_groq_settings()."""
    try:
        for key in _SECRET_KEYS:
            if key in st.secrets:
                os.environ[key] = str(st.secrets[key])
    except (FileNotFoundError, AttributeError):
        pass


def _ui_cfg(cfg: dict[str, Any]) -> dict[str, Any]:
    st_cfg = cfg.get("streamlit", {}) or {}
    api_cfg = cfg.get("api", {}) or {}
    merged = {**api_cfg, **st_cfg}
    return merged


@st.cache_resource(show_spinner="Loading restaurant catalog…")
def load_runtime() -> tuple[
    InMemoryCatalog,
    Any,
    GroqSettings,
    list[str],
    int,
    bool,
    list[str],
    int,
    bool,
    IngestionMetrics,
]:
    root = find_repo_root(Path(__file__).resolve())
    cfg_path = root / "config" / "app.toml"
    cfg = load_app_config(cfg_path)
    ui = _ui_cfg(cfg)

    ingest_max = ui.get("ingest_max_rows", 15_000)
    max_rows = int(ingest_max) if ingest_max is not None else None

    catalog, metrics = run_ingestion(root, offline=False, max_rows=max_rows)
    filter_cfg = load_filter_engine_config(cfg)
    groq_settings = load_groq_settings(root)

    loc_limit = int(ui.get("locations_max_options", 8000))
    locations, loc_total, loc_trunc = location_needle_options(catalog, limit=loc_limit)

    cuisine_limit = int(ui.get("cuisine_max_options", 500))
    cuisines, cuisine_total, cuisine_trunc = cuisine_label_options(catalog, limit=cuisine_limit)

    return (
        catalog,
        filter_cfg,
        groq_settings,
        locations,
        loc_total,
        loc_trunc,
        cuisines,
        cuisine_total,
        cuisine_trunc,
        metrics,
    )


def _render_item(item: Any) -> None:
    title = item.name
    if item.backfilled:
        title += " · *backfilled*"
    st.markdown(f"**{item.rank}. {title}**")
    rating = item.aggregate_rating if item.aggregate_rating is not None else "—"
    cost = item.cost_for_two if item.cost_for_two is not None else "—"
    area_part = f" · {item.area}" if item.area else ""
    cuisines = ", ".join(item.cuisines) if item.cuisines else "—"
    st.caption(
        f"{item.city}{area_part} · {cuisines} · rating {rating} · cost for two {cost}"
    )
    st.write(item.explanation)


def _render_outcome(outcome: RecommendationOutcome, *, debug: bool) -> None:
    if outcome.error_code == "NO_CANDIDATES" or (
        not outcome.items and outcome.error_code is None
    ):
        st.warning(
            outcome.message
            or "No restaurants matched those filters. Try a wider location, lower minimum rating, or fewer cuisines."
        )
        return

    if outcome.error_code and outcome.error_code != "NO_CANDIDATES":
        st.error(outcome.message or "Something went wrong.")
        if debug and outcome.debug:
            st.json(outcome.debug)
        return

    if outcome.summary:
        st.info(outcome.summary)

    st.success(f"Returned {len(outcome.items)} recommendation(s).")
    for item in outcome.items:
        with st.container(border=True):
            _render_item(item)

    if debug and outcome.debug:
        st.subheader("Debug")
        st.json(outcome.debug)


def main() -> None:
    _apply_secrets()

    root = find_repo_root(Path(__file__).resolve())
    cfg = load_app_config(root / "config" / "app.toml")
    ui = _ui_cfg(cfg)
    page_title = str(ui.get("page_title", "Zomato RecSys"))
    page_icon = str(ui.get("page_icon", "🍽️"))

    st.set_page_config(page_title=page_title, page_icon=page_icon, layout="wide")

    st.title(page_title)
    st.caption("Grounded recommendations from the Zomato-style dataset · Groq ranks and explains (keys stay server-side).")

    if not load_groq_settings(root).api_key:
        st.warning(
            "Set **GROQ_API_KEY** in Streamlit Secrets (Cloud) or `.streamlit/secrets.toml` / environment (local) "
            "for live recommendations."
        )

    (
        catalog,
        filter_cfg,
        groq_settings,
        locations,
        loc_total,
        loc_trunc,
        cuisine_opts,
        cuisine_total,
        cuisine_trunc,
        metrics,
    ) = load_runtime()

    with st.sidebar:
        st.subheader("Catalog")
        st.text(f"Rows loaded: {len(catalog):,}")
        st.text(f"Dataset: {metrics.dataset_id}")
        if loc_trunc:
            st.caption(f"Locations: showing {len(locations)} of {loc_total}")
        else:
            st.caption(f"Locations: {loc_total} areas/cities")
        if cuisine_trunc:
            st.caption(f"Cuisines: showing {len(cuisine_opts)} of {cuisine_total}")
        else:
            st.caption(f"Cuisines: {cuisine_total} types")

    col_form, col_results = st.columns([1, 1.2], gap="large")

    with col_form:
        st.subheader("Preferences")
        location_choices = ["(any location)"] + locations
        location_pick = st.selectbox("Location", location_choices, index=0)
        location = "" if location_pick == "(any location)" else location_pick

        budget = st.selectbox("Budget", _BUDGET_OPTIONS, index=0, format_func=str.title)

        selected_cuisines = st.multiselect(
            "Cuisines (optional)",
            cuisine_opts,
            default=[],
            placeholder="Any cuisine if empty",
        )

        min_rating = st.slider("Minimum rating", 0.0, 5.0, 0.0, 0.1)
        top_k = st.number_input("Top K", min_value=1, max_value=50, value=8, step=1)
        free_text = st.text_area(
            "Free text (optional)",
            max_chars=2000,
            placeholder="Romantic dinner, outdoor seating…",
        )
        debug = st.checkbox("Include debug payload", value=False)
        submit = st.button("Get recommendations", type="primary", use_container_width=True)

    with col_results:
        st.subheader("Results")
        if not submit:
            st.markdown("_Submit preferences to load recommendations._")
        else:
            prefs = UserPreferences(
                location=location.strip(),
                budget_band=budget,
                cuisines=tuple(selected_cuisines),
                min_rating=float(min_rating),
                free_text=(free_text or "").strip() or None,
                top_k=int(top_k),
            )
            with st.spinner("Filtering and calling the model…"):
                outcome = run_recommendation(
                    catalog=catalog,
                    filter_cfg=filter_cfg,
                    groq_settings=groq_settings,
                    preferences=prefs,
                    include_debug=debug,
                )
            _render_outcome(outcome, debug=debug)


if __name__ == "__main__":
    main()
