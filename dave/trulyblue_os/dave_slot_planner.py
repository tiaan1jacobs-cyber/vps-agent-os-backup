"""Deterministic two-slot daily Instagram planner."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DEFAULT_SLOTS = [
    {
        "slot_id": "morning_story",
        "time": "08:00",
        "purpose": "daily utility, education or interaction",
        "formats": ["story", "story_sequence"],
        "preferred_roles": ["demonstration_content", "video_content", "campaign_content"],
    },
    {
        "slot_id": "evening_main",
        "time": "18:00",
        "purpose": "reach, lifestyle and product desire",
        "formats": ["reel", "feed_post", "carousel"],
        "preferred_roles": ["video_content", "lifestyle_content", "campaign_content"],
    },
]


def build_slot_plan(
    asset_intelligence: dict[str, Any],
    strategy: dict[str, Any] | None = None,
    *,
    now: datetime | None = None,
) -> dict[str, Any]:
    now = now or datetime.now(timezone.utc)
    strategy = strategy or {}
    learned_format = str(strategy.get("best_format") or "")
    slots = []
    for slot in DEFAULT_SLOTS:
        formats = list(slot["formats"])
        if learned_format and learned_format in formats:
            formats = [learned_format] + [item for item in formats if item != learned_format]
        slots.append({**slot, "formats": formats, "selection_rule": "choose from stored asset intelligence; do not rescan unchanged media"})
    return {
        "status": "complete",
        "created_at": now.isoformat(),
        "cadence": "two_daily_slots",
        "slots": slots,
        "asset_intelligence_count": int(asset_intelligence.get("asset_count", 0)),
        "strategy_source": "current_learning_snapshot" if learned_format else "safe_default_until_account_scan",
        "rules": [
            "One morning Story/Story sequence and one evening main post are the starting cadence.",
            "Prefer content_candidate, lifestyle, demonstration and video assets over product_reference assets.",
            "Do not reuse an asset or product family until the reuse ledger allows it.",
            "Every Reel gets a real profile-grid cover and a 9:16 cover frame.",
        ],
    }


def write_slot_plan(plan: dict[str, Any], output_dir: Path | str) -> str:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    path = output / "slot_plan.json"
    path.write_text(json.dumps(plan, indent=2, sort_keys=True), encoding="utf-8")
    (output / "slot_plan.md").write_text(_render(plan), encoding="utf-8")
    return str(path)


def _render(plan: dict[str, Any]) -> str:
    lines = ["# Dave Slot Plan", "", f"Cadence: {plan['cadence']}", f"Asset intelligence records: {plan['asset_intelligence_count']}", ""]
    for slot in plan["slots"]:
        lines.extend([f"## {slot['slot_id']} — {slot['time']}", f"Purpose: {slot['purpose']}", f"Formats: {', '.join(slot['formats'])}", f"Preferred asset roles: {', '.join(slot['preferred_roles'])}", ""])
    return "\n".join(lines)
