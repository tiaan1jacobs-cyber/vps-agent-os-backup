"""AI stages for Dave's visible research-to-review handoff chain."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from trulyblue_os.dave_ai import AIModelRunner


def _compact(value: Any, depth: int = 0) -> Any:
    if depth > 2:
        return str(value)[:240]
    if isinstance(value, str):
        return value[:500]
    if isinstance(value, list):
        return [_compact(item, depth + 1) for item in value[:12]]
    if isinstance(value, dict):
        keep = ("title", "name", "url", "query", "summary", "pattern", "recommendation", "category", "count", "status")
        keys = [key for key in keep if key in value] or list(value)[:10]
        return {key: _compact(value[key], depth + 1) for key in keys}
    return value


def _source_evidence(items: Any) -> list[dict[str, Any]]:
    if not isinstance(items, list):
        return []
    return [_compact(item) for item in items[:6] if isinstance(item, dict)]


def run_ai_context(
    repo_root: Path | str,
    reports_root: Path | str,
    market_research: dict[str, Any],
    drive_research: dict[str, Any],
) -> tuple[AIModelRunner, dict[str, Any]]:
    root = Path(repo_root)
    reports = Path(reports_root)
    runner = AIModelRunner(root)
    if not runner.enabled:
        return None, {}
    research = runner.run_json(
        "research",
        {
            "source_count": market_research.get("source_count", 0),
            "confidence": market_research.get("confidence", "unknown"),
            "patterns": [_compact(item) for item in market_research.get("patterns", [])[:10]],
            "content_recommendations": [_compact(item) for item in market_research.get("content_recommendations", [])[:10]],
            "source_summaries": _source_evidence(market_research.get("sources", [])),
        },
        output_schema="summary, audience_problems, opportunities, format_recommendations, evidence_gaps, confidence",
    )
    _write(reports / "ai_research" / "latest" / "ai_research.json", research)

    strategy = runner.run_json(
        "strategy",
        {
            "research": _compact(research),
            "learning": _compact(_load_json(reports / "learning_worker" / "latest" / "learning_worker.json")),
            "product_context": _compact(drive_research.get("product_categories", drive_research.get("asset_summary", {}))),
            "business_goal": "Build useful, specific TrulyBlue content with verified products and varied exact assets.",
        },
        output_schema="objective, audience, priority_angles, risks",
    )
    _write(reports / "ai_strategy" / "latest" / "ai_strategy.json", strategy)

    asset_rows = drive_research.get("best_opportunities", []) or drive_research.get("assets", [])
    compact_assets = [
        {key: item.get(key) for key in ("asset_name", "name", "category", "media_kind", "content_role", "traceability", "format_fit") if item.get(key) is not None}
        for item in asset_rows[:5]
        if isinstance(item, dict)
    ]
    known_gaps = drive_research.get("content_gaps", drive_research.get("gaps", []))
    if isinstance(known_gaps, list):
        known_gaps = known_gaps[:10]
    else:
        known_gaps = [str(known_gaps)] if known_gaps else []
    asset_analysis = runner.run_json(
        "asset_analysis",
        {
            "asset_count": drive_research.get("asset_summary", {}).get("total_assets_seen", 0),
            "assets": compact_assets,
            "known_gaps": known_gaps,
        },
        output_schema="selected_assets, gaps, recommendations",
    )
    _write(reports / "ai_asset_analysis" / "latest" / "ai_asset_analysis.json", asset_analysis)

    context = {
        "ai_research": research,
        "ai_strategy": strategy,
        "ai_asset_analysis": asset_analysis,
        "ai_chain": {
            "status": "complete",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "handoffs": [
                "ai_research → ai_strategy",
                "ai_strategy + ai_asset_analysis → deterministic product eligibility and picker",
            ],
        },
    }
    _write(reports / "ai_pipeline" / "latest" / "ai_context.json", context)
    return runner, context


def review_writer_drafts(runner: AIModelRunner | None, reports_root: Path | str, drafts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if runner is None:
        return drafts
    reviewed: list[dict[str, Any]] = []
    for draft in drafts:
        review = runner.run_json(
            "review",
            {
                "asset": {
                    "name": draft.get("asset_name"),
                    "category": draft.get("category"),
                    "media_kind": draft.get("media_kind"),
                    "visual_role": draft.get("visual_role"),
                },
                "product": {
                    "name": draft.get("product_name", draft.get("product_trait", "")),
                    "status": draft.get("product_status", "unknown"),
                    "eligible": draft.get("product_eligible", False),
                },
                "draft": {key: draft.get(key) for key in ("hook", "caption", "cta", "hashtags", "alt_text", "cover_text")},
                "deterministic_quality": draft.get("quality_check", {}),
            },
            output_schema="passed, reasons, required_changes, claim_flags, product_status_ok, asset_match_ok, brand_quality_ok, platform_ok, confidence",
        )
        draft["ai_review"] = review
        if review.get("passed") is False:
            quality = draft.setdefault("quality_check", {"passed": True, "issues": []})
            quality["passed"] = False
            quality.setdefault("issues", []).extend([str(item) for item in review.get("required_changes", [])])
        reviewed.append(draft)
    _write(Path(reports_root) / "ai_review" / "latest" / "ai_review.json", {"status": "complete", "reviews": [d.get("ai_review", {}) for d in reviewed]})
    return reviewed


def _write(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True), encoding="utf-8")


def _load_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (FileNotFoundError, json.JSONDecodeError):
        return {}
