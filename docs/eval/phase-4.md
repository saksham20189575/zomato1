# Phase 4 — Orchestrator, validator, and API: evaluation criteria

**Reference:** [implementation-plan.md](../implementation-plan.md#phase-4--orchestrator-validator-and-api-surface), [architecture.md](../architecture.md#6-end-to-end-sequence-recommend), [architecture.md](../architecture.md#46-response-validator-and-assembler), [problemStatement.md](../problemStatement.md#success-criteria).

## Purpose

Verify end-to-end recommendation use-case: validate input, filter, optional LLM, merge grounded fields, stable API—meeting problem statement success criteria.

## Evaluation criteria (checklist)

| ID | Criterion | How to verify |
|----|-----------|----------------|
| P4-1 | **Orchestrator order** matches sequence diagram: validate → catalog → filter → empty short-circuit → prompt → LLM → validate_and_merge. | Integration test with mock LLM; assert LLM not called when candidates empty. |
| P4-2 | **Grounding:** every returned item’s `restaurant_id` exists in the **candidate** set passed to the LLM; unknown IDs dropped with counted drops. | Fixture where model returns one bad ID; response excludes it. |
| P4-3 | **Display fields** for rating, cost, name, cuisines come **only** from catalog, not from model free text. | Assert response JSON fields equal catalog fields post-merge. |
| P4-4 | **Ranking** respects model `rank` after validation and dedupe policy is documented. | Fixture with duplicate IDs / odd ranks. |
| P4-5 | **Backfill policy** (template explanations vs. fewer items + warning) implemented and documented. | Test for short validated list vs. requested `top_k`. |
| P4-6 | **API validation:** malformed body → 4xx with stable error shape; unknown fields policy documented. | Contract tests. |
| P4-7 | **`RecommendationResponse`** includes items array; optional `summary` and `debug` behind flag per architecture §5. | Schema test or OpenAPI snapshot if used. |
| P4-8 | **Problem statement success criteria** spot-check: hard constraints reflected in candidates; no invented venues in structured output. | Scripted scenario: tight filters + mock LLM returning only valid IDs. |
| P4-9 | **E2E-style test** without live LLM (recorded fixture) optional but recommended. | CI-friendly test passes. |

## Edge-case spot checks

From [edgecase.md](../edgecase.md) sections D–E: empty catalog, duplicate picks, hallucinated numbers in explanation only (UI still safe in Phase 5), concurrent calls.

## Pass / fail

- **Pass:** P4-1 through P4-8 satisfied; P4-9 strongly preferred for regression safety.
- **Fail:** LLM called on empty candidates; model text trusted for numeric facts; unstable error bodies.
