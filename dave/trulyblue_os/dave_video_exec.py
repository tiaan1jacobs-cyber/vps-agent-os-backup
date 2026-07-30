from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any


def execute_reel_plan(plan: dict[str, Any], output_dir: Path | str) -> dict[str, Any]:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    source = Path(plan["source_path"])
    video_path = output / f"{source.stem}_reel.mp4"
    duration = int(plan.get("target_duration_seconds", 3) or 3)
    command = [
        "/opt/homebrew/bin/ffmpeg",
        "-y",
        "-loop",
        "1",
        "-i",
        str(source),
        "-vf",
        "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920",
        "-t",
        str(duration),
        "-r",
        "30",
        "-pix_fmt",
        "yuv420p",
        str(video_path),
    ]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        return {
            "asset_name": plan.get("asset_name", source.name),
            "status": "failed",
            "video_path": str(video_path),
            "edit_mode": plan.get("edit_mode", "unknown"),
            "error": result.stderr.strip(),
        }
    return {
        "asset_name": plan.get("asset_name", source.name),
        "status": "rendered",
        "video_path": str(video_path),
        "edit_mode": plan.get("edit_mode", "unknown"),
    }


def write_reel_execution_report(results: list[dict[str, Any]], output_dir: Path | str) -> dict[str, str]:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    json_path = output / "dave_reel_execution.json"
    markdown_path = output / "dave_reel_execution.md"
    json_path.write_text(json.dumps(results, indent=2, sort_keys=True), encoding="utf-8")
    lines = ["# Dave Reel Execution", ""]
    for item in results:
        lines.append(f"- {item['asset_name']}: {item['status']} -> {item['video_path']}")
    markdown_path.write_text("\n".join(lines), encoding="utf-8")
    return {"json_path": str(json_path), "markdown_path": str(markdown_path)}
