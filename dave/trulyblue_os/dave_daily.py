from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from trulyblue_os.approval import sync_approval_cards
from trulyblue_os.dave_approval import build_approval_cards, write_approval_dashboard
from trulyblue_os.dave_content import generate_content_batch
from trulyblue_os.dave_learning import build_learning_summary, write_learning_report
from trulyblue_os.dave_meta import build_meta_publish_payloads, write_meta_publish_payloads
from trulyblue_os.dave_posting import build_publish_queue, write_publish_queue
from trulyblue_os.dave_reels import build_reel_plans, write_reel_plan_files
from trulyblue_os.dave_scorer import choose_best_slots, score_opportunities
from trulyblue_os.dave_video_exec import execute_reel_plan, write_reel_execution_report
from trulyblue_os.db import init_db

DEFAULT_TEST_WINDOWS = ["09:00", "12:30", "18:00"]


def adjust_posting_times(analytics: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Recommend posting windows from analytics, or safe testing windows if none exist."""
    analytics = analytics or []
    if not analytics:
        return {
            "mode": "exploration",
            "recommended_windows": DEFAULT_TEST_WINDOWS,
            "reason": "No past post analytics yet, so Dave tests morning, midday, and evening windows.",
            "can_change_posting_times": True,
        }

    scores: dict[str, list[float]] = defaultdict(list)
    for item in analytics:
        posted_at = str(item.get("posted_at", ""))
        hour = _hour_window(posted_at)
        if not hour:
            continue
        engagement = float(item.get("engagement_rate", 0) or 0)
        saves = float(item.get("saves", 0) or 0) * 0.002
        scores[hour].append(engagement + saves)

    ranked = sorted(scores, key=lambda hour: sum(scores[hour]) / len(scores[hour]), reverse=True)
    return {
        "mode": "analytics_adjusted" if ranked else "exploration",
        "recommended_windows": ranked[:3] or DEFAULT_TEST_WINDOWS,
        "reason": "Dave promotes times that produced stronger engagement/saves and demotes weaker times.",
        "can_change_posting_times": True,
    }


def research_accuracy_plan(market_research: dict[str, Any]) -> dict[str, Any]:
    source_count = int(market_research.get("source_count", 0) or 0)
    return {
        "cadence": "weekly_plus_before_campaigns",
        "minimum_sources": max(4, source_count),
        "quality_checks": [
            "refresh competitor/source list",
            "separate real source evidence from starter assumptions",
            "prefer recent sources before campaign creation",
            "store source URLs in the report so Tiaan can inspect them",
        ],
        "accuracy_rule": "Dave should update research before important campaigns and should not rely forever on old patterns.",
    }


def editing_capabilities() -> dict[str, Any]:
    return {
        "can_prepare_visuals": True,
        "image_resize": True,
        "story_feed_square_exports": True,
        "cover_text_planning": True,
        "video_reel_cut_plan": True,
        "subtitle_plan": True,
        "music_mood_selection": True,
        "current_limit": "Video editing and fully designed AI visuals are planned capabilities; image resizing already works.",
    }


def build_ai_content_fallback_plan(remaining_usable_assets: int, recent_performance: str = "unknown") -> dict[str, Any]:
    should_generate = remaining_usable_assets < 5 or recent_performance in {"weak", "declining"}
    return {
        "should_generate_ai_content": should_generate,
        "reason": "Use AI-generated concepts when Drive assets run low or recent content performs weakly.",
        "allowed_generation_types": [
            "fully_ai_generated_concepts",
            "ai_background_or_scene_ideas",
            "ai_hook_variations",
            "ai_caption_variations",
            "ai_reel_script_variations",
        ],
        "approval_required": True,
        "brand_safety_rule": "AI-generated content must still pass brand checks and approval before posting.",
    }


def build_dave_daily_plan(
    market_research: dict[str, Any],
    drive_research: dict[str, Any],
    *,
    analytics: list[dict[str, Any]] | None = None,
    remaining_usable_assets: int | None = None,
    recent_performance: str = "unknown",
) -> dict[str, Any]:
    total_assets = drive_research.get("asset_summary", {}).get("total_assets_seen", 0)
    remaining = remaining_usable_assets if remaining_usable_assets is not None else int(total_assets or 0)
    posting_time_plan = adjust_posting_times(analytics)
    ai_fallback = build_ai_content_fallback_plan(remaining, recent_performance)
    scored = score_opportunities(drive_research.get("best_opportunities", [])[:8], market_research, posting_time_plan, ai_fallback)
    generated_content = generate_content_batch(scored, {"market_recommendations": market_research.get("content_recommendations", []), "ai_content_fallback": ai_fallback}, limit=5)
    approval_cards = build_approval_cards(generated_content)
    publish_queue = build_publish_queue(approval_cards, platform="instagram", publish_mode="dry_run")
    meta_publish_payloads = build_meta_publish_payloads(publish_queue, ig_user_id="dry-run-ig-user")
    reel_plans = build_reel_plans(generated_content)
    learning_summary = build_learning_summary(analytics or [])
    return {
        "marketer_name": "Dave",
        "brand": "TrulyBlue",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "daily_plan_created",
        "next_run_steps": [
            "scan_drive_changes",
            "refresh_market_research_if_due",
            "score_content_opportunities",
            "generate_or_edit_drafts",
            "prepare_media",
            "create_approval_cards",
            "wait_for_posting_approval",
            "adjust_next_posting_times_from_analytics",
        ],
        "posting_time_plan": posting_time_plan,
        "research_accuracy_plan": research_accuracy_plan(market_research),
        "editing_capabilities": editing_capabilities(),
        "ai_content_fallback": ai_fallback,
        "market_recommendations": market_research.get("content_recommendations", []),
        "drive_asset_summary": drive_research.get("asset_summary", {}),
        "top_opportunities": drive_research.get("best_opportunities", [])[:8],
        "scored_opportunities": scored,
        "best_slots": choose_best_slots(scored, limit=5),
        "generated_content": generated_content,
        "approval_cards": approval_cards,
        "publish_queue": publish_queue,
        "meta_publish_payloads": meta_publish_payloads,
        "reel_plans": reel_plans,
        "learning_summary": learning_summary,
        "approval_rule": "Dave may research, plan, generate, edit, and schedule drafts automatically; live posting still needs approval.",
    }


def render_dave_daily_markdown(plan: dict[str, Any]) -> str:
    lines = [
        "# Dave Daily Run",
        "",
        f"Generated: {plan['created_at']}",
        "",
        "## What Dave can do automatically now",
        "",
        "- Research market/content patterns on a schedule.",
        "- Change recommended posting times from analytics.",
        "- Prepare/edit image formats and plan video/Reel edits.",
        "- Suggest AI-generated content when assets run low or content performs badly.",
        "- Build approval-ready work; posting still waits for approval.",
        "",
        "## Posting time plan",
        "",
        f"Mode: {plan['posting_time_plan']['mode']}",
        f"Recommended windows: {', '.join(plan['posting_time_plan']['recommended_windows'])}",
        f"Reason: {plan['posting_time_plan']['reason']}",
        "",
        "## Research accuracy plan",
        "",
        f"Cadence: {plan['research_accuracy_plan']['cadence']}",
        f"Minimum sources: {plan['research_accuracy_plan']['minimum_sources']}",
    ]
    for check in plan["research_accuracy_plan"]["quality_checks"]:
        lines.append(f"- {check}")
    lines.extend(["", "## Editing capabilities", ""])
    for name, enabled in plan["editing_capabilities"].items():
        lines.append(f"- {name}: {enabled}")
    lines.extend(["", "## AI-generated content fallback", ""])
    fallback = plan["ai_content_fallback"]
    lines.append(f"Should generate AI content: {fallback['should_generate_ai_content']}")
    lines.append(f"Reason: {fallback['reason']}")
    lines.append(f"Allowed types: {', '.join(fallback['allowed_generation_types'])}")
    lines.extend(["", "## Top opportunities Dave will work from", ""])
    for index, opportunity in enumerate(plan["top_opportunities"], start=1):
        lines.append(f"{index}. **{opportunity.get('asset_name', 'Unknown asset')}** — {opportunity.get('content_angle', 'unknown angle')}")
    lines.extend(["", "## Best scored slots", ""])
    for slot in plan.get("best_slots", []):
        lines.append(
            f"- **{slot['asset_name']}** at {slot['posting_window']} ({slot['recommended_format']}, score {slot['score']}, action: {slot['action']})"
        )
    lines.extend(["", "## Generated content ideas", ""])
    for card in plan.get("generated_content", []):
        lines.append(f"- **{card['asset_name']}**: {card['hook']} | CTA: {card['cta']} | Mode: {card['generation_mode']}")
    lines.extend(["", "## Approval queue", ""])
    for card in plan.get("approval_cards", []):
        lines.append(f"- **{card['asset_name']}**: {card['status']} | Actions: approve / reject / request_change")
    lines.extend(["", "## Publish queue", ""])
    if plan.get("publish_queue"):
        for item in plan["publish_queue"]:
            lines.append(f"- **{item['asset_name']}** → {item['platform']} ({item['publish_mode']}) at {item['posting_window']}")
    else:
        lines.append("- No approved posts are ready to send yet.")
    lines.extend(["", "## Meta dry-run payloads", ""])
    if plan.get("meta_publish_payloads"):
        for item in plan["meta_publish_payloads"]:
            lines.append(f"- **{item['asset_name']}** → {item['endpoint']} ({item['publish_state']})")
    else:
        lines.append("- No Meta payloads yet because nothing is approved.")
    lines.extend(["", "## Reel / video edit plans", ""])
    for reel in plan.get("reel_plans", []):
        lines.append(f"- **{reel['asset_name']}**: {reel['edit_mode']} | {reel['target_aspect_ratio']} | {reel['target_duration_seconds']}s")
    lines.extend(["", "## Learning summary", ""])
    learning = plan.get("learning_summary", {})
    lines.append(f"Best posting window: {learning.get('best_posting_window', 'unknown')}")
    lines.append(f"Best format: {learning.get('best_format', 'unknown')}")
    lines.append(f"Best angle: {learning.get('best_angle', 'unknown')}")
    for item in learning.get("next_changes", []):
        lines.append(f"- {item}")
    lines.extend(["", "## Next automatic run steps", ""])
    for step in plan["next_run_steps"]:
        lines.append(f"- {step}")
    lines.extend(["", "## Safety", "", plan["approval_rule"], ""])
    return "\n".join(lines)


def write_dave_daily_run(
    plan: dict[str, Any],
    output_dir: Path | str,
    *,
    workflow_db_path: Path | str | None = None,
) -> dict[str, str]:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    run_plan = dict(plan)
    run_id = str(run_plan.get("created_at") or output.name)
    if workflow_db_path is not None:
        run_plan["approval_cards"] = _persist_approval_cards(run_plan.get("approval_cards", []), workflow_db_path, run_id)
    json_path = output / "dave_daily_plan.json"
    markdown_path = output / "dave_daily_run.md"
    approval_dir = output / "approval_dashboard"
    approval_written = write_approval_dashboard(run_plan.get("approval_cards", []), approval_dir)
    reel_execution_written = _write_reel_preview_outputs(approval_dir)
    if workflow_db_path is not None:
        cards_with_video = json.loads(Path(approval_written["json_path"]).read_text(encoding="utf-8"))
        run_plan["approval_cards"] = _persist_approval_cards(cards_with_video, workflow_db_path, run_id)
        approval_written = write_approval_dashboard(run_plan.get("approval_cards", []), approval_dir)
    publish_written = write_publish_queue(run_plan.get("publish_queue", []), output / "publish_queue")
    meta_written = write_meta_publish_payloads(run_plan.get("meta_publish_payloads", []), output / "meta_publish")
    reel_written = write_reel_plan_files(run_plan.get("reel_plans", []), output / "reel_plan")
    learning_written = write_learning_report(run_plan.get("learning_summary", {}), output / "learning_report")
    json_path.write_text(json.dumps(run_plan, indent=2, sort_keys=True), encoding="utf-8")
    markdown_path.write_text(render_dave_daily_markdown(run_plan), encoding="utf-8")
    return {
        "json_path": str(json_path),
        "markdown_path": str(markdown_path),
        "approval_json_path": approval_written["json_path"],
        "html_path": approval_written["html_path"],
        "publish_json_path": publish_written["json_path"],
        "publish_markdown_path": publish_written["markdown_path"],
        "meta_json_path": meta_written["json_path"],
        "meta_markdown_path": meta_written["markdown_path"],
        "reel_json_path": reel_written["json_path"],
        "reel_markdown_path": reel_written["markdown_path"],
        "reel_execution_json_path": reel_execution_written["json_path"],
        "reel_execution_markdown_path": reel_execution_written["markdown_path"],
        "learning_json_path": learning_written["json_path"],
        "learning_markdown_path": learning_written["markdown_path"],
        "workflow_db_path": str(workflow_db_path) if workflow_db_path is not None else "",
    }


def _persist_approval_cards(cards: list[dict[str, Any]], workflow_db_path: Path | str, run_id: str) -> list[dict[str, Any]]:
    db_path = Path(workflow_db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    try:
        init_db(conn)
        return sync_approval_cards(conn, cards, run_id=run_id)
    finally:
        conn.close()


def _write_reel_preview_outputs(approval_dir: Path) -> dict[str, str]:
    approval_json_path = approval_dir / "approval_cards.json"
    if not approval_json_path.exists():
        return write_reel_execution_report([], approval_dir / "reel_preview")
    cards = json.loads(approval_json_path.read_text(encoding="utf-8"))
    results = []
    updated = False
    for card in cards:
        image_path = card.get("preview_image_path")
        if card.get("preview_video_path") or not image_path:
            continue
        result = execute_reel_plan(
            {
                "asset_name": card.get("asset_name", "preview"),
                "source_path": image_path,
                "edit_mode": "approval_dashboard_preview_reel",
                "target_aspect_ratio": "9:16",
                "target_duration_seconds": 3,
                "hook": card.get("hook", ""),
                "cover_text": card.get("cover_text", ""),
            },
            approval_dir / "reel_preview" / "video",
        )
        results.append(result)
        if result.get("status") == "rendered":
            card["preview_video_path"] = result["video_path"]
            updated = True
        break
    written = write_reel_execution_report(results, approval_dir / "reel_preview")
    if updated:
        write_approval_dashboard(cards, approval_dir)
    return written


def _hour_window(posted_at: str) -> str:
    if not posted_at or "T" not in posted_at:
        return ""
    hour_minute = posted_at.split("T", 1)[1][:5]
    return hour_minute if len(hour_minute) == 5 else ""
