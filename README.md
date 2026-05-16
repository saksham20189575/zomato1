# zomato-recsys

Learning project: **grounded** restaurant recommendations using the [Zomato-style Hugging Face dataset](https://huggingface.co/datasets/ManikaSaini/zomato-restaurant-recommendation), deterministic filters, and an LLM for ranking and explanations.

- **Problem & goals:** [docs/problemStatement.md](docs/problemStatement.md)  
- **Architecture:** [docs/architecture.md](docs/architecture.md)  
- **Implementation plan:** [docs/implementation-plan.md](docs/implementation-plan.md)  
- **Stack decisions:** [docs/decisions.md](docs/decisions.md)

## Requirements

- **Python 3.11+** (uses stdlib `tomllib` for config)
- Network access on first ingest unless the Hugging Face cache is already warm (see `HF_HOME` / `HF_DATASETS_CACHE` in Hugging Face docs)

## Setup

From the repository root:

```bash
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

Copy environment template (used from Phase 3 when calling an LLM):

```bash
cp .env.example .env
# Edit .env — do not commit real keys.
```

## Commands

| Command | Purpose |
|---------|---------|
| `zomato-recsys health` | Confirms install, finds repo root, loads `config/app.toml`, checks mapping file path. |
| `zomato-recsys version` | Prints package version. |
| `zomato-recsys ingest` | Downloads/loads the pinned dataset revision and builds an **in-memory catalog** (Phase 1). |
| `zomato-recsys ingest --max-rows 100` | Ingests only the first N rows (smoke tests, fast local runs). |
| `zomato-recsys ingest --offline` | Sets `HF_DATASETS_OFFLINE=1` (requires a warm HF cache). |
| `zomato-recsys ingest --json` | Prints ingestion metrics as JSON. |
| `zomato-recsys filter` | Ingests a slice (default `--max-rows 2000`) then runs **Phase 2** filters. Default **no** location filter; pass `--location Indiranagar`, `Bellandur`, `Bangalore`, etc. |
| `zomato-recsys filter --location Bellandur --budget medium --json` | Example: neighborhood needle + budget. |
| `zomato-recsys groq-complete` | Phase **3**: ingest + filter + **Groq** (needs `GROQ_API_KEY`). Default `--max-rows 8000` for broader locality mix. |
| `zomato-recsys groq-complete --location Indiranagar --max-rows 15000 --json` | Narrow to a neighborhood; increase rows if filter returns zero. |
| `zomato-recsys groq-complete --print-prompt` | Print system/user messages as JSON **without** calling the API (safe for CI / debugging). |
| `zomato-recsys serve` | Phase **4–5**: **FastAPI** on `http://127.0.0.1:8000` — `GET /health`, `POST /recommendations`, static UI at `/`. Loads the catalog once at startup (see `[api]` in `config/app.toml`). |
| `zomato-recsys serve --port 8080 --reload` | Alternate port; `--reload` for local development. |
| `streamlit run streamlit_app.py` | **Production UI** (Streamlit). Same pipeline as the API; see [docs/deploymentPlan.md](docs/deploymentPlan.md). |
| `pytest` | Runs unit tests; Hugging Face integration test is **opt-in** (see below). |

## Configuration

| File | Role |
|------|------|
| `config/app.toml` | Dataset id, **pinned `revision`**, split, mapping path, **`[budget]`**, **`[filter]`**, **`[groq]`**, **`[api]`** (`ingest_max_rows` for server startup), and other knobs. |
| `config/column_mapping.json` | Maps canonical `Restaurant` fields → Hub column names (`fields` object). |

Changing `dataset.revision` changes the snapshot used for repeatable filtering (see problem statement success criteria). To pick a new pin, use the commit SHA from the [dataset repo](https://huggingface.co/datasets/ManikaSaini/zomato-restaurant-recommendation) and confirm `ingest` still succeeds.

## Tests and Hugging Face integration

Default `pytest` stays offline-friendly. To hit the Hub once (downloads or uses cache):

```bash
export ZOMATO_RUN_HF_INTEGRATION=1
pytest tests/test_ingestion_integration.py -q
```

## Groq (Phase 3)

Ranking and explanations use **[Groq](https://console.groq.com/)** OpenAI-compatible **Chat Completions** (`/v1/chat/completions`). Configure via [.env.example](.env.example):

- **`GROQ_API_KEY`** (required for live calls)
- **`GROQ_BASE_URL`**, **`GROQ_MODEL`** (optional overrides)
- Transitional: **`LLM_API_KEY`** is used only if `GROQ_API_KEY` is unset

Code: [`src/zomato_recsys/llm/`](src/zomato_recsys/llm/) — `build_recommendation_messages`, `GroqChatClient`, `parse_ranking_json`.

## Streamlit (deploy)

**Local**

```bash
pip install -e ".[streamlit]"
cp .streamlit/secrets.toml.example .streamlit/secrets.toml   # add GROQ_API_KEY
streamlit run streamlit_app.py
```

Open [http://localhost:8501](http://localhost:8501).

**Streamlit Community Cloud**

1. Push this repo to GitHub.
2. [share.streamlit.io](https://share.streamlit.io/) → **New app** → main file: `streamlit_app.py`.
3. **Secrets** (TOML): `GROQ_API_KEY = "gsk_..."` (see `.streamlit/secrets.toml.example`).
4. Deploy; dependencies come from `requirements.txt`.

Tune memory/startup via `[streamlit]` in `config/app.toml` (`ingest_max_rows`, etc.). Full steps: [docs/deploymentPlan.md](docs/deploymentPlan.md).

## HTTP API and UI (Phases 4–5)

- **Orchestrator + merge:** [`src/zomato_recsys/recommendation.py`](src/zomato_recsys/recommendation.py) — `run_recommendation`, `merge_rankings` (join by `restaurant_id`, catalog-only display fields, deterministic backfill).
- **API:** [`src/zomato_recsys/api/app.py`](src/zomato_recsys/api/app.py) — `POST /recommendations` (JSON body per [`api/schemas.py`](src/zomato_recsys/api/schemas.py)), `GET /health`, **`GET /locations`** (distinct `area` and `city` values from the catalog slice; capped by `locations_max_options` in `config/app.toml`).
- **Manual testing UI:** open [http://127.0.0.1:8000/](http://127.0.0.1:8000/) after `zomato-recsys serve`. Location field uses browser suggestions from `GET /locations`. The browser only talks to your backend; keep **`GROQ_API_KEY` on the server** (environment / process), not in client-side code. Widen **`[api].ingest_max_rows`** if a neighborhood is missing from both the location list and filter results (the list reflects only the loaded rows).

## Phase 2 (filters) in code

- **`UserPreferences` / `CandidateSet`:** [src/zomato_recsys/models.py](src/zomato_recsys/models.py)  
- **`filter_candidates`:** [src/zomato_recsys/filters/engine.py](src/zomato_recsys/filters/engine.py)  
- **Filter config loader:** [src/zomato_recsys/filters/config.py](src/zomato_recsys/filters/config.py)

## Coming in later phases

- **Phase 6–7:** Observability, optional JSON repair, CI polish without live Groq in default runs.

## Dataset licensing

Follow the dataset card on Hugging Face for attribution and terms when redistributing snapshots or derivatives.
