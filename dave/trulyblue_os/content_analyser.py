from __future__ import annotations

from typing import Any

Decision = dict[str, str]

DEFAULT_DECISION: Decision = {
    "persona": "screen_heavy_pro",
    "content_format": "feed_post",
    "content_angle": "eye_strain",
    "hook_type": "pain_statement",
    "risk_level": "low",
    "reasoning": "General screen or reading glasses asset fits everyday eye-comfort content.",
}


def _asset_text(asset: dict[str, Any]) -> str:
    return " ".join(
        str(asset.get(key, ""))
        for key in ("name", "path", "category", "persona", "media_kind")
    ).lower()


def analyse_asset(asset: dict[str, Any]) -> Decision:
    """Choose the first marketing use for one classified TrulyBlue asset.

    This is intentionally deterministic and cheap. AI can refine the decision
    later, but this function gives the system a safe first opinion.
    """
    media_kind = str(asset.get("media_kind", "other"))
    text = _asset_text(asset)

    if media_kind not in {"image", "video"}:
        return {
            "persona": str(asset.get("persona", "screen_heavy_pro")),
            "content_format": "reference_only",
            "content_angle": "eye_strain",
            "hook_type": "curiosity_gap",
            "risk_level": "high",
            "reasoning": "Non-media asset should be used as reference material, not as a postable creative.",
        }

    if any(word in text for word in ("kids", "kid", "child", "children")):
        return {
            "persona": "concerned_parent",
            "content_format": "reel" if media_kind == "video" else "feed_post",
            "content_angle": "parent_screen_time",
            "hook_type": "parent_empathy",
            "risk_level": "low",
            "reasoning": "Kids glasses asset fits parents worried about screen time and everyday eye comfort.",
        }

    if any(word in text for word in ("sunglasses", "sunnies", "polar", "polaroid", "sun", "beach", "glare", "arctic", "ash", "auburn")):
        return {
            "persona": "sun_outdoor",
            "content_format": "reel" if media_kind == "video" else "feed_post",
            "content_angle": "outdoor_glare",
            "hook_type": "visual_identity",
            "risk_level": "low",
            "reasoning": "Sunglasses or outdoor asset fits South African sun, glare, driving, and lifestyle content.",
        }

    if any(word in text for word in ("wipe", "cloth", "microfiber", "microfibre", "lens", "pouch", "case", "strap", "tweezer", "accessor")):
        return {
            "persona": "style_first",
            "content_format": "story" if media_kind == "image" else "reel",
            "content_angle": "eyewear_care",
            "hook_type": "pain_statement",
            "risk_level": "low",
            "reasoning": "Accessory asset fits eyewear care, convenience, and add-on utility content.",
        }

    if any(word in text for word in ("retro", "italian", "bellezza", "cat eye", "lifestyle", "poster", "background")):
        return {
            "persona": "style_first",
            "content_format": "reel" if media_kind == "video" else "feed_post",
            "content_angle": "style",
            "hook_type": "visual_identity",
            "risk_level": "low",
            "reasoning": "Style-led asset fits outfit, identity, and visual eyewear content.",
        }

    return dict(DEFAULT_DECISION)
