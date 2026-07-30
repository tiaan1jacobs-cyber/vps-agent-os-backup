"""Persistent, deterministic intelligence for the TrulyBlue Drive asset library.

The manifest is metadata. This worker fingerprints each file record and only
recomputes its classification when the record changes. No model call is used.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from trulyblue_os.assets import classify_asset

INTELLIGENCE_VERSION = 1
CONTENT_PATH_HINTS = ("posters", "lifestyle", "background", "campaign", "finale video", "trulygroup")
PRODUCT_PATH_HINTS = ("classic range", "italian range", "retro range", "state range", "sunglasses", "new sunnies", "kids", "accessories")


def refresh_asset_intelligence(
    manifest_path: Path | str,
    output_dir: Path | str,
    *,
    force: bool = False,
) -> dict[str, Any]:
    manifest_file = Path(manifest_path)
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    report_path = output / "asset_intelligence.json"
    previous = _read_report(report_path)
    previous_by_id = {str(item.get("id")): item for item in previous.get("assets", []) if item.get("id")}

    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    assets: list[dict[str, Any]] = []
    refreshed = 0
    reused = 0
    for item in manifest:
        if not isinstance(item, dict) or item.get("mimeType", "").endswith("folder"):
            continue
        asset_id = str(item.get("id") or "")
        if not asset_id:
            continue
        fingerprint = _fingerprint(item)
        old = previous_by_id.get(asset_id)
        if not force and old and old.get("fingerprint") == fingerprint:
            assets.append(old)
            reused += 1
            continue
        assets.append(_classify(item, fingerprint))
        refreshed += 1

    report = {
        "status": "complete",
        "intelligence_version": INTELLIGENCE_VERSION,
        "source_manifest": str(manifest_file),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "asset_count": len(assets),
        "refreshed_count": refreshed,
        "reused_count": reused,
        "assets": assets,
        "summary": _summary(assets),
    }
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    (output / "asset_intelligence.md").write_text(_render_markdown(report), encoding="utf-8")
    return {"status": "complete", "report_path": str(report_path), "asset_count": len(assets), "refreshed_count": refreshed, "reused_count": reused, "summary": report["summary"]}


def load_asset_intelligence(path: Path | str) -> dict[str, Any]:
    return _read_report(Path(path))


def _classify(item: dict[str, Any], fingerprint: str) -> dict[str, Any]:
    base = classify_asset(item)
    text = f"{item.get('path', '')} {item.get('name', '')}".lower()
    media_kind = base["media_kind"]
    content_role = _content_role(text, media_kind)
    capabilities = _capabilities(content_role, media_kind)
    return {
        **base,
        "fingerprint": fingerprint,
        "content_role": content_role,
        "content_capabilities": capabilities,
        "recommended_formats": _formats(content_role, media_kind),
        "edit_recipes": _edit_recipes(content_role, media_kind),
        "thumbnail_strategy": "real_video_frame_plus_4x5_profile_cover" if media_kind == "video" else "4x5_profile_cover_and_9x16_story_crop",
        "selection_status": "content_candidate" if content_role != "product_only" else "product_reference",
    }


def _fingerprint(item: dict[str, Any]) -> str:
    raw = "|".join(str(item.get(key, "")) for key in ("id", "name", "mimeType", "modifiedTime", "size", "path"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _content_role(text: str, media_kind: str) -> str:
    if media_kind == "video":
        return "video_content"
    if "lifestyle" in text or "on face" in text or "model" in text or "campaign" in text:
        return "lifestyle_content"
    if "poster" in text or "background" in text or "finale video" in text:
        return "campaign_content"
    if any(term in text for term in ("use", "open", "packaging", "tester", "wipe", "cloth", "clean")):
        return "demonstration_content"
    if any(term in text for term in PRODUCT_PATH_HINTS):
        return "product_only"
    return "content_candidate"


def _capabilities(role: str, media_kind: str) -> list[str]:
    if media_kind == "video":
        return ["reel", "story", "video_cover", "caption_overlay", "clip_selection"]
    if role in {"lifestyle_content", "campaign_content"}:
        return ["feed_post", "carousel", "story", "reel_cover", "overlay_text", "secondary_image_overlap"]
    if role == "demonstration_content":
        return ["carousel", "story_sequence", "reel", "before_after", "step_overlay"]
    if role == "product_only":
        return ["feed_post", "story", "product_detail", "background_composite"]
    return ["feed_post", "story", "reel_cover"]


def _formats(role: str, media_kind: str) -> list[str]:
    if media_kind == "video":
        return ["reel", "story"]
    if role in {"lifestyle_content", "campaign_content"}:
        return ["feed_post", "carousel", "story", "reel_cover"]
    if role == "demonstration_content":
        return ["carousel", "story", "reel"]
    return ["feed_post", "story"]


def _edit_recipes(role: str, media_kind: str) -> list[str]:
    if media_kind == "video":
        return ["extract_best_opening_frame", "create_4x5_profile_cover", "create_9x16_cover", "add_safe_zone_overlay", "trim_to_hook"]
    if role == "lifestyle_content":
        return ["preserve_person_composition", "4x5_crop", "add_small_product_detail_overlap", "safe_zone_hook", "warm_highlight_grade"]
    if role == "campaign_content":
        return ["4x5_crop", "9x16_story_crop", "brand_overlay", "profile_grid_cover"]
    if role == "demonstration_content":
        return ["problem_action_result_sequence", "before_after_layout", "step_overlay", "story_frame_set"]
    return ["4x5_product_crop", "9x16_story_crop", "clean_background_composite", "product_detail_overlay"]


def _summary(assets: list[dict[str, Any]]) -> dict[str, Any]:
    counts: dict[str, int] = {}
    for asset in assets:
        role = str(asset.get("content_role", "unknown"))
        counts[role] = counts.get(role, 0) + 1
    return {"by_content_role": counts, "content_candidates": sum(v for k, v in counts.items() if k != "product_only"), "product_reference": counts.get("product_only", 0)}


def _read_report(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    return payload if isinstance(payload, dict) else {}


def _render_markdown(report: dict[str, Any]) -> str:
    lines = ["# Dave Asset Intelligence", "", f"Source manifest: `{report['source_manifest']}`", f"Assets indexed: {report['asset_count']}", f"Refreshed: {report['refreshed_count']}", f"Reused: {report['reused_count']}", "", "## Content roles", ""]
    for role, count in report.get("summary", {}).get("by_content_role", {}).items():
        lines.append(f"- {role}: {count}")
    lines.extend(["", "## Rule", "", "Unchanged Drive records reuse their stored intelligence; only new or changed records are reclassified.", ""])
    return "\n".join(lines)
