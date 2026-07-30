from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def build_slot_strategy(analytics: list[dict[str, Any]], *, posts_per_day: int = 2) -> dict[str, Any]:
    best_format = _best_value(analytics, "post_type")
    best_angle = _best_value(analytics, "content_angle")
    best_window = _best_value(analytics, "posting_window") or _best_value(analytics, "best_posting_window")
    measured_source = bool(analytics)
    story_time = "08:00"
    main_time = best_window if _valid_time(best_window) else "18:00"
    slots = [
        {
            "slot": "morning_story",
            "purpose": "daily touchpoint and useful/interactive content",
            "format": "story",
            "recommended_time": story_time,
            "strategy_source": "composio_instagram_analytics" if measured_source else "safe_test_default",
            "asset_roles": ["instagram_content", "product_candidate"],
            "edit_recipe": ["9:16 crop", "short overlay", "poll_or_question", "story_sequence"],
        },
        {
            "slot": "evening_main_post",
            "purpose": "reach and profile-grid growth",
            "format": best_format if best_format in {"reel", "feed_post", "carousel"} else "reel",
            "recommended_time": main_time,
            "strategy_source": "composio_instagram_analytics" if measured_source and _valid_time(best_window) else "safe_test_default",
            "asset_roles": ["instagram_content", "product_candidate"],
            "edit_recipe": ["strong opening frame", "profile_grid cover", "4:5 or 9:16 output", "clear CTA"],
        },
    ][:max(1, min(posts_per_day, 2))]
    return {
        "status": "complete",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "posts_per_day": posts_per_day,
        "strategy_source": "composio_instagram_analytics" if analytics else "fallback_until_account_scan_succeeds",
        "best_format": best_format or "unknown",
        "best_angle": best_angle or "unknown",
        "best_posting_window": best_window or "unknown",
        "slots": slots,
        "rule": "Use current account evidence when available; otherwise use a balanced test mix and do not claim a winner.",
    }


def write_slot_strategy(strategy: dict[str, Any], output_dir: Path | str) -> str:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    path = output / "slot_strategy.json"
    path.write_text(json.dumps(strategy, indent=2, sort_keys=True), encoding="utf-8")
    return str(path)


def _valid_time(value: str) -> bool:
    try:
        hour, minute = [int(part) for part in str(value).split(":", 1)]
        return 0 <= hour <= 23 and 0 <= minute <= 59
    except (TypeError, ValueError):
        return False


def _best_value(rows: list[dict[str, Any]], key: str) -> str:
    totals: dict[str, float] = {}
    counts: dict[str, int] = {}
    for row in rows:
        value = str(row.get(key) or "").strip()
        if not value:
            continue
        score = float(row.get("engagement_rate") or 0)
        totals[value] = totals.get(value, 0.0) + score
        counts[value] = counts.get(value, 0) + 1
    if not totals:
        return ""
    return max(totals, key=lambda value: totals[value] / max(1, counts[value]))
