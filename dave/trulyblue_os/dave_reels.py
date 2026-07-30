from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def build_reel_plans(content_batch: list[dict[str, Any]]) -> list[dict[str, Any]]:
    plans = []
    for item in content_batch:
        if item.get("post_type") == "reel":
            plans.append(
                {
                    "asset_name": item["asset_name"],
                    "edit_mode": "video_reel_cut",
                    "target_aspect_ratio": "9:16",
                    "target_duration_seconds": 15,
                    "hook": item["hook"],
                    "cover_text": item["cover_text"],
                    "ffmpeg_command": _ffmpeg_command(item["asset_name"]),
                    "edit_notes": [
                        "Keep the first two seconds visually strong.",
                        "Export vertical Reel framing.",
                        "Use cover text for the opening hook frame.",
                    ],
                }
            )
        elif item.get("generation_mode") == "ai_backup_concept":
            plans.append(
                {
                    "asset_name": item["asset_name"],
                    "edit_mode": "ai_generated_reel_concept",
                    "target_aspect_ratio": "9:16",
                    "target_duration_seconds": 12,
                    "hook": item["hook"],
                    "cover_text": item["cover_text"],
                    "ai_visual_prompt": item.get("ai_visual_prompt", ""),
                    "edit_notes": [
                        "Generate a fresh vertical concept because the asset is weak.",
                        "Use AI visual prompt as the scene guide.",
                    ],
                }
            )
    if not plans and content_batch:
        first = content_batch[0]
        plans.append(
            {
                "asset_name": first["asset_name"],
                "edit_mode": "concept_reel_from_existing_asset",
                "target_aspect_ratio": "9:16",
                "target_duration_seconds": 12,
                "hook": first["hook"],
                "cover_text": first["cover_text"],
                "ai_visual_prompt": first.get("ai_visual_prompt", "Create a vertical Reel concept from the strongest current asset."),
                "edit_notes": [
                    "Build a short Reel concept even when the top asset started as feed/story.",
                    "Use the hook as opening text and the cover text as the first frame.",
                ],
            }
        )
    return plans


def render_reel_plan_markdown(plans: list[dict[str, Any]]) -> str:
    lines = ["# Dave Reel Plan", ""]
    for index, plan in enumerate(plans, start=1):
        lines.append(f"## {index}. {plan['asset_name']}")
        lines.append(f"- Edit mode: {plan['edit_mode']}")
        lines.append(f"- Target ratio: {plan['target_aspect_ratio']}")
        lines.append(f"- Target duration: {plan['target_duration_seconds']}s")
        lines.append(f"- Hook: {plan['hook']}")
        lines.append(f"- Cover text: {plan['cover_text']}")
        if plan.get("ffmpeg_command"):
            lines.append(f"- FFmpeg: `{plan['ffmpeg_command']}`")
        if plan.get("ai_visual_prompt"):
            lines.append(f"- AI visual prompt: {plan['ai_visual_prompt']}")
        for note in plan.get("edit_notes", []):
            lines.append(f"  - {note}")
        lines.append("")
    return "\n".join(lines)


def write_reel_plan_files(plans: list[dict[str, Any]], output_dir: Path | str) -> dict[str, str]:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    json_path = output / "dave_reel_plan.json"
    markdown_path = output / "dave_reel_plan.md"
    json_path.write_text(json.dumps(plans, indent=2, sort_keys=True), encoding="utf-8")
    markdown_path.write_text(render_reel_plan_markdown(plans), encoding="utf-8")
    return {"json_path": str(json_path), "markdown_path": str(markdown_path)}


def _ffmpeg_command(asset_name: str) -> str:
    source = asset_name
    return f"ffmpeg -i {source} -vf \"scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920\" -t 15 -r 30 output_reel.mp4"
