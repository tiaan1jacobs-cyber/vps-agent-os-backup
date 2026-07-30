"""Deterministic next-slot recommendations for approval cards."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from typing import Any

SAST = ZoneInfo("Africa/Johannesburg")


def recommend_schedule(
    *,
    slot_strategy: dict[str, Any],
    index: int,
    now: datetime | None = None,
) -> dict[str, str]:
    now = (now or datetime.now(timezone.utc)).astimezone(SAST)
    slots = slot_strategy.get("slots", []) if isinstance(slot_strategy, dict) else []
    slot_index = index % len(slots) if slots else 0
    day_offset = index // len(slots) if slots else index
    slot = slots[slot_index] if slots else {"slot": "main_post", "format": "reel"}
    time_text = str(slot.get("recommended_time") or ("08:00" if "story" in str(slot.get("slot", "")).lower() else "18:00"))
    try:
        hour, minute = [int(value) for value in time_text.split(":", 1)]
    except ValueError:
        hour, minute = 18, 0
    candidate = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if candidate <= now:
        candidate += timedelta(days=1)
    candidate += timedelta(days=day_offset)
    return {
        "recommended_scheduled_for": candidate.astimezone(timezone.utc).isoformat(),
        "recommended_time_local": candidate.strftime("%A %d %B %Y at %-I:%M %p SAST"),
        "recommendation_reason": "learned_account_window" if slot.get("strategy_source") == "composio_instagram_analytics" else "safe_test_default_until_account_scan",
        "recommended_slot": str(slot.get("slot", "main_post")),
    }
