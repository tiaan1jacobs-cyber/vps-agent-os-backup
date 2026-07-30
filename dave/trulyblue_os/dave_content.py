from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def generate_content_batch(scored_slots: list[dict[str, Any]], plan: dict[str, Any], limit: int = 5) -> list[dict[str, Any]]:
    recommendations = plan.get("market_recommendations", [])
    batch = []
    for item in scored_slots[:limit]:
        category = str(item.get("category", "eyewear"))
        angle = str(item.get("content_angle", "style"))
        generation_mode = "existing_asset"
        ai_visual_prompt = ""
        if item.get("action") == "consider_ai_generated_backup":
            generation_mode = "ai_backup_concept"
            ai_visual_prompt = _ai_visual_prompt(category, angle)
        batch.append(
            {
                "asset_name": item.get("asset_name", "Unknown asset"),
                "post_type": item.get("recommended_format", "feed_post"),
                "posting_window": item.get("best_posting_window", "18:00"),
                "hook": _hook_for(item),
                "caption": _caption_for(item, recommendations),
                "cta": item.get("cta_direction", "Discover more."),
                "hashtags": _hashtags_for(item),
                "cover_text": _cover_text_for(item),
                "generation_mode": generation_mode,
                "ai_visual_prompt": ai_visual_prompt,
                "reason": f"Dave selected this from scored opportunities with a score of {item.get('score', 0)}.",
            }
        )
    return batch


def render_content_card(item: dict[str, Any]) -> str:
    lines = [
        "# Dave Content Card",
        "",
        f"Asset: {item['asset_name']}",
        f"Post type: {item['post_type']}",
        f"Posting window: {item['posting_window']}",
        f"Generation mode: {item['generation_mode']}",
        "",
        f"Hook: {item['hook']}",
        "",
        f"Caption: {item['caption']}",
        "",
        f"CTA: {item['cta']}",
        f"Hashtags: {' '.join(item['hashtags'])}",
        f"Cover text: {item['cover_text']}",
    ]
    if item.get("ai_visual_prompt"):
        lines.extend(["", f"AI visual prompt: {item['ai_visual_prompt']}"])
    lines.extend(["", f"Why Dave picked it: {item['reason']}", ""])
    return "\n".join(lines)


def write_content_batch(batch: list[dict[str, Any]], output_dir: Path | str) -> dict[str, str]:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    json_path = output / "dave_content_batch.json"
    markdown_path = output / "dave_content_cards.md"
    json_path.write_text(json.dumps(batch, indent=2, sort_keys=True), encoding="utf-8")
    markdown_path.write_text("\n\n---\n\n".join(render_content_card(item) for item in batch), encoding="utf-8")
    return {"json_path": str(json_path), "markdown_path": str(markdown_path)}


def _hook_for(item: dict[str, Any]) -> str:
    angle = str(item.get("content_angle", ""))
    if angle == "outdoor_glare":
        return "Bright day out? Let your frames do more."
    if angle == "eyewear_care":
        return "Smudged lenses again?"
    if angle == "screen_comfort":
        return "Long screen day again?"
    return "A smarter eyewear moment starts here."


def _caption_for(item: dict[str, Any], recommendations: list[str]) -> str:
    base = str(item.get("asset_name", "This asset"))
    angle = str(item.get("content_angle", "style")).replace("_", " ")
    recommendation = recommendations[0] if recommendations else "Use the strongest current angle and keep the message practical."
    return f"{base} is being used for a {angle} post. Dave is leaning into this angle because current research says: {recommendation}"


def _hashtags_for(item: dict[str, Any]) -> list[str]:
    category = str(item.get("category", "eyewear"))
    tags = ["#TrulyBlue", "#Eyewear"]
    if category == "sunglasses":
        tags.extend(["#Sunglasses", "#SunnyStyle"])
    elif category == "accessory":
        tags.extend(["#LensCare", "#EyewearCare"])
    else:
        tags.extend(["#BlueLight", "#ScreenComfort"])
    return tags


def _cover_text_for(item: dict[str, Any]) -> str:
    angle = str(item.get("content_angle", "style"))
    if angle == "outdoor_glare":
        return "SUN READY"
    if angle == "eyewear_care":
        return "CLEAR LENSES"
    if angle == "screen_comfort":
        return "SCREEN RELIEF"
    return "FRESH LOOK"


def _ai_visual_prompt(category: str, angle: str) -> str:
    return f"Create a premium {category} social visual for TrulyBlue focused on {angle.replace('_', ' ')} with clean product styling and brand-safe lighting."
