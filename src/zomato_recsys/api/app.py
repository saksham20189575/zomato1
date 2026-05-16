"""FastAPI application (Phase 4 + static UI Phase 5)."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from zomato_recsys.api.schemas import (
    LocationsResponse,
    RecommendRequest,
    RecommendResponse,
    RecommendationItemOut,
)
from zomato_recsys.bootstrap import find_repo_root, load_app_config
from zomato_recsys.catalog import InMemoryCatalog, location_needle_options
from zomato_recsys.filters import load_filter_engine_config
from zomato_recsys.filters.config import FilterEngineConfig
from zomato_recsys.ingestion.pipeline import run_ingestion
from zomato_recsys.llm.config import GroqSettings, load_groq_settings
from zomato_recsys.models import UserPreferences
from zomato_recsys.recommendation import run_recommendation

_STATIC_DIR = Path(__file__).resolve().parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    root = find_repo_root()
    cfg_path = root / "config" / "app.toml"
    cfg = load_app_config(cfg_path)
    api_cfg = cfg.get("api", {}) or {}
    ingest_max = api_cfg.get("ingest_max_rows", 40_000)
    max_rows = int(ingest_max) if ingest_max is not None else None
    catalog, _metrics = run_ingestion(root, offline=False, max_rows=max_rows)
    app.state.catalog = catalog
    app.state.filter_cfg = load_filter_engine_config(cfg)
    app.state.groq_settings = load_groq_settings(root)
    app.state.app_config = cfg
    yield


app = FastAPI(title="Zomato RecSys API", lifespan=lifespan)

_cors_origins = os.environ.get("ZOMATO_RECSYS_CORS_ORIGINS", "").strip()
if _cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[o.strip() for o in _cors_origins.split(",") if o.strip()],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/locations", response_model=LocationsResponse)
def locations(request: Request) -> LocationsResponse:
    catalog: InMemoryCatalog = request.app.state.catalog
    cfg: dict = request.app.state.app_config
    api_cfg = cfg.get("api", {}) or {}
    lim_raw = api_cfg.get("locations_max_options", 12_000)
    limit = int(lim_raw) if lim_raw is not None else 12_000
    if limit < 1:
        limit = 12_000
    opts, total, truncated = location_needle_options(catalog, limit=limit)
    return LocationsResponse(options=opts, total_distinct=total, truncated=truncated)


@app.post("/recommendations", response_model=RecommendResponse)
def recommendations(req: RecommendRequest, request: Request) -> JSONResponse:
    catalog: InMemoryCatalog = request.app.state.catalog
    filter_cfg: FilterEngineConfig = request.app.state.filter_cfg
    groq: GroqSettings = request.app.state.groq_settings

    prefs = UserPreferences(
        location=req.location.strip(),
        budget_band=req.budget_band,  # type: ignore[arg-type]
        cuisines=tuple(c.strip() for c in req.cuisines if c.strip()),
        min_rating=float(req.min_rating),
        free_text=(req.free_text or "").strip() or None,
        top_k=int(req.top_k),
    )

    out = run_recommendation(
        catalog=catalog,
        filter_cfg=filter_cfg,
        groq_settings=groq,
        preferences=prefs,
        include_debug=bool(req.debug),
    )

    ok = out.status_code < 400 and (
        out.error_code is None or out.error_code == "NO_CANDIDATES"
    )
    body = RecommendResponse(
        ok=ok,
        empty=len(out.items) == 0,
        error_code=out.error_code,
        message=out.message,
        summary=out.summary,
        items=[
            RecommendationItemOut(
                restaurant_id=i.restaurant_id,
                rank=i.rank,
                name=i.name,
                city=i.city,
                area=i.area,
                cuisines=list(i.cuisines),
                aggregate_rating=i.aggregate_rating,
                cost_for_two=i.cost_for_two,
                explanation=i.explanation,
                backfilled=i.backfilled,
            )
            for i in out.items
        ],
        debug=out.debug,
    )
    return JSONResponse(status_code=out.status_code, content=body.model_dump())


if _STATIC_DIR.is_dir():
    app.mount("/static", StaticFiles(directory=str(_STATIC_DIR)), name="static")

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(_STATIC_DIR / "index.html")
