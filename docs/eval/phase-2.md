# Phase 2 — Filter engine and candidate set: evaluation criteria

**Reference:** [implementation-plan.md](../implementation-plan.md#phase-2--filter-engine-and-candidate-set), [architecture.md](../architecture.md#43-filter-engine).

## Purpose

Verify deterministic hard filtering, candidate capping, and correct behavior when no restaurants qualify—without invoking an LLM.

## Evaluation criteria (checklist)

| ID | Criterion | How to verify |
|----|-----------|----------------|
| P2-1 | **Hard filters** apply location, `min_rating`, cuisine (per documented AND/OR semantics), and budget band when user specifies them. | Parametric tests with known tiny fixture catalog. |
| P2-2 | **Determinism:** same `UserPreferences` + same catalog snapshot → same candidate set and stable order before cap (if order defined). | Repeated test runs bitwise-equal or deep-equal candidate IDs list. |
| P2-3 | **Null rating policy** is documented and tested (exclude vs. include). | Tests for rows with null rating at boundary `min_rating`. |
| P2-4 | **Budget mapping** follows config (percentiles or fixed bands) and fails safe if config invalid. | Tests at band boundaries; misconfig surfaces at load or ingest per policy. |
| P2-5 | **Candidate cap** enforced with documented tie-break; metadata includes `total_after_hard_filters` and `capped_to`. | Fixture with many rows; assert cap and metadata. |
| P2-6 | **Zero candidates** returns structured `CandidateSet` (empty list) suitable for orchestrator to skip LLM. | Test: impossible filter combo → empty; no LLM mock called in integration stub. |
| P2-7 | **Empty user cuisines** means “any” (if that is the product rule) and is tested. | Single test documents behavior. |
| P2-8 | **Parametric tests** cover location casing, unknown city, budget edges, and null cost behavior per policy. | Test file referenced in CI or README test command. |

## Edge-case spot checks

Cover rows in [edgecase.md](../edgecase.md) section C: empty location policy, `min_rating` above max in city, null cost, cap with ties.

## Pass / fail

- **Pass:** P2-1 through P2-8 satisfied; zero-candidate path never calls LLM in higher-level tests.
- **Fail:** Nondeterministic cap; undocumented null behavior; missing metadata for debuggability.
