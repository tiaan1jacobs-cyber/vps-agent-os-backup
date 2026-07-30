from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

from trulyblue_os.media_prep import INSTAGRAM_SIZES, _cover_crop, _load_pillow

MEDIA_EDITOR_PROMPT = """You are Dave's Media Editor worker for TrulyBlue.

Your job:
Take the edit plan for each chosen asset and actually apply it to the media before post prep.

For images:
- Auto-enhance contrast/colour/sharpness for a cleaner product look.
- Upscale low-resolution sources so the export stays crisp at 1080px.
- Re-crop toward the product (center-weighted crop) for the target ratio.

For videos:
- Clip to the target duration from the strongest opening seconds.
- Export 9:16 for Reels with clean scaling.

Rules:
- Never overwrite the original source file; always write edited copies into the package directory.
- Record every applied step so the OS can show what was edited and why.
- If an edit step fails, keep the unedited copy and report the exact blocker.
"""


def build_media_edit_plan(asset_name: str, media_kind: str, *, angle: str = "", is_reel: bool = False) -> dict[str, Any]:
    """Describe the concrete edit steps the media editor will apply."""
    if media_kind == "video" or is_reel:
        return {
            "media_kind": "video",
            "steps": [
                {"step": "clip", "detail": "Trim to the first 15 seconds (strongest opening)."},
                {"step": "scale_9x16", "detail": "Scale and pad to 1080x1920 for Reels."},
                {"step": "normalize_audio", "detail": "Normalize loudness for consistent playback."},
            ],
            "target_duration_seconds": 15,
            "target_ratio": "9:16",
        }
    steps = [
        {"step": "auto_enhance", "detail": "Boost contrast, colour, and sharpness for a cleaner product look."},
        {"step": "upscale_if_small", "detail": "Upscale to at least 1080px on the short edge with high-quality resampling."},
        {"step": "smart_crop", "detail": "Center-weighted crop toward the product for each Instagram ratio."},
    ]
    if angle == "outdoor_glare":
        steps.append({"step": "warm_tone", "detail": "Slightly warm the tone to match a sunny outdoor mood."})
    return {"media_kind": "image", "steps": steps, "target_ratio": "4:5 feed / 9:16 story"}


def apply_image_edits(source_path: Path | str, output_dir: Path | str, edit_plan: dict[str, Any], cover_text: str = "") -> dict[str, Any]:
    """Apply the edit plan to an image and export Instagram-ready sizes."""
    source = Path(source_path)
    output = Path(output_dir)
    if not source.exists():
        return {"status": "missing_source", "reason": f"source image not found: {source}"}

    Image, ImageDraw, _ = _load_pillow()
    from PIL import ImageEnhance

    output.mkdir(parents=True, exist_ok=True)
    applied: list[str] = []
    with Image.open(source) as original:
        image = original.convert("RGB")

        step_names = {step.get("step") for step in edit_plan.get("steps", [])}

        if "upscale_if_small" in step_names:
            short_edge = min(image.size)
            if short_edge < 1080:
                factor = 1080 / short_edge
                image = image.resize((round(image.width * factor), round(image.height * factor)), Image.LANCZOS)
                applied.append(f"upscaled from short edge {short_edge}px to 1080px")

        if "auto_enhance" in step_names:
            image = ImageEnhance.Contrast(image).enhance(1.08)
            image = ImageEnhance.Color(image).enhance(1.10)
            image = ImageEnhance.Sharpness(image).enhance(1.15)
            image = ImageEnhance.Brightness(image).enhance(1.02)
            applied.append("auto-enhanced contrast/colour/sharpness/brightness")

        if "warm_tone" in step_names:
            r, g, b = image.split()
            r = r.point(lambda value: min(255, int(value * 1.04)))
            b = b.point(lambda value: int(value * 0.97))
            image = Image.merge("RGB", (r, g, b))
            applied.append("applied subtle warm tone")

        results: dict[str, Any] = {"status": "edited", "applied_steps": applied}
        for name, size in INSTAGRAM_SIZES.items():
            prepared = _cover_crop(image, size)
            if name == "cover_9x16" and cover_text:
                from trulyblue_os.media_prep import _draw_cover_text

                prepared = _draw_cover_text(prepared, cover_text)
            path = output / f"{name}.jpg"
            prepared.save(path, format="JPEG", quality=94)
            results[name] = str(path)
        applied.append("exported feed 4:5, story 9:16, square 1:1, and cover crops at quality 94")
    return results


def apply_video_edits(source_path: Path | str, output_dir: Path | str, edit_plan: dict[str, Any]) -> dict[str, Any]:
    """Clip and reformat a video for Reels using ffmpeg."""
    source = Path(source_path)
    output = Path(output_dir)
    if not source.exists():
        return {"status": "missing_source", "reason": f"source video not found: {source}"}
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return {"status": "blocked", "reason": "ffmpeg is not installed; cannot clip/reformat video."}

    output.mkdir(parents=True, exist_ok=True)
    duration = int(edit_plan.get("target_duration_seconds", 15) or 15)
    out_path = output / "reel_9x16.mp4"
    command = [
        ffmpeg,
        "-y",
        "-i",
        str(source),
        "-t",
        str(duration),
        "-vf",
        "scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:black",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "20",
        "-c:a",
        "aac",
        "-af",
        "loudnorm",
        "-movflags",
        "+faststart",
        str(out_path),
    ]
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=600)
    except subprocess.TimeoutExpired:
        return {"status": "failed", "reason": "ffmpeg timed out while editing the video."}
    if result.returncode != 0:
        return {"status": "failed", "reason": (result.stderr or "ffmpeg failed")[-500:]}
    return {
        "status": "edited",
        "applied_steps": [
            f"clipped to first {duration}s",
            "scaled/padded to 1080x1920 for Reels",
            "normalized audio loudness",
        ],
        "reel_9x16": str(out_path),
    }


def write_media_edit_report(package_dir: Path | str, edit_plan: dict[str, Any], result: dict[str, Any]) -> str:
    path = Path(package_dir) / "media_edit_report.json"
    path.write_text(
        json.dumps({"edit_plan": edit_plan, "result": result}, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    return str(path)
