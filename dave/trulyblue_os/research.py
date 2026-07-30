from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

ASSET_ANALYSER_PROMPT = """You are Dave's Source/asset analyser for TrulyBlue.

Your job:
Read the available Drive/local asset manifest and turn it into a useful content briefing for the next worker.

For every asset, identify:
- exact source identity: Drive id, filename, Drive URL, local path if present
- media kind: image, video, or other
- product/category fit: sunglasses, kids_glasses, reading_glasses, accessory, lifestyle_style
- persona fit: screen-heavy professional, concerned parent, style-first adult, or sun/outdoor customer
- best content angle and content pillar
- best format fit: reel, feed, story, carousel, or reference_only
- source confidence and problems/blockers
- why Dave should or should not use it today

Rules:
- Prefer traceable assets with Drive ids/names/URLs.
- Prefer videos for Reels, strong images for feed/story, and accessories for practical demos.
- Do not pick near-duplicate product-family assets repeatedly when other strong categories exist.
- Never pretend a missing/fuzzy local source is exact.
- Do not modify or delete Drive originals.

Output:
Create research_brief.json and research_brief.md with asset summary, quality notes, best opportunities, score reasons, hook options, CTA direction, mood/visual direction, and the handoff to Content picker.
"""

DEFAULT_COMPETITORS = [
    {
        "name": "Blue-light eyewear brands",
        "watch_for": ["screen-time hooks", "sleep-routine claims", "before/after comfort framing"],
    },
    {
        "name": "Fashion eyewear brands",
        "watch_for": ["lifestyle visuals", "premium product close-ups", "outfit/style positioning"],
    },
    {
        "name": "Sunglasses and outdoor brands",
        "watch_for": ["glare reduction angles", "travel/beach visuals", "short Reel cuts"],
    },
]

HOOK_LIBRARY = {
    "kids_glasses": ["Screen time again?", "Little eyes, big screen days", "A calmer screen-time routine"],
    "sunglasses": ["Glare stealing the moment?", "Your sunny-day essential", "Step outside with clearer comfort"],
    "accessory": ["Smudged lenses again?", "The small care step that helps", "Keep your pair ready"],
    "lifestyle_style": ["Style that works harder", "Comfort can still look good", "Everyday eyewear, elevated"],
    "reading_glasses": ["Long screen day?", "Give your eyes a softer setup", "Work, scroll, read — more comfortably"],
}

PILLARS = {
    "kids_glasses": "kids and screen time",
    "sunglasses": "outdoor glare and style",
    "accessory": "eyewear care and convenience",
    "lifestyle_style": "style and identity",
    "reading_glasses": "screen comfort and productivity",
}

CTA_DIRECTIONS = {
    "kids_glasses": "Help parents find a screen-time pair for their child.",
    "sunglasses": "Invite shoppers to choose a pair for bright outdoor days.",
    "accessory": "Encourage adding care essentials to the eyewear routine.",
    "lifestyle_style": "Invite shoppers to choose a frame that fits their style.",
    "reading_glasses": "Invite screen-heavy workers to upgrade everyday visual comfort.",
}

MOOD_DIRECTIONS = {
    "kids_glasses": "warm, calm, parent-friendly; soft upbeat background music for Reels",
    "sunglasses": "sunny, confident, premium outdoor mood; bright lifestyle or beach-style music",
    "accessory": "quick, practical, clean; snappy simple audio for before/after care shots",
    "lifestyle_style": "stylish, polished, minimal; modern fashion/lifestyle music",
    "reading_glasses": "focused, calm, productive; light ambient or workday music",
}


def _category(asset: dict[str, Any]) -> str:
    return asset.get("category") or "reading_glasses"


def _score_asset(asset: dict[str, Any]) -> int:
    return _score_asset_with_reasons(asset)[0]


def _score_asset_with_reasons(asset: dict[str, Any]) -> tuple[int, list[str]]:
    score = 10
    reasons = ["base postable asset"]
    if asset.get("media_kind") == "video":
        score += 30
        reasons.append("video asset: strong Reel candidate")
    if _category(asset) in {"kids_glasses", "sunglasses"}:
        score += 20
        reasons.append(f"priority category: {_category(asset)}")
    if asset.get("drive_url"):
        score += 5
        reasons.append("traceable Drive URL present")
    if "reel" in str(asset.get("format_fit", "")):
        score += 10
        reasons.append("format fit mentions Reel")
    if asset.get("id"):
        score += 3
        reasons.append("Drive/source id present")
    return score, reasons


def _family_key(asset: dict[str, Any]) -> str:
    name = str(asset.get("name", "")).lower()
    stem = name.rsplit("/", 1)[-1].rsplit(".", 1)[0]
    for token in ("front", "side", "back", "left", "right", "closeup", "close-up", "hero"):
        stem = stem.replace(token, "")
    return "".join(char for char in stem if char.isalnum()) or str(asset.get("id", "unknown"))


def top_opportunities(assets: list[dict[str, Any]], limit: int = 5) -> list[dict[str, Any]]:
    ranked = sorted(assets, key=_score_asset, reverse=True)
    selected: list[dict[str, Any]] = []
    used_families: set[str] = set()
    for asset in ranked:
        family_key = _family_key(asset)
        if family_key in used_families:
            continue
        selected.append(asset)
        used_families.add(family_key)
        if len(selected) >= limit:
            break
    if len(selected) < limit:
        selected_ids = {id(asset) for asset in selected}
        selected.extend(asset for asset in ranked if id(asset) not in selected_ids)
    opportunities = []
    for asset in selected[:limit]:
        category = _category(asset)
        score, score_reasons = _score_asset_with_reasons(asset)
        recommended_format = "reel" if asset.get("media_kind") == "video" else "feed_or_story"
        if category == "kids_glasses":
            content_angle = "parent_screen_time"
        elif category == "sunglasses":
            content_angle = "outdoor_glare"
        elif category == "accessory":
            content_angle = "eyewear_care"
        elif category == "lifestyle_style":
            content_angle = "style_identity"
        else:
            content_angle = "screen_comfort"
        opportunities.append(
            {
                "asset_id": asset.get("id", ""),
                "asset_name": asset.get("name", ""),
                "drive_url": asset.get("drive_url", ""),
                "local_path": asset.get("local_path", asset.get("path", "")),
                "media_kind": asset.get("media_kind", "other"),
                "category": category,
                "family_key": _family_key(asset),
                "persona": asset.get("persona", "screen_heavy_pro"),
                "score": score,
                "score_reasons": score_reasons,
                "recommended_format": recommended_format,
                "content_pillar": PILLARS.get(category, "screen comfort and productivity"),
                "content_angle": content_angle,
                "hook_options": HOOK_LIBRARY.get(category, HOOK_LIBRARY["reading_glasses"]),
                "cta_direction": CTA_DIRECTIONS.get(category, CTA_DIRECTIONS["reading_glasses"]),
                "mood_music_direction": MOOD_DIRECTIONS.get(category, MOOD_DIRECTIONS["reading_glasses"]),
            }
        )
    return opportunities


def build_research_brief(
    assets: list[dict[str, Any]],
    competitors: list[dict[str, Any]] | None = None,
    *,
    limit: int = 8,
) -> dict[str, Any]:
    categories = Counter(_category(asset) for asset in assets)
    media = Counter(asset.get("media_kind", "other") for asset in assets)
    pillars = sorted({PILLARS.get(_category(asset), "screen comfort and productivity") for asset in assets})
    opportunities = top_opportunities(assets, limit=limit)
    return {
        "brand": "TrulyBlue",
        "worker_name": "source_asset_analyser",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "research_mode": "source_asset_analysis_brief",
        "asset_analyser_prompt": ASSET_ANALYSER_PROMPT,
        "asset_summary": {
            "total_assets_seen": len(assets),
            "by_category": dict(categories),
            "by_media_kind": dict(media),
        },
        "competitors_to_watch": competitors or DEFAULT_COMPETITORS,
        "content_pillars": pillars,
        "hook_patterns": _hook_patterns_for_assets(assets),
        "asset_quality_notes": _asset_quality_notes(assets),
        "best_opportunities": opportunities,
        "music_mood_directions": _mood_directions_for_assets(assets),
        "automation_notes": {
            "approval_required_before_posting": True,
            "next_system_step": "Content picker reads this brief and chooses a balanced, source-traceable set of assets.",
        },
    }


def _asset_quality_notes(assets: list[dict[str, Any]]) -> list[dict[str, Any]]:
    notes = []
    for asset in assets:
        score, reasons = _score_asset_with_reasons(asset)
        blockers = []
        if not asset.get("id"):
            blockers.append("missing source id")
        if not asset.get("drive_url"):
            blockers.append("missing Drive URL")
        if asset.get("media_kind") not in {"image", "video"}:
            blockers.append("not a postable image/video")
        notes.append(
            {
                "asset_id": asset.get("id", ""),
                "asset_name": asset.get("name", ""),
                "category": _category(asset),
                "family_key": _family_key(asset),
                "score": score,
                "score_reasons": reasons,
                "blockers": blockers,
                "usable": not blockers,
            }
        )
    return notes


def _hook_patterns_for_assets(assets: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[str] = set()
    patterns = []
    for asset in assets:
        category = _category(asset)
        if category in seen:
            continue
        seen.add(category)
        patterns.append(
            {
                "category": category,
                "pillar": PILLARS.get(category, "screen comfort and productivity"),
                "hooks": HOOK_LIBRARY.get(category, HOOK_LIBRARY["reading_glasses"]),
                "cta_direction": CTA_DIRECTIONS.get(category, CTA_DIRECTIONS["reading_glasses"]),
            }
        )
    return patterns


def _mood_directions_for_assets(assets: list[dict[str, Any]]) -> list[dict[str, str]]:
    seen: set[str] = set()
    directions = []
    for asset in assets:
        category = _category(asset)
        if category in seen:
            continue
        seen.add(category)
        directions.append({"category": category, "direction": MOOD_DIRECTIONS.get(category, MOOD_DIRECTIONS["reading_glasses"])})
    return directions


def render_research_markdown(brief: dict[str, Any]) -> str:
    lines = [
        "# TrulyBlue Source/Asset Analysis Brief",
        "",
        f"Generated: {brief['created_at']}",
        "",
        "## Source/asset analyser prompt",
        "",
        "```text",
        brief.get("asset_analyser_prompt", ASSET_ANALYSER_PROMPT).strip(),
        "```",
        "",
        "## What this brief is for",
        "",
        "This worker reads available assets and tells the Content picker which exact source assets are useful, traceable, and safe to consider next.",
        "",
        "## Asset summary",
        "",
        f"Total assets seen: {brief['asset_summary']['total_assets_seen']}",
        f"Categories: {brief['asset_summary']['by_category']}",
        f"Media kinds: {brief['asset_summary']['by_media_kind']}",
        "",
        "## Competitors / market patterns to watch",
        "",
    ]
    for competitor in brief["competitors_to_watch"]:
        lines.append(f"- **{competitor['name']}**: {', '.join(competitor['watch_for'])}")
    lines.extend(["", "## Hook patterns", ""])
    for pattern in brief["hook_patterns"]:
        lines.append(f"- **{pattern['category']}** ({pattern['pillar']}): {', '.join(pattern['hooks'])}")
    lines.extend(["", "## Asset quality notes", ""])
    for note in brief.get("asset_quality_notes", [])[:12]:
        blockers = ", ".join(note.get("blockers", [])) or "none"
        reasons = "; ".join(note.get("score_reasons", []))
        lines.append(f"- **{note['asset_name']}** — score {note['score']}, category {note['category']}, family {note['family_key']}, blockers: {blockers}")
        lines.append(f"  - Reasons: {reasons}")
    lines.extend(["", "## Best content opportunities", ""])
    for index, opportunity in enumerate(brief["best_opportunities"], start=1):
        lines.append(f"{index}. **{opportunity['asset_name']}**")
        lines.append(f"   - Source: {opportunity.get('drive_url', '') or opportunity.get('asset_id', '')}")
        lines.append(f"   - Score: {opportunity['score']} ({'; '.join(opportunity.get('score_reasons', []))})")
        lines.append(f"   - Format: {opportunity['recommended_format']}")
        lines.append(f"   - Angle: {opportunity['content_angle']}")
        lines.append(f"   - CTA: {opportunity['cta_direction']}")
        lines.append(f"   - Mood/music: {opportunity['mood_music_direction']}")
    lines.extend(["", "## Mood and music direction", ""])
    for direction in brief["music_mood_directions"]:
        lines.append(f"- **{direction['category']}**: {direction['direction']}")
    lines.extend(["", "## Handoff to Content picker", "", brief["automation_notes"]["next_system_step"], ""])
    lines.extend(["", "## Safety", "", "Posting still needs approval before anything goes live. Never modify or delete original Drive files.", ""])
    return "\n".join(lines)


def write_research_brief_files(brief: dict[str, Any], output_dir: Path | str) -> dict[str, str]:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    json_path = output / "research_brief.json"
    markdown_path = output / "research_brief.md"
    json_path.write_text(json.dumps(brief, indent=2, sort_keys=True), encoding="utf-8")
    markdown_path.write_text(render_research_markdown(brief), encoding="utf-8")
    return {"json_path": str(json_path), "markdown_path": str(markdown_path)}
