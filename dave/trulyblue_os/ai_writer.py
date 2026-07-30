from __future__ import annotations

import json
from pathlib import Path
from typing import Any

Post = dict[str, Any]

REQUIRED_FIELDS = {"hook", "caption", "cta", "hashtags", "alt_text", "cover_text"}
PROMPT_PATH = Path(__file__).resolve().parents[1] / "prompts" / "post_generation.md"


def _load_prompt_template() -> str:
    return PROMPT_PATH.read_text(encoding="utf-8")


def build_prompt(asset: dict[str, Any], decision: dict[str, str]) -> str:
    """Build the small, one-asset prompt sent to the writing model."""
    values = {
        "file_name": asset.get("name", ""),
        "folder_path": asset.get("path", ""),
        "media_type": asset.get("media_kind", ""),
        "drive_url": asset.get("drive_url", asset.get("webViewLink", "")),
        "asset_category": asset.get("category", ""),
        "persona": decision.get("persona", ""),
        "content_format": decision.get("content_format", ""),
        "content_angle": decision.get("content_angle", ""),
        "hook_type": decision.get("hook_type", ""),
    }
    prompt = _load_prompt_template()
    for key, value in values.items():
        prompt = prompt.replace("{{" + key + "}}", str(value))
    return prompt


def parse_ai_json(raw: str) -> Post:
    """Parse and validate strict JSON returned by the writing model."""
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError("AI output is not valid JSON") from exc

    if not isinstance(data, dict):
        raise ValueError("AI output must be a JSON object")

    missing = REQUIRED_FIELDS - data.keys()
    if missing:
        raise ValueError(f"AI output missing required fields: {sorted(missing)}")

    for field in REQUIRED_FIELDS - {"hashtags"}:
        if not isinstance(data[field], str) or not data[field].strip():
            raise ValueError(f"AI output field {field} must be a non-empty string")

    hashtags = data["hashtags"]
    if not isinstance(hashtags, list) or not hashtags:
        raise ValueError("AI output hashtags must be a non-empty list")
    if not all(isinstance(tag, str) and tag.startswith("#") for tag in hashtags):
        raise ValueError("AI output hashtags must be strings starting with #")

    return {
        "hook": data["hook"].strip(),
        "caption": data["caption"].strip(),
        "cta": data["cta"].strip(),
        "hashtags": [tag.strip() for tag in hashtags],
        "alt_text": data["alt_text"].strip(),
        "cover_text": data["cover_text"].strip(),
    }


def fallback_post(asset: dict[str, Any], decision: dict[str, str]) -> Post:
    """Return safe deterministic copy if AI is unavailable or invalid."""
    persona = decision.get("persona", "screen_heavy_pro")
    angle = decision.get("content_angle", "eye_strain")
    name = str(asset.get("name", "TrulyBlue eyewear"))

    if persona == "concerned_parent":
        hook = "Screen time again?"
        caption = "Screens are part of the day now. TrulyBlue kids glasses help support everyday visual comfort."
        cta = "Find a pair for your little screen user."
        hashtags = ["#TrulyBlue", "#KidsGlasses", "#ScreenTime"]
        cover_text = "SCREEN TIME?"
    elif persona == "sun_outdoor":
        hook = "Sunny day plans?"
        caption = "For bright South African days, TrulyBlue sunglasses bring practical glare comfort with everyday style."
        cta = "Choose your sunny-day pair."
        hashtags = ["#TrulyBlue", "#Sunglasses", "#SouthAfrica"]
        cover_text = "SUN READY"
    elif angle == "eyewear_care":
        hook = "Smudged lenses again?"
        caption = "Small accessories make everyday eyewear easier. Keep your pair clean, protected, and ready to wear."
        cta = "Add the care essentials to your routine."
        hashtags = ["#TrulyBlue", "#EyewearCare", "#Glasses"]
        cover_text = "CLEARER LENSES"
    else:
        hook = "Eyes tired by 2pm?"
        caption = "Long screen days can be rough on your eyes. TrulyBlue helps support everyday visual comfort."
        cta = "Find your screen-day pair."
        hashtags = ["#TrulyBlue", "#BlueLightGlasses", "#ScreenLife"]
        cover_text = "2PM EYES?"

    return {
        "hook": hook,
        "caption": caption,
        "cta": cta,
        "hashtags": hashtags,
        "alt_text": f"TrulyBlue asset: {name}.",
        "cover_text": cover_text,
    }
