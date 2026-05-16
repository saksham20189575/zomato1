from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from zomato_recsys import __version__
from zomato_recsys.bootstrap import find_repo_root, load_app_config
from zomato_recsys.filters import filter_candidates, load_filter_engine_config
from zomato_recsys.ingestion import run_ingestion
from zomato_recsys.llm import GroqChatClient, build_recommendation_messages, load_groq_settings
from zomato_recsys.llm.types import LLMResult
from zomato_recsys.models import UserPreferences


def _cmd_health(_args: argparse.Namespace) -> int:
    root = find_repo_root()
    cfg_path = root / "config" / "app.toml"
    if not cfg_path.is_file():
        print(f"error: missing config file: {cfg_path}", file=sys.stderr)
        return 1

    cfg = load_app_config(cfg_path)
    dataset = cfg.get("dataset", {})
    mapping = cfg.get("mapping", {})
    budget = cfg.get("budget", {})

    mapping_rel = mapping.get("path", "")
    mapping_abs = (root / Path(mapping_rel)).resolve() if mapping_rel else None

    print("zomato-recsys: ok")
    print(f"version={__version__}")
    print(f"repo_root={root}")
    print(f"dataset.id={dataset.get('id', '')}")
    rev = dataset.get("revision", "") or ""
    print(f"dataset.revision={rev if rev else '(unset — pin in Phase 1)'}")
    print(f"mapping.path={mapping_rel}")
    if mapping_abs is not None:
        print(f"mapping.file_exists={mapping_abs.is_file()}")
    print(f"budget.policy={budget.get('policy', '')}")
    print(f"budget.low_max={budget.get('low_max', '')}")
    print(f"budget.medium_max={budget.get('medium_max', '')}")
    print(f"budget.note={budget.get('note', '')}")
    filt = cfg.get("filter", {})
    print(f"filter.candidate_cap={filt.get('candidate_cap', '')}")
    groq = cfg.get("groq", {})
    print(f"groq.model={groq.get('model', '')}")
    print(f"groq.base_url={groq.get('base_url', '')}")
    print(f"groq.use_json_object={groq.get('use_json_object', '')}")
    return 0


def _cmd_version(_args: argparse.Namespace) -> int:
    print(__version__)
    return 0


def _cmd_ingest(args: argparse.Namespace) -> int:
    catalog, metrics = run_ingestion(offline=args.offline, max_rows=args.max_rows)
    if args.json:
        payload = asdict(metrics)
        payload["catalog_size"] = len(catalog)
        print(json.dumps(payload, indent=2))
        return 0

    print("ingestion complete")
    print(f"dataset_id={metrics.dataset_id}")
    print(f"revision={metrics.revision}")
    print(f"split={metrics.split}")
    print(f"rows_read={metrics.rows_read}")
    print(f"rows_kept={metrics.rows_kept}")
    print(f"rows_dropped={metrics.rows_dropped}")
    print(f"catalog_size={len(catalog)}")
    for w in metrics.warnings:
        print(f"warning: {w}")
    return 0


def _cmd_filter(args: argparse.Namespace) -> int:
    root = find_repo_root()
    cfg = load_app_config(root / "config" / "app.toml")
    fcfg = load_filter_engine_config(cfg)
    catalog, _metrics = run_ingestion(root, offline=args.offline, max_rows=args.max_rows)
    cuisines = tuple(c.strip() for c in args.cuisine.split(",")) if args.cuisine.strip() else ()
    prefs = UserPreferences(
        location=args.location,
        budget_band=args.budget,
        cuisines=cuisines,
        min_rating=float(args.min_rating),
        top_k=int(args.top_k),
    )
    cs = filter_candidates(prefs, list(catalog.stream_all()), engine_config=fcfg)
    if args.json:
        payload = {
            "total_after_hard_filters": cs.total_after_hard_filters,
            "capped_to": cs.capped_to,
            "returned": len(cs.restaurants),
            "restaurant_ids": [r.restaurant_id for r in cs.restaurants],
        }
        print(json.dumps(payload, indent=2))
        return 0
    print("filter complete")
    print(f"total_after_hard_filters={cs.total_after_hard_filters}")
    print(f"capped_to={cs.capped_to}")
    print(f"returned={len(cs.restaurants)}")
    for r in cs.restaurants[:20]:
        print(f"- {r.name} | {r.city} | {r.aggregate_rating} | {r.cost_for_two}")
    if len(cs.restaurants) > 20:
        print(f"... ({len(cs.restaurants) - 20} more)")
    return 0


def _llm_result_to_jsonable(result: LLMResult) -> dict:
    out: dict = {
        "latency_ms": result.latency_ms,
        "model": result.model,
        "error": result.error,
        "http_status": result.http_status,
    }
    if result.parsed is not None:
        out["parsed"] = {
            "summary": result.parsed.summary,
            "rankings": [
                {
                    "restaurant_id": p.restaurant_id,
                    "rank": p.rank,
                    "explanation": p.explanation,
                }
                for p in result.parsed.picks
            ],
        }
    else:
        out["parsed"] = None
        if result.raw_content:
            out["raw_excerpt"] = result.raw_content[:800]
    return out


def _cmd_groq_complete(args: argparse.Namespace) -> int:
    root = find_repo_root()
    app_cfg = load_app_config(root / "config" / "app.toml")
    fcfg = load_filter_engine_config(app_cfg)
    catalog, _metrics = run_ingestion(root, offline=args.offline, max_rows=args.max_rows)
    cuisines = tuple(c.strip() for c in args.cuisine.split(",")) if args.cuisine.strip() else ()
    free = args.free_text.strip() or None
    prefs = UserPreferences(
        location=args.location,
        budget_band=args.budget,
        cuisines=cuisines,
        min_rating=float(args.min_rating),
        top_k=int(args.top_k),
        free_text=free,
    )
    cs = filter_candidates(prefs, list(catalog.stream_all()), engine_config=fcfg)
    gcfg = load_groq_settings(root)
    msgs = build_recommendation_messages(
        prefs,
        cs,
        max_free_text_chars=gcfg.max_free_text_chars,
        max_candidate_name_chars=gcfg.max_candidate_name_chars,
    )
    if args.print_prompt:
        print(json.dumps(msgs, indent=2, ensure_ascii=False))
        return 0
    if not cs.restaurants:
        print("error: zero candidates after filter; not calling Groq.", file=sys.stderr)
        return 3
    if not gcfg.api_key:
        print(
            "error: GROQ_API_KEY (or LLM_API_KEY) is not set; use --print-prompt to inspect messages only.",
            file=sys.stderr,
        )
        return 1
    with GroqChatClient(gcfg) as client:
        result = client.complete(msgs)
    if args.json:
        print(json.dumps(_llm_result_to_jsonable(result), indent=2, ensure_ascii=False))
        return 0 if result.error is None else 2
    print(f"groq latency_ms={result.latency_ms:.1f} model={result.model} http={result.http_status}")
    if result.error:
        print(f"error: {result.error}", file=sys.stderr)
        return 2
    assert result.parsed is not None
    print(f"summary={result.parsed.summary!r}")
    for p in result.parsed.picks:
        print(f"  {p.rank}. {p.restaurant_id} — {p.explanation[:120]}")
    return 0


def _cmd_serve(args: argparse.Namespace) -> int:
    import uvicorn

    uvicorn.run(
        "zomato_recsys.api.app:app",
        host=str(args.host),
        port=int(args.port),
        reload=bool(args.reload),
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="zomato-recsys")
    sub = parser.add_subparsers(dest="command", required=True)

    p_health = sub.add_parser("health", help="Verify install, repo layout, and config files.")
    p_health.set_defaults(handler=_cmd_health)

    p_version = sub.add_parser("version", help="Print package version.")
    p_version.set_defaults(handler=_cmd_version)

    p_ingest = sub.add_parser("ingest", help="Load Hugging Face dataset into in-memory catalog (Phase 1).")
    p_ingest.add_argument(
        "--offline",
        action="store_true",
        help="Set HF_DATASETS_OFFLINE=1 (requires a warm Hugging Face cache).",
    )
    p_ingest.add_argument(
        "--max-rows",
        type=int,
        default=None,
        help="Ingest only the first N rows of the configured split (smoke / tests).",
    )
    p_ingest.add_argument("--json", action="store_true", help="Print ingestion metrics as JSON.")
    p_ingest.set_defaults(handler=_cmd_ingest)

    p_filter = sub.add_parser(
        "filter",
        help="Ingest (optional --max-rows) then run deterministic filters (Phase 2 demo).",
    )
    p_filter.add_argument("--offline", action="store_true", help="Same as ingest: HF offline mode.")
    p_filter.add_argument("--max-rows", type=int, default=2000, help="Rows to load before filtering.")
    p_filter.add_argument(
        "--location",
        default="",
        help="Substring match on neighborhood and metro (e.g. Indiranagar, Bellandur, Bangalore). Empty = no location filter.",
    )
    p_filter.add_argument("--budget", default="any", help="any | low | medium | high")
    p_filter.add_argument("--cuisine", default="", help="Comma-separated cuisines (substring tokens).")
    p_filter.add_argument("--min-rating", default="0", help="Minimum aggregate rating (0 disables strict null policy).")
    p_filter.add_argument("--top-k", dest="top_k", default="10", help="Stored on prefs for later phases; cap uses config.")
    p_filter.add_argument("--json", action="store_true", help="Print summary JSON.")
    p_filter.set_defaults(handler=_cmd_filter)

    p_groq = sub.add_parser(
        "groq-complete",
        help="Ingest + filter + Groq chat completion (Phase 3). Needs GROQ_API_KEY unless --print-prompt.",
    )
    p_groq.add_argument("--offline", action="store_true", help="HF offline mode for ingest.")
    p_groq.add_argument("--max-rows", type=int, default=8000, help="Rows to load before filtering (larger → more localities in slice).")
    p_groq.add_argument(
        "--location",
        default="",
        help="Location needle (default empty = no location filter; use e.g. Bangalore for metro match).",
    )
    p_groq.add_argument("--budget", default="any", help="any | low | medium | high")
    p_groq.add_argument("--cuisine", default="", help="Comma-separated cuisines.")
    p_groq.add_argument("--min-rating", default="0", help="Minimum aggregate rating.")
    p_groq.add_argument("--top-k", dest="top_k", default="10", help="Requested shortlist size for the model.")
    p_groq.add_argument("--free-text", default="", help="Soft preferences (length capped per config).")
    p_groq.add_argument(
        "--print-prompt",
        action="store_true",
        help="Print chat messages JSON and exit (no Groq API call).",
    )
    p_groq.add_argument("--json", action="store_true", help="Print LLM result summary as JSON.")
    p_groq.set_defaults(handler=_cmd_groq_complete)

    p_serve = sub.add_parser(
        "serve",
        help="Run HTTP API + static UI (Phases 4–5). Loads catalog once at startup; set GROQ_API_KEY for live LLM.",
    )
    p_serve.add_argument("--host", default="127.0.0.1", help="Bind address.")
    p_serve.add_argument("--port", type=int, default=8000, help="Listen port.")
    p_serve.add_argument("--reload", action="store_true", help="Dev auto-reload (slower startup).")
    p_serve.set_defaults(handler=_cmd_serve)

    args = parser.parse_args(argv)
    handler = args.handler
    return int(handler(args))


if __name__ == "__main__":
    raise SystemExit(main())
