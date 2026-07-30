from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from trulyblue_os.media_editor import build_media_edit_plan


def build_edit_plans(
    content_picker_summary: dict[str, Any],
    market_research: dict[str, Any],
    *,
    limit: int = 5,
) -> dict[str, Any]:
    picker_input = market_research.get("content_picker_input", {})
    plans = [_build_one_plan(item, picker_input) for item in content_picker_summary.get("chosen_assets", [])[:limit]]
    return {
        "worker_name": "edit_planner",
        "brand": "TrulyBlue",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "complete",
        "research_run_id": content_picker_summary.get("research_run_id", ""),
        "chosen_asset_count": len(plans),
        "editing_moves": picker_input.get("editing_moves", []),
        "edit_plans": plans,
        "next_agent_step": "Send edit plans to the writer worker.",
    }


def write_edit_plan_files(summary: dict[str, Any], output_dir: Path | str) -> dict[str, str]:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    json_path = output / "edit_planner.json"
    markdown_path = output / "edit_planner.md"
    json_path.write_text(json.dumps(summary, indent=2, sort_keys=True), encoding="utf-8")
    markdown_path.write_text(render_edit_plan_markdown(summary), encoding="utf-8")
    return {"json_path": str(json_path), "markdown_path": str(markdown_path)}


def render_edit_plan_markdown(summary: dict[str, Any]) -> str:
    lines = [
        "# Dave Edit Planner",
        "",
        f"Generated: {summary['created_at']}",
        "",
        f"Chosen assets planned: {summary['chosen_asset_count']}",
        f"Shared editing moves: {', '.join(summary.get('editing_moves', [])) or 'none'}",
        "",
        "## Edit plans",
        "",
    ]
    for index, plan in enumerate(summary.get("edit_plans", []), start=1):
        lines.append(f"{index}. **{plan['asset_name']}** — {plan['edit_mode']}")
        lines.append(f"   - Ratio: {plan['target_aspect_ratio']}")
        lines.append(f"   - Duration: {plan['target_duration_seconds']}s")
        lines.append(f"   - Hook: {plan['hook']}")
        lines.append(f"   - Cover text: {plan['cover_text']}")
        lines.append(f"   - Music: {plan['music_direction']}")
        lines.append(f"   - Editing moves: {', '.join(plan.get('editing_moves', []))}")
        lines.append(f"   - Shot plan: {' | '.join(plan.get('shot_plan', []))}")
    lines.extend(["", "## Next step", "", summary.get("next_agent_step", ""), ""])
    return "\n".join(lines)


def _build_one_plan(item: dict[str, Any], picker_input: dict[str, Any]) -> dict[str, Any]:
    angle = str(item.get("content_angle", ""))
    fmt = str(item.get("planned_format") or item.get("recommended_format", ""))
    media_name = str(item.get("asset_name", ""))
    planned_slot = str(item.get("planned_slot", ""))
    is_story = "story" in planned_slot.lower() or fmt.lower() == "story"
    is_reel = ("reel" in fmt.lower() or media_name.lower().endswith((".mp4", ".mov", ".webm"))) and not is_story
    return {
        **item,
        "edit_mode": "video_reel_cut" if is_reel else "story_cover_refresh",
        "media_edit_plan": build_media_edit_plan(
            media_name,
            str(item.get("media_kind", "image")),
            angle=angle,
            is_reel=is_reel,
        ),
        "target_aspect_ratio": "9:16",
        "target_duration_seconds": 15 if is_reel else 7,
        "hook": _hook_for(angle),
        "cover_text": _cover_text_for(angle),
        "music_direction": str(item.get("mood_music_direction", "")).strip() or "clean, modern product mood",
        "editing_moves": list(dict.fromkeys([*item.get("edit_recipe", []), *picker_input.get("editing_moves", []), *_format_specific_moves(is_reel)])),
        "shot_plan": _shot_plan_for(angle, is_reel),
        "writer_brief": _writer_brief(item),
    }


def _hook_for(angle: str) -> str:
    if angle == "outdoor_glare":
        return "Bright day out? Let your frames do more."
    if angle == "eyewear_care":
        return "Smudged lenses again?"
    if angle == "screen_comfort":
        return "Long screen day again?"
    return "A smarter eyewear moment starts here."


def _cover_text_for(angle: str) -> str:
    if angle == "outdoor_glare":
        return "SUN READY"
    if angle == "eyewear_care":
        return "CLEAR LENSES"
    if angle == "screen_comfort":
        return "SCREEN RELIEF"
    return "FRESH LOOK"


def _format_specific_moves(is_reel: bool) -> list[str]:
    if is_reel:
        return ["add_pattern_interrupt_open", "hold_product_closeup", "end_on_cta_frame"]
    return ["add_cover_text_overlay", "use_clean_product_crop"]


def _shot_plan_for(angle: str, is_reel: bool) -> list[str]:
    if angle == "outdoor_glare":
        plan = [
            "Open with bright outdoor glare problem shot.",
            "Cut to frame-on-face confidence moment.",
            "Finish on product close-up with CTA frame.",
        ]
    elif angle == "eyewear_care":
        plan = [
            "Show smudged lens frustration first.",
            "Reveal wipe or cleaning action quickly.",
            "End on clean lens result and add-on CTA.",
        ]
    else:
        plan = [
            "Open on the main pain or style moment.",
            "Show the product solution clearly.",
            "Close with a branded CTA frame.",
        ]
    if not is_reel:
        return plan[:2] + ["Hold a readable cover frame for story/feed export."]
    return plan


def _writer_brief(item: dict[str, Any]) -> str:
    return (
        f"Write captions and CTA variants for {item.get('asset_name', 'this asset')} "
        f"using the {item.get('content_angle', 'main')} angle and the CTA direction: {item.get('cta_direction', '')}"
    )
