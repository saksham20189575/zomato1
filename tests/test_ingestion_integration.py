from __future__ import annotations

import os

import pytest

from zomato_recsys.ingestion import run_ingestion


@pytest.mark.integration
@pytest.mark.skipif(
    os.environ.get("ZOMATO_RUN_HF_INTEGRATION") != "1",
    reason="Set ZOMATO_RUN_HF_INTEGRATION=1 to run Hugging Face integration test (network).",
)
def test_run_ingestion_small_slice():
    catalog, metrics = run_ingestion(max_rows=50)
    assert metrics.rows_read == 50
    assert metrics.rows_kept + metrics.rows_dropped == metrics.rows_read
    assert len(catalog) == metrics.rows_kept
    first = next(catalog.stream_all())
    assert first.name
    assert first.restaurant_id.startswith("rec-")
