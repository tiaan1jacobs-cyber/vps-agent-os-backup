from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from trulyblue_os.media_prep import _load_pillow, _cover_crop

ASSET_EDITOR_AGENT_PROMPT = """You are Dave's Asset Editor for TrulyBlue.

Your job:
Take each chosen image/video asset and transform it into a polished, platform-ready post.

For every asset you must decide and execute:
1. Enhancement: upscale resolution to 1080px minimum, sharpen, adjust brightness/contrast/saturation.
2. Crop/reframe: choose the best aspect ratio for the post type (4:5 for feed, 9:16 for story/reel cover, 1:1 for square). Center on the most visually interesting part of the product, not just the center of the frame.
3. Color treatment: apply a subtle warm or cool grade depending on product category. Sunglasses get warm/sunny treatment. Reading glasses get cool/clean treatment. Accessories get neutral/bright treatment. Lifestyle gets moody/contrasted treatment.
4. Cover text overlay: place the hook text as a clean overlay on the cover frame if the post type needs it.
5. Output: save the final 4:5 feed image, 9:16 story/cover image, and 1:1 square image. For videos, save a thumbnail/cover frame plus note the clip plan.

Rules:
- Never modify the original source file.
- Always output Instagram-resolution images (1080px on the long edge minimum).
- If the source image is too small to upscale cleanly, note it as a blocker but still produce the best possible version.
- If the source is a flat product shot with no person wearing it, note that a lifestyle/person-wearing version would perform better and mark it as a content gap.
- Do not fabricate or add elements that are not in the original image. Only crop, resize, adjust brightness/contrast/saturation, and overlay text.

Output:
Write the transformed images to the package directory. Write an edit_summary.json and edit_summary.md with what was done, what could not be done, and the final paths.
"""

EDIT_MOVES_BY_CATEGORY = {
    "sunglasses": [
        "warm_color_grade",
        "boost_saturation_slightly",
        "center_on_frame_shape",
        "ensure_1080px_output",
    ],
    "reading_glasses": [
        "cool_clean_color_grade",
        "slight_contrast_boost",
        "center_on_lens_detail",
        "ensure_1080px_output",
    ],
    "accessory": [
        "neutral_bright_grade",
        "boost_sharpness",
        "tight_crop_on_product",
        "ensure_1080px_output",
    ],
    "lifestyle_style": [
        "moody_contrasted_grade",
        "warm_highlight_boost",
        "crop_for_drama",
        "ensure_1080px_output",
    ],
    "kids_glasses": [
        "warm_friendly_grade",
        "boost_brightness",
        "center_on_child_frame",
        "ensure_1080px_output",
    ],
}

CONTENT_GAP_NOTE = (
    "This is a flat product image. A lifestyle shot of someone wearing the product "
    "would likely perform better on Instagram. Consider shooting or sourcing a "
    "person-wearing version for future content."
)


def build_asset_editor_summary(
    post_prep_summary: dict[str, Any],
    *,
    limit: int = 5,
) -> dict[str, Any]:
    edits = [
        _build_one_edit(package, index)
        for index, package in enumerate(post_prep_summary.get("packages", [])[:limit])
    ]
    return {
        "worker_name": "asset_editor",
        "brand": "TrulyBlue",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "complete",
        "research_run_id": post_prep_summary.get("research_run_id", ""),
        "edit_count": len(edits),
        "edits": edits,
        "next_agent_step": "Send edited assets back to approval cards for final review.",
    }


def _build_one_edit(package: dict[str, Any], index: int) -> dict[str, Any]:
    asset_name = str(package.get("asset_name", ""))
    local_path = str(package.get("local_asset_path", ""))
    preview_path = str(package.get("preview_image_path", ""))
    package_dir = Path(package.get("package_dir", ""))

    category = _infer_category_from_asset(asset_name)
    edit_moves = EDIT_MOVES_BY_CATEGORY.get(category, EDIT_MOVES_BY_CATEGORY["reading_glasses"])
    is_flat_product = _is_likely_flat_product(asset_name)

    source = local_path or preview_path
    if Path(source).suffix.lower() in {".mp4", ".mov", ".webm", ".m4v"}:
        edit_result = _apply_video_edits(source, package_dir, category, index)
    else:
        edit_result = _apply_image_edits(source, package_dir, category, index)

    return {
        "asset_name": asset_name,
        "category": category,
        "source_path": local_path or preview_path,
        "edit_moves": edit_moves,
        "edit_mode": "image_transform" if edit_result.get("status") == "edited" else "no_source",
        "enhanced_feed_path": edit_result.get("feed_4x5", ""),
        "enhanced_story_path": edit_result.get("story_9x16", ""),
        "enhanced_square_path": edit_result.get("square_1x1", ""),
        "enhancement_applied": edit_result.get("enhancements", []),
        "color_treatment": edit_result.get("color_treatment", ""),
        "resolution_note": edit_result.get("resolution_note", ""),
        "content_gap": CONTENT_GAP_NOTE if is_flat_product else "",
        "status": edit_result.get("status", "no_source"),
        "blockers": edit_result.get("blockers", []),
    }


def _apply_video_edits(source_path: str, package_dir: Path, category: str, index: int) -> dict[str, Any]:
    if not source_path or not Path(source_path).exists():
        return {"status": "no_source", "blockers": ["source video not found"]}
    media_dir = package_dir / "media_edited"
    media_dir.mkdir(parents=True, exist_ok=True)
    thumbnail = media_dir / "source_cover.jpg"
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-ss", "00:00:01", "-i", source_path, "-frames:v", "1", str(thumbnail)],
            check=True,
            capture_output=True,
            text=True,
        )
    except (OSError, subprocess.CalledProcessError) as exc:
        return {"status": "blocked", "blockers": [f"could not extract video cover frame: {exc}"]}
    image_result = _apply_image_edits(str(thumbnail), package_dir, category, index)
    if image_result.get("status") in {"edited", "prepared"}:
        image_result["video_path"] = source_path
        image_result["video_cover_path"] = str(thumbnail)
        image_result["edit_mode"] = "video_cover_frame"
    return image_result


def _apply_image_edits(
    source_path: str,
    package_dir: Path,
    category: str,
    index: int,
) -> dict[str, Any]:
    if not source_path or not Path(source_path).exists():
        return {"status": "no_source", "blockers": ["source image not found"]}

    Image, ImageEnhance, ImageFilter = _load_image_tools()
    source = Path(source_path)
    media_dir = package_dir / "media_edited"
    media_dir.mkdir(parents=True, exist_ok=True)

    enhancements: list[str] = []
    blockers: list[str] = []

    with Image.open(source) as original:
        original = original.convert("RGB")
        width, height = original.size

        if width < 1080 and height < 1080:
            scale = max(1080 / width, 1080 / height)
            new_w = int(width * scale)
            new_h = int(height * scale)
            original = original.resize((new_w, new_h), Image.LANCZOS)
            enhancements.append(f"upscaled from {width}x{height} to {new_w}x{new_h}")
        else:
            enhancements.append(f"source resolution {width}x{height} already at or above 1080px")

        brightness_factor, contrast_factor, saturation_factor, color_name = _color_params(category)

        enhanced = original
        if brightness_factor != 1.0:
            enhancer = ImageEnhance.Brightness(enhanced)
            enhanced = enhancer.enhance(brightness_factor)
            enhancements.append(f"brightness {brightness_factor}")
        if contrast_factor != 1.0:
            enhancer = ImageEnhance.Contrast(enhanced)
            enhanced = enhancer.enhance(contrast_factor)
            enhancements.append(f"contrast {contrast_factor}")
        if saturation_factor != 1.0:
            enhancer = ImageEnhance.Color(enhanced)
            enhanced = enhancer.enhance(saturation_factor)
            enhancements.append(f"saturation {saturation_factor}")

        enhanced = enhanced.filter(ImageFilter.UnsharpMask(radius=1, percent=80, threshold=2))
        enhancements.append("unsharp mask applied")

        sizes = {
            "feed_4x5": (1080, 1350),
            "story_9x16": (1080, 1920),
            "square_1x1": (1080, 1080),
        }
        results: dict[str, Any] = {
            "status": "edited",
            "enhancements": enhancements,
            "color_treatment": color_name,
            "resolution_note": f"final output at 1080px minimum ({width}x{height} source)",
        }
        for name, size in sizes.items():
            cropped = _cover_crop(enhanced, size)
            path = media_dir / f"{name}.jpg"
            cropped.save(path, format="JPEG", quality=95)
            results[name] = str(path)

    return results


def _color_params(category: str) -> tuple[float, float, float, str]:
    if category == "sunglasses":
        return (1.05, 1.05, 1.15, "warm sunny grade")
    if category == "reading_glasses":
        return (1.02, 1.08, 0.92, "cool clean grade")
    if category == "accessory":
        return (1.08, 1.03, 1.05, "neutral bright grade")
    if category == "lifestyle_style":
        return (0.98, 1.12, 1.08, "moody contrasted grade")
    if category == "kids_glasses":
        return (1.10, 1.02, 1.10, "warm friendly grade")
    return (1.03, 1.05, 1.05, "balanced grade")


def _infer_category_from_asset(asset_name: str) -> str:
    name = asset_name.lower()
    if any(w in name for w in ["kids", "kid", "child"]):
        return "kids_glasses"
    if any(w in name for w in ["sunglasses", "sunnies", "polar", "arctic", "ash", "auburn", "comet", "coral", "dune", "eclipse", "grizzly", "midnight", "nebula", "nova", "panther", "phantom", "sahara", "woodland"]):
        return "sunglasses"
    if any(w in name for w in ["strap", "case", "pouch", "wipe", "cloth", "microfibre", "microfiber", "lens", "nose pad", "cleaner"]):
        return "accessory"
    if any(w in name for w in ["retro", "italian", "bella", "bellezza", "benestante", "cat eye", "poster", "background", "lifestyle"]):
        return "lifestyle_style"
    return "reading_glasses"


def _is_likely_flat_product(asset_name: str) -> str:
    return True


def _load_image_tools():
    Image, _, _ = _load_pillow()
    from PIL import ImageEnhance, ImageFilter
    return Image, ImageEnhance, ImageFilter


def write_asset_editor_files(summary: dict[str, Any], output_dir: Path | str) -> dict[str, str]:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    json_path = output / "asset_editor.json"
    markdown_path = output / "asset_editor.md"
    json_path.write_text(json.dumps(summary, indent=2, sort_keys=True), encoding="utf-8")
    markdown_path.write_text(render_asset_editor_markdown(summary), encoding="utf-8")
    return {"json_path": str(json_path), "markdown_path": str(markdown_path)}


def render_asset_editor_markdown(summary: dict[str, Any]) -> str:
    lines = [
        "# Dave Asset Editor",
        "",
        f"Generated: {summary['created_at']}",
        "",
        f"Assets edited: {summary['edit_count']}",
        "",
        "## Edits",
        "",
    ]
    for index, edit in enumerate(summary.get("edits", []), start=1):
        lines.append(f"{index}. **{edit['asset_name']}** — {edit['status']}")
        lines.append(f"   - Category: {edit['category']}")
        lines.append(f"   - Edit moves: {', '.join(edit.get('edit_moves', []))}")
        lines.append(f"   - Color treatment: {edit['color_treatment']}")
        lines.append(f"   - Enhancements: {', '.join(edit.get('enhancement_applied', []))}")
        lines.append(f"   - Resolution note: {edit['resolution_note']}")
        if edit.get("content_gap"):
            lines.append(f"   - Content gap: {edit['content_gap']}")
        if edit.get("blockers"):
            lines.append(f"   - Blockers: {', '.join(edit['blockers'])}")
        lines.append("")
    lines.extend(["## Next step", "", summary.get("next_agent_step", ""), ""])
    return "\n".join(lines)
