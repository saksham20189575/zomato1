# Phase 5 — Presentation (client): evaluation criteria

**Reference:** [implementation-plan.md](../implementation-plan.md#phase-5--presentation-client), [architecture.md](../architecture.md#47-client--presentation), [problemStatement.md](../problemStatement.md#5-output-display).

## Purpose

Verify a non-developer can complete the journey: enter preferences, see loading and results or clear empty/error states; no secrets in the client; safe rendering.

## Evaluation criteria (checklist)

| ID | Criterion | How to verify |
|----|-----------|----------------|
| P5-1 | **Structured inputs** capture location, budget, cuisines, minimum rating, optional free-text, and `top_k` (or fixed default) aligned with API. | Manual walkthrough or UI test. |
| P5-2 | **Client-side validation** matches server rules (ranges, required fields) to reduce avoidable 4xx. | Try invalid values; consistent messaging. |
| P5-3 | **Results display** shows name, cuisines, rating, cost, and AI explanation per item; optional summary when API returns it. | Visual check against API fixture. |
| P5-4 | **Empty state** when filters match nothing: clear copy; no LLM loading spinner stuck. | Manual: impossible filter combo. |
| P5-5 | **Loading state** during LLM request; no accidental double-submit (button disabled or debounced). | Slow mock API test if available. |
| P5-6 | **Error state** for timeout, 5xx, parse errors: human-readable message; no stack traces to end users in production build. | Mock error responses. |
| P5-7 | **No LLM/HF keys** in browser bundle or client config for production-style deployment. | Build artifact grep for `sk-` patterns / env audit. |
| P5-8 | **Web accessibility (if web):** labels, focus order, sufficient contrast for forms and cards. | Quick aXe or keyboard-only pass. |
| P5-9 | **XSS / injection display:** explanations rendered as plain text or sanitized per platform best practice. | Paste `<script>` in explanation fixture. |

## Evidence

- Short screen recording or screenshots: happy path, empty path, error path.

## Pass / fail

- **Pass:** P5-1 through P5-7 required; P5-8–P5-9 required for public web UI.
- **Fail:** Secrets in client; blank screens on errors; missing empty state.
