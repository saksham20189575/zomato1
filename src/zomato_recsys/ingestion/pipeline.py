from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from datasets import Dataset, load_dataset

from zomato_recsys.bootstrap import find_repo_root, load_app_config
from zomato_recsys.catalog import InMemoryCatalog
from zomato_recsys.ingestion.normalize import trim_str
from zomato_recsys.ingestion.row_mapping import build_restaurant, fingerprint_for_row, load_fields_map
from zomato_recsys.models import IngestionMetrics, Restaurant


def _mapping_path(repo_root: Path, cfg: dict[str, Any]) -> Path:
    rel = cfg.get("mapping", {}).get("path", "")
    if not rel:
        raise ValueError("config/app.toml: [mapping] path is required.")
    return (repo_root / rel).resolve()


def _validate_fields_against_columns(fields: dict[str, str], column_names: list[str]) -> None:
    missing = [hub for hub in fields.values() if hub not in column_names]
    if missing:
        raise ValueError(
            "Column mapping references unknown dataset columns: "
            + ", ".join(sorted(set(missing)))
            + f". Available: {column_names}"
        )


def _materialize_rows(ds: Dataset) -> list[dict[str, Any]]:
    """Deterministic row order for stable ids on a pinned revision."""
    return [dict(ds[i]) for i in range(len(ds))]


def run_ingestion(
    repo_root: Path | None = None,
    *,
    offline: bool = False,
    max_rows: int | None = None,
) -> tuple[InMemoryCatalog, IngestionMetrics]:
    """
    Load Hugging Face split, map rows to Restaurant, build InMemoryCatalog.

    ``max_rows`` limits to the first N rows of the configured split (tests / smoke).
    """
    root = repo_root or find_repo_root()
    cfg_path = root / "config" / "app.toml"
    cfg = load_app_config(cfg_path)

    dataset_cfg = cfg.get("dataset", {})
    dataset_id = dataset_cfg.get("id")
    if not dataset_id:
        raise ValueError("config/app.toml: [dataset] id is required.")
    revision = trim_str(dataset_cfg.get("revision", "")) or None

    ingest_cfg = cfg.get("ingestion", {})
    split = trim_str(ingest_cfg.get("split", "train")) or "train"

    mapping_path = _mapping_path(root, cfg)
    fields = load_fields_map(mapping_path)

    if offline:
        os.environ.setdefault("HF_DATASETS_OFFLINE", "1")

    split_arg = f"{split}[:{int(max_rows)}]" if max_rows is not None else split
    load_kwargs: dict[str, Any] = {"split": split_arg}
    if revision is not None:
        load_kwargs["revision"] = revision
    ds: Dataset = load_dataset(str(dataset_id), **load_kwargs)

    column_names = list(ds.column_names)
    _validate_fields_against_columns(fields, column_names)

    rows = _materialize_rows(ds)
    rows_read = len(rows)

    warnings: list[str] = []
    restaurants: list[Restaurant] = []
    dropped = 0
    null_rating = 0

    fingerprint_counts: dict[str, int] = {}

    for row in rows:
        name = trim_str(row.get(fields["name"], ""))
        if not name:
            dropped += 1
            continue

        fp0 = fingerprint_for_row(row, fields, disambiguator=0)
        idx = fingerprint_counts.get(fp0, 0)
        restaurant = build_restaurant(row, fields, disambiguator=idx)
        fingerprint_counts[fp0] = idx + 1

        if restaurant.aggregate_rating is None:
            null_rating += 1

        restaurants.append(restaurant)

    if null_rating:
        warnings.append(f"rows_with_null_rating={null_rating}")

    metrics = IngestionMetrics(
        dataset_id=str(dataset_id),
        revision=revision,
        split=split,
        rows_read=rows_read,
        rows_kept=len(restaurants),
        rows_dropped=dropped,
        warnings=tuple(warnings),
    )
    return InMemoryCatalog(restaurants), metrics
