from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

MARKETER_NAME = "Dave"


def build_dave_brief(market_research: dict[str, Any], drive_research: dict[str, Any]) -> dict[str, Any]:
    opportunities = drive_research.get("best_opportunities", [])
    return {
        "marketer_name": MARKETER_NAME,
        "brand": "TrulyBlue",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "market_sources_checked": market_research.get("source_count", 0),
        "drive_assets_seen": drive_research.get("asset_summary", {}).get("total_assets_seen", 0),
        "drive_category_summary": drive_research.get("asset_summary", {}).get("by_category", {}),
        "market_patterns": {
            "hooks": sorted(market_research.get("hook_patterns", {}).keys()),
            "formats": sorted(market_research.get("format_patterns", {}).keys()),
            "ctas": sorted(market_research.get("cta_patterns", {}).keys()),
        },
        "market_recommendations": market_research.get("content_recommendations", []),
        "top_campaigns": opportunities[:8],
        "next_actions": [
            "Build content opportunity scores from market research plus Drive assets.",
            "Generate stronger hook/caption/CTA variations for the top campaigns.",
            "Prepare visual approval cards so Tiaan can approve posts without reading raw files.",
        ],
        "posting_rule": "Dave may prepare and recommend content, but posting still requires approval.",
    }


def render_dave_markdown(brief: dict[str, Any]) -> str:
    lines = [
        "# Dave — TrulyBlue Marketing Agent Brief",
        "",
        f"Generated: {brief['created_at']}",
        "",
        "## What Dave found",
        "",
        f"- Market sources checked: {brief['market_sources_checked']}",
        f"- Drive assets seen: {brief['drive_assets_seen']}",
        f"- Drive categories: {brief['drive_category_summary']}",
        f"- Hook patterns: {', '.join(brief['market_patterns']['hooks']) or 'none yet'}",
        f"- Format patterns: {', '.join(brief['market_patterns']['formats']) or 'none yet'}",
        f"- CTA patterns: {', '.join(brief['market_patterns']['ctas']) or 'none yet'}",
        "",
        "## Market recommendations Dave will use",
        "",
    ]
    for recommendation in brief["market_recommendations"]:
        lines.append(f"- {recommendation}")
    lines.extend(["", "## What Dave will make next", ""])
    for index, campaign in enumerate(brief["top_campaigns"], start=1):
        lines.append(f"{index}. **{campaign.get('asset_name', 'Unknown asset')}**")
        lines.append(f"   - Category: {campaign.get('category', 'unknown')}")
        lines.append(f"   - Angle: {campaign.get('content_angle', 'unknown')}")
        lines.append(f"   - Format: {campaign.get('recommended_format', 'unknown')}")
        lines.append(f"   - CTA direction: {campaign.get('cta_direction', 'unknown')}")
        lines.append(f"   - Mood/music: {campaign.get('mood_music_direction', 'unknown')}")
    lines.extend(["", "## Dave's next build actions", ""])
    for action in brief["next_actions"]:
        lines.append(f"- {action}")
    lines.extend(["", "## Safety", "", brief["posting_rule"], ""])
    return "\n".join(lines)


def write_dave_brief_files(brief: dict[str, Any], output_dir: Path | str) -> dict[str, str]:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    json_path = output / "dave_brief.json"
    markdown_path = output / "dave_brief.md"
    json_path.write_text(json.dumps(brief, indent=2, sort_keys=True), encoding="utf-8")
    markdown_path.write_text(render_dave_markdown(brief), encoding="utf-8")
    return {"json_path": str(json_path), "markdown_path": str(markdown_path)}
