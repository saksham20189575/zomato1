# Phase 3 — Prompt builder and LLM adapter: evaluation criteria

**Reference:** [implementation-plan.md](../implementation-plan.md#phase-3--prompt-builder-and-llm-adapter), [architecture.md](../architecture.md#44-prompt-builder), [architecture.md](../architecture.md#45-llm-adapter), [architecture.md](../architecture.md#7-grounding-safety-and-quality-guardrails).

## Purpose

Verify prompts encode guardrails and token discipline; the LLM adapter is configurable, resilient, and mockable; structured output is parseable by downstream validator tests.

## Evaluation criteria (checklist)

| ID | Criterion | How to verify |
|----|-----------|----------------|
| P3-1 | **System instructions** require: only provided restaurants, no invented attributes, strict structured output shape agreed with Phase 4 validator. | Snapshot or structural test on system + user message shape (secrets redacted). |
| P3-2 | **User message** includes serialized preferences and compact candidate list with **IDs** for join-back. | Parser test extracts all candidate IDs from payload template. |
| P3-3 | **Token / size discipline:** long fields truncated per policy; oversized candidate lists respect cap from Phase 2. | Test with artificially long strings; prompt size bounded or logged. |
| P3-4 | **`free_text` policy:** max length and injection guidance documented (architecture §7). | README + unit test rejects overlong input at builder boundary or API later. |
| P3-5 | **Adapter interface** swappable (mock/fake) without network. | Tests use fake returning fixture JSON string. |
| P3-6 | **Timeouts** configured (e.g., 30–60s) and verified in test (fake delay or mock clock if applicable). | Documented value; test asserts deadline behavior where feasible. |
| P3-7 | **Retries** on 429/5xx bounded with backoff; no infinite loop. | Mock HTTP layer asserts attempt count cap. |
| P3-8 | **Parse path** returns structured error on non-JSON model output (no silent success). | Fixture with invalid JSON → error type/code stable. |
| P3-9 | **Fixture file** for valid model output exists and is consumed by validator dry-run test (Phase 4 may own full merge; Phase 3 owns parse contract). | Test in repo passes. |

## Edge-case spot checks

From [edgecase.md](../edgecase.md) section D: delimiter injection in `free_text`, near context-size payload, empty LLM body, wrong JSON shape.

## Pass / fail

- **Pass:** P3-1 through P3-9 satisfied; mocks cover happy path + one failure path each for HTTP and JSON.
- **Fail:** Live-only tests; hardcoded secrets; unstructured model output accepted as success.
