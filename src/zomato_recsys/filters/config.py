from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True, slots=True)
class BudgetConfig:
    """Maps ``budget_band`` to numeric ``cost_for_two`` ranges (INR-style, dataset scale)."""

    policy: str  # "unconfigured" | "fixed_bands"
    low_max: float | None = None
    medium_max: float | None = None


@dataclass(frozen=True, slots=True)
class FilterEngineConfig:
    """Tunable filter + cap behavior (``config/app.toml`` [filter] + [budget])."""

    candidate_cap: int
    budget: BudgetConfig


def load_filter_engine_config(app_cfg: dict[str, Any]) -> FilterEngineConfig:
    budget_tbl = app_cfg.get("budget", {}) or {}
    policy = str(budget_tbl.get("policy", "unconfigured")).strip().lower()

    def _f(name: str) -> float | None:
        v = budget_tbl.get(name)
        if v is None or v == "":
            return None
        return float(v)

    low_max = _f("low_max")
    medium_max = _f("medium_max")

    if policy == "fixed_bands":
        if low_max is None or medium_max is None:
            raise ValueError("config/app.toml: [budget] policy=fixed_bands requires low_max and medium_max.")
        if low_max <= 0 or medium_max <= low_max:
            raise ValueError("config/app.toml: require 0 < low_max < medium_max for fixed_bands.")

    filt = app_cfg.get("filter", {}) or {}
    cap_raw = filt.get("candidate_cap", 60)
    candidate_cap = int(cap_raw)
    if candidate_cap < 1:
        raise ValueError("config/app.toml: [filter] candidate_cap must be >= 1.")

    return FilterEngineConfig(
        candidate_cap=candidate_cap,
        budget=BudgetConfig(policy=policy, low_max=low_max, medium_max=medium_max),
    )
