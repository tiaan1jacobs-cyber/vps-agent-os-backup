from __future__ import annotations

from typing import Any


def score_opportunities(
    opportunities: list[dict[str, Any]],
    market_research: dict[str, Any],
    posting_time_plan: dict[str, Any],
    ai_content_fallback: dict[str, Any],
) -> list[dict[str, Any]]:
    scored = []
    windows = posting_time_plan.get("recommended_windows", ["18:00", "12:30", "09:00"])
    for item in opportunities:
        score = 50
        angle = str(item.get("content_angle", ""))
        format_name = str(item.get("recommended_format", ""))
        category = str(item.get("category", ""))
        if angle in market_research.get("hook_patterns", {}):
            score += 15
        if angle == "outdoor_glare":
            score += 12
        if category == "sunglasses":
            score += 10
        if "reel" in format_name:
            score += 10
        elif format_name == "story":
            score += 4
        if "music" in str(item.get("mood_music_direction", "")).lower() or "mood" in str(item.get("mood_music_direction", "")).lower():
            score += 4

        action = "make_with_existing_asset"
        if ai_content_fallback.get("should_generate_ai_content") and score < 70:
            action = "consider_ai_generated_backup"

        scored.append(
            {
                **item,
                "score": score,
                "best_posting_window": windows[0] if windows else "18:00",
                "backup_windows": windows[1:3],
                "action": action,
            }
        )
    return sorted(scored, key=lambda item: item["score"], reverse=True)


def choose_best_slots(scored_opportunities: list[dict[str, Any]], limit: int = 5) -> list[dict[str, Any]]:
    chosen = []
    for item in scored_opportunities[:limit]:
        chosen.append(
            {
                "asset_name": item.get("asset_name", "Unknown asset"),
                "posting_window": item.get("best_posting_window", "18:00"),
                "score": item.get("score", 0),
                "action": item.get("action", "make_with_existing_asset"),
                "recommended_format": item.get("recommended_format", "unknown"),
            }
        )
    return chosen
