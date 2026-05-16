"""Pydantic request/response models for the HTTP API (Phase 4)."""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator


class RecommendRequest(BaseModel):
    """POST /recommendations body."""

    location: str = ""
    budget_band: str = "any"
    cuisines: list[str] = Field(default_factory=list)
    min_rating: float = Field(default=0.0, ge=0.0, le=5.0)
    free_text: str | None = None
    top_k: int = Field(default=8, ge=1, le=50)
    debug: bool = False

    @field_validator("budget_band", mode="before")
    @classmethod
    def _norm_band(cls, v: object) -> str:
        if v is None:
            return "any"
        s = str(v).strip().lower()
        allowed = {"any", "low", "medium", "high"}
        if s not in allowed:
            raise ValueError(f"budget_band must be one of {sorted(allowed)}; got {v!r}.")
        return s


class RecommendationItemOut(BaseModel):
    restaurant_id: str
    rank: int
    name: str
    city: str
    area: str | None = None
    cuisines: list[str]
    aggregate_rating: float | None = None
    cost_for_two: float | None = None
    explanation: str
    backfilled: bool = False


class RecommendResponse(BaseModel):
    ok: bool = True
    empty: bool = False
    error_code: str | None = None
    message: str | None = None
    summary: str | None = None
    items: list[RecommendationItemOut] = Field(default_factory=list)
    debug: dict | None = None


class LocationsResponse(BaseModel):
    """Distinct city / area labels from the in-memory catalog (loaded slice)."""

    options: list[str] = Field(default_factory=list)
    total_distinct: int = 0
    truncated: bool = False
