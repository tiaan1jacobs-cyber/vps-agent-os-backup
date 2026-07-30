#!/usr/bin/env python3
"""One-command full Dave safe local pipeline.

Runs the entire safe local chain without asking for anything:

    research worker -> source/asset analyser brief -> content picker
        -> edit planner -> writer -> post prep (real media editor)
        -> approval cards

Live posting still requires explicit approval; this script never posts.

Usage:
    PYTHONPATH=. python3 scripts/run_dave_full_cycle.py
    PYTHONPATH=. python3 scripts/run_dave_full_cycle.py --limit 5 --no-research

Exit code is 0 on success, non-zero on a repo-local blocker (missing research.json
or research_brief.json, or no usable assets).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from trulyblue_os.runtime_paths import python_executable


def _maybe_research(repo_root: Path, skip_research: bool, *, use_apify: bool) -> dict | None:
    if skip_research:
        return None
    from trulyblue_os.market_research import fetch_bing_html
    from trulyblue_os.dave_research_worker import run_research_worker

    return run_research_worker(
        db_path=repo_root / "data" / "trulyblue.sqlite",
        output_dir=repo_root / "reports" / "market_research" / "latest",
        fetcher=fetch_bing_html,
        max_results_per_query=3,
        use_composio_social=True,
        use_composio_drive=True,
        use_apify_social=use_apify,
    )


def _research_brief(repo_root: Path, skip_brief: bool) -> dict:
    if skip_brief and (repo_root / "reports" / "research" / "latest" / "research_brief.json").exists():
        return {
            "status": "research_brief_skipped",
            "json_path": "reports/research/latest/research_brief.json",
            "markdown_path": "reports/research/latest/research_brief.md",
        }
    import subprocess

    manifest = repo_root / "data" / "drive_cache" / "fbi_trulyblue_composio_manifest.json"
    if not manifest.exists():
        manifest = repo_root / "data" / "drive_cache" / "fbi_trulyblue_manifest.json"
    cmd = [
        python_executable(repo_root),
        str(repo_root / "scripts" / "run_research_brief.py"),
        "--manifest",
        str(manifest),
        "--output",
        "reports/research/latest",
        "--limit",
        "16",
    ]
    completed = subprocess.run(cmd, cwd=str(repo_root), env={"PYTHONPATH": str(repo_root), "PATH": __import__("os").environ.get("PATH", "")}, capture_output=True, text=True)
    if completed.returncode != 0:
        print("research_brief_failed", completed.stderr[-1000:], file=sys.stderr)
        raise SystemExit(completed.returncode)
    return json.loads(completed.stdout)


def _asset_intelligence(repo_root: Path) -> dict:
    from trulyblue_os.dave_asset_intelligence import refresh_asset_intelligence

    manifest = repo_root / "data" / "drive_cache" / "fbi_trulyblue_composio_manifest.json"
    if not manifest.exists():
        manifest = repo_root / "data" / "drive_cache" / "fbi_trulyblue_manifest.json"
    return refresh_asset_intelligence(manifest, repo_root / "reports" / "asset_intelligence" / "latest")


def _draft_cycle(repo_root: Path, limit: int) -> dict:
    from trulyblue_os.dashboard_api import run_safe_draft_cycle

    return run_safe_draft_cycle(
        db_path=repo_root / "data" / "trulyblue.sqlite",
        reports_root=repo_root / "reports",
        limit=limit,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Dave's full safe local pipeline in one command.")
    parser.add_argument("--limit", type=int, default=5, help="How many approval cards to create.")
    parser.add_argument("--no-research", action="store_true", help="Skip the research worker and reuse the latest market_research.json.")
    parser.add_argument("--no-brief", action="store_true", help="Skip rebuilding research_brief.json if it already exists.")
    parser.add_argument("--use-apify", action="store_true", help="Read-only Instagram research via Apify MCP during the research step.")
    args = parser.parse_args()

    repo_root = Path(__file__).resolve().parent.parent

    research_written = _maybe_research(repo_root, args.no_research, use_apify=args.use_apify)
    brief_written = _research_brief(repo_root, args.no_brief)
    asset_intelligence = _asset_intelligence(repo_root)
    from trulyblue_os.dave_slot_planner import build_slot_plan, write_slot_plan
    slot_plan = build_slot_plan(asset_intelligence)
    write_slot_plan(slot_plan, repo_root / "reports" / "strategy" / "latest")
    draft = _draft_cycle(repo_root, args.limit)

    picker_json = json.loads((repo_root / "reports" / "content_picker" / "latest" / "content_picker.json").read_text())

    result = {
        "status": "complete",
        "publish_mode": draft.get("publish_mode", "dry_run_only"),
        "message": draft.get("message", ""),
        "research": research_written,
        "research_brief": brief_written,
        "drive_refresh": draft.get("drive_refresh", {}),
        "asset_intelligence": asset_intelligence,
        "slot_plan": slot_plan,
        "content_picker": {
            "asset_pool_count": picker_json.get("asset_pool_count"),
            "lifestyle_pool_count": picker_json.get("lifestyle_pool_count"),
            "lifestyle_gap": picker_json.get("lifestyle_gap"),
            "chosen_assets": [asset.get("asset_name") for asset in picker_json.get("chosen_assets", [])],
        },
        "draft_count": draft.get("draft_count"),
        "package_count": draft.get("package_count"),
        "approval_count": draft.get("approval_count"),
        "approval_json": draft.get("approval_json"),
        "approval_html": draft.get("approval_html"),
        "learning_json": draft.get("learning_json"),
        "prompt_improver_json": draft.get("prompt_improver_json"),
        "next_step": draft.get("next_step"),
    }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
