from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from trulyblue_os.media_prep import prepare_image_assets
from trulyblue_os.media_editor import apply_image_edits, apply_video_edits, write_media_edit_report


def build_post_prep_packages(
    writer_summary: dict[str, Any],
    *,
    output_dir: Path | str,
    local_asset_map: dict[str, str] | None = None,
    limit: int = 5,
) -> dict[str, Any]:
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    packages = [
        _build_one_package(draft, root / _safe_stem(str(draft.get("asset_name", f"asset-{index + 1}"))), local_asset_map or {})
        for index, draft in enumerate(writer_summary.get("drafts", [])[:limit])
    ]
    return {
        "worker_name": "post_prep",
        "brand": "TrulyBlue",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "complete",
        "research_run_id": writer_summary.get("research_run_id", ""),
        "package_count": len(packages),
        "packages": packages,
        "next_agent_step": "Send prepared packages to the approval worker.",
    }


def write_post_prep_files(summary: dict[str, Any], output_dir: Path | str) -> dict[str, str]:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    json_path = output / "post_prep.json"
    markdown_path = output / "post_prep.md"
    json_path.write_text(json.dumps(summary, indent=2, sort_keys=True), encoding="utf-8")
    markdown_path.write_text(render_post_prep_markdown(summary), encoding="utf-8")
    return {"json_path": str(json_path), "markdown_path": str(markdown_path)}


def render_post_prep_markdown(summary: dict[str, Any]) -> str:
    lines = [
        "# Dave Post Prep Worker",
        "",
        f"Generated: {summary['created_at']}",
        "",
        f"Packages prepared: {summary['package_count']}",
        "",
        "## Packages",
        "",
    ]
    for index, package in enumerate(summary.get("packages", []), start=1):
        lines.append(f"{index}. **{package['asset_name']}** — {package['status']}")
        lines.append(f"   - Post type: {package['post_type']}")
        lines.append(f"   - Posting window: {package['posting_window']}")
        lines.append(f"   - Package dir: {package['package_dir']}")
        lines.append(f"   - Preview image: {package.get('preview_image_path', '') or 'none'}")
        lines.append(f"   - Local asset: {package.get('local_asset_path', '') or 'not found'}")
        lines.append("")
    lines.extend(["## Next step", "", summary.get("next_agent_step", ""), ""])
    return "\n".join(lines)


def _build_one_package(draft: dict[str, Any], package_dir: Path, local_asset_map: dict[str, str]) -> dict[str, Any]:
    package_dir.mkdir(parents=True, exist_ok=True)
    asset_name = str(draft.get("asset_name", ""))
    raw_local_asset_path = str(local_asset_map.get(asset_name, "")).strip()
    local_asset_path = _exact_local_asset_path(asset_name, raw_local_asset_path)
    preview_image_path = ""
    preview_video_path = ""
    preview_feed_path = ""
    preview_story_path = ""
    source_asset_status = "exact_local_asset_found" if local_asset_path else "missing_exact_local_asset"
    media_outputs: dict[str, Any] = {
        "status": source_asset_status,
        "reason": "exact local asset found" if local_asset_path else "no exact local asset found",
    }
    edit_plan = draft.get("edit_plan") or {}
    media_edit_report_path = ""
    if local_asset_path:
        is_video = Path(local_asset_path).suffix.lower() in {".mp4", ".mov", ".webm", ".m4v"}
        if edit_plan.get("steps"):
            if is_video:
                media_outputs = apply_video_edits(local_asset_path, package_dir / "media", edit_plan)
            else:
                media_outputs = apply_image_edits(local_asset_path, package_dir / "media", edit_plan, str(draft.get("cover_text", "")))
            media_edit_report_path = write_media_edit_report(package_dir, edit_plan, media_outputs)
            if media_outputs.get("status") not in {"edited", "prepared"}:
                media_outputs = prepare_image_assets(local_asset_path, package_dir / "media", str(draft.get("cover_text", "")))
        else:
            media_outputs = prepare_image_assets(local_asset_path, package_dir / "media", str(draft.get("cover_text", "")))
        if media_outputs.get("status") in {"prepared", "edited"}:
            preview_feed_path = str(media_outputs.get("feed_4x5", ""))
            preview_story_path = str(media_outputs.get("story_9x16", ""))
            preview_video_path = str(media_outputs.get("reel_9x16", ""))
            if preview_video_path:
                preview_image_path = ""
            elif str(draft.get("post_type", "")).lower() == "story":
                preview_image_path = preview_story_path or preview_feed_path
            else:
                preview_image_path = preview_feed_path or preview_story_path
    approval_payload = {
        **draft,
        "preview_image_path": preview_image_path,
        "preview_video_path": preview_video_path,
        "preview_feed_path": preview_feed_path,
        "preview_story_path": preview_story_path,
        "local_asset_path": local_asset_path,
        "source_asset_status": source_asset_status,
        "media_edit_report_path": media_edit_report_path,
        "media_edit_applied_steps": media_outputs.get("applied_steps", []),
    }
    package = {
        "asset_name": asset_name or "Unknown asset",
        "post_type": str(draft.get("post_type", "feed_post")),
        "posting_window": str(draft.get("posting_window", "18:00")),
        "status": "ready_for_approval" if draft.get("quality_check", {}).get("passed") else "failed_quality",
        "package_dir": str(package_dir),
        "local_asset_path": local_asset_path,
        "preview_image_path": preview_image_path,
        "preview_video_path": preview_video_path,
        "preview_feed_path": preview_feed_path,
        "preview_story_path": preview_story_path,
        "source_asset_status": source_asset_status,
        "media_outputs": media_outputs,
        "approval_payload": approval_payload,
    }
    (package_dir / "approval_payload.json").write_text(json.dumps(approval_payload, indent=2, sort_keys=True), encoding="utf-8")
    (package_dir / "caption.txt").write_text(str(draft.get("caption", "")), encoding="utf-8")
    (package_dir / "hashtags.txt").write_text(" ".join(draft.get("hashtags", [])), encoding="utf-8")
    (package_dir / "alt_text.txt").write_text(str(draft.get("alt_text", "")), encoding="utf-8")
    return package


def _safe_stem(name: str) -> str:
    stem = Path(name).stem or "asset"
    cleaned = "".join(char if char.isalnum() or char in {"-", "_"} else "-" for char in stem)
    return cleaned.strip("-") or "asset"


def _exact_local_asset_path(asset_name: str, local_asset_path: str) -> str:
    if not asset_name or not local_asset_path:
        return ""
    path = Path(local_asset_path).expanduser()
    if not path.exists():
        return ""
    if path.name.casefold() != Path(asset_name).name.casefold():
        return ""
    return str(path)
