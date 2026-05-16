# Phase 7 — Evaluation, CI, and optional packaging: evaluation criteria

**Reference:** [implementation-plan.md](../implementation-plan.md#phase-7--evaluation-ci-and-optional-packaging), [problemStatement.md](../problemStatement.md#scope-and-non-goals), [architecture.md](../architecture.md#10-deployment-views-options).

## Purpose

Verify repeatability for new contributors, persona-based quality checks, CI without live LLM costs, and optional container story—plus doc updates that close open decisions.

## Evaluation criteria (checklist)

| ID | Criterion | How to verify |
|----|-----------|----------------|
| P7-1 | **CI pipeline** runs on default branch (e.g., GitHub Actions) and passes with **no live LLM** in the default job (fixtures/mocks only). | CI config in repo; green run link or local `act` equivalent documented. |
| P7-2 | **Network strategy** documented: offline tests use cached data or vendored fixtures; any networked job opt-in. | README “Testing” section. |
| P7-3 | **Persona set** (5–10 profiles) exists with expected outcomes documented (constraints satisfied, empty cases where expected). | `docs/personas.md` or section in README; manual checklist sign-off optional. |
| P7-4 | **New clone** instructions: install → run tests → (optional) run app with documented data/cache steps succeeds. | Follow README on clean machine or container. |
| P7-5 | **Problem statement** “open decisions” updated with resolved stack, mapping notes, budget policy (per implementation-plan exit criteria). | Diff review of `problemStatement.md`. |
| P7-6 | **Architecture** document map updated with concrete service/binary names and optional deployment diagram if Docker added (per implementation-plan). | Diff review of `architecture.md`. |
| P7-7 | **Optional Dockerfile** builds and runs; HF cache volume or env documented if used. | `docker build` + `docker run` smoke in README. |
| P7-8 | **Dataset licensing** reminder still present for any redistributed snapshot (edgecase §H). | README or `docs/` pointer to dataset card. |

## Quality rubric (manual, for personas)

For each persona run (live LLM optional):

- All returned IDs would pass Phase 4 grounding checks if traced.
- Explanations reference only plausible attributes from the payload (spot-check 3 runs).
- Empty personas produce empty UI/API without errors.

## Pass / fail

- **Pass:** P7-1 through P7-6 satisfied; P7-7–P7-8 if Docker or snapshot redistribution is claimed.
- **Fail:** CI requires secrets or live LLM by default; docs contradict implemented behavior.
