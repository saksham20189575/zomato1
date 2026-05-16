# Phase 1 — Ingestion and catalog: evaluation criteria

**Reference:** [implementation-plan.md](../implementation-plan.md#phase-1--ingestion-and-catalog), [architecture.md](../architecture.md#41-ingestion-pipeline), [architecture.md](../architecture.md#42-catalog-service), [architecture.md](../architecture.md#5-canonical-data-model-conceptual).

## Purpose

Verify grounded data: every catalog row maps from the Hugging Face dataset with stable IDs and observable ingest quality.

## Evaluation criteria (checklist)

| ID | Criterion | How to verify |
|----|-----------|----------------|
| P1-1 | **Dataset load** succeeds using pinned revision from config (or documented first-run flow to pin). | Ingestion log shows revision; repeat run is reproducible per problem statement success criteria. |
| P1-2 | **Canonical mapping** covers all columns needed for filters and UI (name, location, cuisines, rating, cost); unmapped columns warned or documented. | Mapping file present; sample rows in tests match expected canonical shape. |
| P1-3 | **Normalization** handles trim, empty strings, list-like cuisine strings, and invalid numerics without crashing. | Unit tests with fixtures from [edgecase.md](../edgecase.md) section B. |
| P1-4 | **`restaurant_id` strategy** is documented and **stable** for the same source revision and deterministic ordering policy. | Two ingest runs (or re-run test) produce identical IDs for same input ordering. |
| P1-5 | **Catalog API** implements `get_restaurant_by_id` and full iteration (or equivalent) with correct behavior for unknown IDs. | Unit tests for lookup miss vs. hit. |
| P1-6 | **Ingestion metrics** exposed: row count, dropped rows, warnings (counts or structured logs). | Run ingest on sample; metrics visible in log or stdout. |
| P1-7 | **Golden / fixture tests** for raw row → `Restaurant` (architecture §11). | CI or local test command passes. |
| P1-8 | **Licensing / attribution** note for the dataset remains in README or `docs/` per problem statement. | Doc present and accurate link to Hugging Face dataset card. |

## Edge-case spot checks

From [edgecase.md](../edgecase.md) section B, at minimum exercise: missing critical fields, malformed numerics, duplicate logical rows (ID uniqueness), empty cuisines after split.

## Pass / fail

- **Pass:** P1-1 through P1-8 satisfied; spot checks behave as documented policy.
- **Fail:** Silent drops without counts; unstable IDs; no tests for mapping.
