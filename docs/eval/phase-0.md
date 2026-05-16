# Phase 0 — Foundations: evaluation criteria

**Reference:** [implementation-plan.md](../implementation-plan.md#phase-0--foundations), [architecture.md](../architecture.md#8-configuration-and-secrets).

## Purpose

Judge whether the repository is ready for implementation without rework on stack, secrets, and configuration layout.

## Evaluation criteria (checklist)

| ID | Criterion | How to verify |
|----|-----------|----------------|
| P0-1 | **Runtime and package layout** are chosen and documented (language, package manager, entry commands). | README or `docs/decisions.md` states the stack; a new machine can follow install steps. |
| P0-2 | **Dependencies install** cleanly on a fresh clone (documented OS assumptions if any). | Run documented install command; exit 0. |
| P0-3 | **No secrets in repo**: no real API keys; `.gitignore` covers `.env` and common secret files. | Grep / secret scan; `.env.example` lists variables with placeholder values only. |
| P0-4 | **LLM configuration contract** is defined: env var names, optional base URL and default model name. | `.env.example` + README section; matches architecture §8 intent. |
| P0-5 | **Dataset identity and pin** are defined in config: dataset id/repo and revision field (may be empty until Phase 1 fills revision after first successful load). | Config file or template exists; path documented in README. |
| P0-6 | **Column mapping file path** is reserved in config (file may be stub). | Config references path; README says when it is populated (Phase 1). |
| P0-7 | **Budget policy placeholder** exists in config or doc pointer (“filled after data profile in Phase 1”). | Visible in `config/` or implementation-plan cross-reference. |
| P0-8 | **One runnable command** proves the skeleton (health, version, or `tests` discovery with zero tests OK). | Command documented and succeeds. |

## Evidence to attach (for portfolio / review)

- Screenshot or log of successful install + skeleton command.
- Link or excerpt of stack decision (ADR or README).

## Pass / fail

- **Pass:** P0-1 through P0-8 satisfied.
- **Fail:** Any secret committed; missing install path; no dataset/config story for Phase 1.
