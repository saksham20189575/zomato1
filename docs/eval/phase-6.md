# Phase 6 — Hardening and observability: evaluation criteria

**Reference:** [implementation-plan.md](../implementation-plan.md#phase-6--hardening-and-observability), [architecture.md](../architecture.md#7-grounding-safety-and-quality-guardrails), [architecture.md](../architecture.md#9-observability-and-operations).

## Purpose

Verify production-ish resilience: metrics, safe logging, bounded retries at the system level, optional JSON/ID repair, and abuse controls—without leaking secrets.

## Evaluation criteria (checklist)

| ID | Criterion | How to verify |
|----|-----------|----------------|
| P6-1 | **Metrics** exist for: `ingestion_rows` (or last ingest), `filter_pass_count`, `candidates_sent_to_llm`, `llm_latency_ms`, `llm_errors`, `validation_drops` (names may vary but semantics preserved). | Metrics endpoint, log line, or structured log fields documented in README runbook. |
| P6-2 | **Logs redact** API keys and truncate or omit full prompts outside development mode. | Sample log output review with fake key. |
| P6-3 | **Debug payload** (`debug` in response) can be disabled via config for “production” profile. | Toggle test: off → no internal counts in body if policy is privacy-first. |
| P6-4 | **JSON parse failure** triggers documented behavior: single repair retry OR clean user error—no infinite retry loops. | Forced bad LLM fixture. |
| P6-5 | **Optional ID repair pass** (if implemented) runs at most once and only with valid candidate ID universe. | Test counts LLM invocations. |
| P6-6 | **Failure modes** (LLM down, timeout, parse error) return safe messages to client; no stack traces or env dumps in API JSON. | Mock failures end-to-end. |
| P6-7 | **Rate limiting or abuse controls** on `/recommendations` and/or max `free_text` length enforced at API boundary. | Load script or repeated calls hit limit with 429 or consistent throttle behavior. |
| P6-8 | **README runbook** snippet: what to check when empty, slow, or high `validation_drops`. | Section exists and references metrics names. |

## Edge-case spot checks

From [edgecase.md](../edgecase.md) sections D–G: 401/403 from provider, high validation drops after prompt change, production log redaction.

## Pass / fail

- **Pass:** P6-1 through P6-6 and P6-8 satisfied; P6-7 satisfied if service is network-exposed.
- **Fail:** Secrets in logs; unbounded retries; debug always on in default prod config.
