from __future__ import annotations

import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

LIFESTYLE_HINTS = (
    "model", "wear", "worn", "lifestyle", "face", "person", "beach", "fit",
    "outing", "vlog", "reel", "video", "street", "studio shoot", "on face",
    "lifestyle shoot", "lookbook", "campaign",
)

LIFESTYLE_GAP_NEXT_STEPS = [
    "Add 5–10 lifestyle/worn/model photos to Google Drive 'TRULYGROUP' or a dedicated 'LIFESTYLE' folder so Dave can prefer showcase imagery over flat product shots.",
    "Or generate lifestyle composites from existing product shots using the image generation tool, then re-run the Dave full cycle so the picker ranks them above the current flat-product pool.",
    "If neither is possible today, treat the missing local assets as a known limitation and keep the flat product pool as the second-best source; the OS shows this clearly in the picker warnings.",
]


def _resolve_manifest_path(repo_root: Path | str | None) -> Path | None:
    candidates: list[Path] = [Path(repo_root)] if repo_root else [Path.cwd()]
    for base in candidates:
        for filename in ("fbi_trulyblue_composio_manifest.json", "fbi_trulyblue_manifest.json"):
            candidate = base / "data" / "drive_cache" / filename
            if candidate.exists():
                return candidate
    return None


def _resolve_brief_path(repo_root: Path | str | None) -> Path | None:
    candidates: list[Path] = [Path(repo_root)] if repo_root else [Path.cwd()]
    for base in candidates:
        candidate = base / "reports" / "research" / "latest" / "research_brief.json"
        if candidate.exists():
            return candidate
    return None


def _resolve_intelligence_path(repo_root: Path | str | None) -> Path | None:
    base = Path(repo_root) if repo_root else Path.cwd()
    candidate = base / "reports" / "asset_intelligence" / "latest" / "asset_intelligence.json"
    return candidate if candidate.exists() else None


def _read_json_file(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return payload if isinstance(payload, dict) else {}


def _load_asset_pool(repo_root: Path | str | None = None) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Scan the complete analyser brief and complete local manifest.

    Exact filename matches enrich Drive/analyser records with local paths. No fuzzy
    matching is used. The picker must see all viable assets, not only the brief's
    pre-ranked opportunities.
    """
    diagnostics: dict[str, Any] = {"total_seen": 0, "lifestyle_count": 0, "lifestyle_gap": False}
    pool: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    seen_names: set[str] = set()

    manifest_items: list[dict[str, Any]] = []
    manifest_path = _resolve_manifest_path(repo_root)
    if manifest_path is not None:
        try:
            raw_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest_items = raw_manifest if isinstance(raw_manifest, list) else []
        except json.JSONDecodeError:
            manifest_items = []
    manifest_by_name = {
        str(item.get("name")): item
        for item in manifest_items
        if item.get("name")
    }

    brief: dict[str, Any] = {}
    brief_path = _resolve_brief_path(repo_root)
    if brief_path is not None:
        try:
            brief = json.loads(brief_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            brief = {}

    # Include both ranked opportunities and quality-note records. The latter is
    # where lifestyle assets often appear even when they are not top opportunities.
    brief_assets: list[dict[str, Any]] = []
    for asset in [*brief.get("best_opportunities", []), *brief.get("asset_quality_notes", [])]:
        if isinstance(asset, dict):
            brief_assets.append(asset)

    for asset in brief_assets:
        asset_name = str(asset.get("asset_name") or "")
        asset_id = str(asset.get("asset_id") or asset_name)
        if not asset_name or asset_name in seen_names or asset_id in seen_ids:
            continue
        local = manifest_by_name.get(asset_name)
        enriched = dict(asset)
        if local:
            if not enriched.get("local_asset_id"):
                enriched["local_asset_id"] = str(local.get("id") or "")
            if not enriched.get("local_path"):
                enriched["local_path"] = str(local.get("local_path") or "")
            if not enriched.get("path"):
                enriched["path"] = str(local.get("path") or "")
            if not enriched.get("mime_type"):
                enriched["mime_type"] = str(local.get("mimeType") or "")
            enriched["exact_local_manifest_match"] = True
            enriched["source"] = "source_asset_analyser_brief+local_manifest"
        else:
            enriched.setdefault("source", "source_asset_analyser_brief")
            enriched["exact_local_manifest_match"] = False
        enriched.setdefault("is_lifestyle", _is_lifestyle((asset_name + " " + str(enriched.get("path") or "")).lower()))
        pool.append(enriched)
        seen_names.add(asset_name)
        seen_ids.add(asset_id)

    # Always add remaining exact local assets, even when the brief has >=8 items.
    # This is what prevents the brief's top opportunities from hiding lifestyle or
    # accessory assets in the local library.
    for item in manifest_items:
        mime = str(item.get("mimeType", "")).lower()
        media_kind = "image" if mime.startswith("image/") else ("video" if mime.startswith("video/") else "other")
        if media_kind not in {"image", "video"}:
            continue
        name = str(item.get("name") or "")
        asset_id = str(item.get("id") or item.get("local_path") or name)
        if not name or name in seen_names or asset_id in seen_ids:
            continue
        text_blob = (name + " " + str(item.get("path", ""))).lower()
        category = _guess_category(text_blob)
        pool.append({
            "asset_id": asset_id,
            "asset_name": name,
            "drive_url": str(item.get("webViewLink") or ""),
            "local_path": str(item.get("local_path") or ""),
            "path": str(item.get("path") or ""),
            "mime_type": mime,
            "media_kind": media_kind,
            "category": category,
            "persona": _guess_persona(text_blob),
            "recommended_format": "reel" if media_kind == "video" else "feed_or_story",
            "content_pillar": _pillar_for_category(category),
            "content_angle": _angle_for_category(category),
            "cta_direction": _cta_for_category(category),
            "mood_music_direction": _mood_for_category(category),
            "is_lifestyle": _is_lifestyle(text_blob),
            "exact_local_manifest_match": True,
            "source": "local_manifest",
        })
        seen_names.add(name)
        seen_ids.add(asset_id)

    intelligence_path = _resolve_intelligence_path(repo_root)
    if intelligence_path is not None:
        intelligence = _read_json_file(intelligence_path)
        by_id = {str(item.get("id")): item for item in intelligence.get("assets", []) if item.get("id")}
        by_name = {str(item.get("name")): item for item in intelligence.get("assets", []) if item.get("name")}
        for asset in pool:
            record = by_id.get(str(asset.get("asset_id"))) or by_name.get(str(asset.get("asset_name")))
            if record:
                for key in ("content_role", "content_capabilities", "recommended_formats", "edit_recipes", "thumbnail_strategy", "selection_status"):
                    if key in record:
                        asset[key] = record[key]

    diagnostics["total_seen"] = len(pool)
    diagnostics["lifestyle_count"] = sum(1 for asset in pool if asset.get("is_lifestyle"))
    diagnostics["lifestyle_gap"] = diagnostics["lifestyle_count"] == 0
    return pool, diagnostics


def _is_lifestyle(text_blob: str) -> bool:
    return any(hint in text_blob for hint in LIFESTYLE_HINTS)


def _guess_category(text_blob: str) -> str:
    if any(w in text_blob for w in ("kids", "kid", "child", "children")):
        return "kids_glasses"
    if any(w in text_blob for w in ("sunglasses", "sunnies", "polar", "sun", "arctic", "ash", "auburn", "sahara", "phantom", "panther", "nebula", "midnight", "comet", "coral", "woodland", "dune", "nova", "eclipse", "grizzly")):
        return "sunglasses"
    if any(w in text_blob for w in ("retro", "italian", "bellezza", "cat eye", "lifestyle", "poster", "background", "state", "classic", "new jersey", "california", "demi", "crystal", "belle", "benessere", "benestante", "lookbook", "campaign")):
        return "lifestyle_style"
    if any(w in text_blob for w in ("strap", "case", "pouch", "wipe", "cloth", "microfiber", "microfibre", "lens", "tweezer", "nose", "accessor")):
        return "accessory"
    if "reader" in text_blob or "travel" in text_blob:
        return "reading_glasses"
    return "reading_glasses"


def _guess_persona(text_blob: str) -> str:
    if any(w in text_blob for w in ("kids", "child")):
        return "concerned_parent"
    if any(w in text_blob for w in ("sunglasses", "sunnies", "polar", "sun")):
        return "sun_outdoor"
    if any(w in text_blob for w in ("retro", "italian", "bellezza", "poster", "background", "campaign", "lookbook")):
        return "style_first"
    return "screen_heavy_pro"


def _pillar_for_category(category: str) -> str:
    return {
        "kids_glasses": "kids and screen time",
        "sunglasses": "outdoor glare and style",
        "accessory": "eyewear care and convenience",
        "lifestyle_style": "style and identity",
        "reading_glasses": "screen comfort and productivity",
    }.get(category, "screen comfort and productivity")


def _angle_for_category(category: str) -> str:
    return {
        "kids_glasses": "parent_screen_time",
        "sunglasses": "outdoor_glare",
        "accessory": "eyewear_care",
        "lifestyle_style": "style_identity",
        "reading_glasses": "screen_comfort",
    }.get(category, "screen_comfort")


def _cta_for_category(category: str) -> str:
    return {
        "kids_glasses": "Help parents find a screen-time pair for their child.",
        "sunglasses": "Invite shoppers to choose a pair for bright outdoor days.",
        "accessory": "Encourage adding care essentials to the eyewear routine.",
        "lifestyle_style": "Invite shoppers to choose a frame that fits their style.",
        "reading_glasses": "Invite screen-heavy workers to upgrade everyday visual comfort.",
    }.get(category, "Find the pair that fits your day.")


def _mood_for_category(category: str) -> str:
    return {
        "kids_glasses": "warm, calm, parent-friendly; soft upbeat background music for Reels",
        "sunglasses": "sunny, confident, premium outdoor mood; bright lifestyle or beach-style music",
        "accessory": "quick, practical, clean; snappy simple audio for before/after care shots",
        "lifestyle_style": "stylish, polished, minimal; modern fashion/lifestyle music",
        "reading_glasses": "focused, calm, productive; light ambient or workday music",
    }.get(category, "clean, modern product mood")


SELECTION_RULES = [
    "Scan the FULL asset pool (Source/asset analyser brief + local Drive manifest), not only the top 12 from the brief.",
    "Prefer lifestyle / worn / showcase / on-face imagery over flat product shots when available.",
    "Do not choose multiple near-duplicate angles of the same product when other strong assets are available.",
    "Prefer assets with a clear Drive ID/name and an exact source file path for preview preparation.",
    "Choose for marketing usefulness, not only the highest numeric score.",
    "If the pool has zero lifestyle imagery, record the gap and recommend adding lifestyle shots to Drive.",
]


def _has_exact_media_source(asset: dict[str, Any]) -> bool:
    local_path = str(asset.get("local_path") or "")
    if local_path and Path(local_path).is_file():
        return True
    asset_id = str(asset.get("asset_id") or asset.get("id") or "")
    drive_url = str(asset.get("drive_url") or asset.get("webViewLink") or "")
    return bool(asset_id and drive_url.startswith("https://drive.google.com/"))


def build_content_picker_summary(
    market_research: dict[str, Any],
    drive_research: dict[str, Any],
    *,
    limit: int = 5,
    repo_root: Path | str | None = None,
    asset_pool: list[dict[str, Any]] | None = None,
    diagnostics: dict[str, Any] | None = None,
) -> dict[str, Any]:
    picker_input = market_research.get("content_picker_input", {}) if market_research else {}
    learning = market_research.get("learning_worker_summary", {}) if market_research else {}
    if market_research and market_research.get("asset_usage_ledger"):
        learning = {**learning, "asset_usage_ledger": market_research["asset_usage_ledger"]}
    slot_strategy = market_research.get("slot_strategy", {}) if market_research else {}
    loaded_from_repo = asset_pool is None or diagnostics is None
    if asset_pool is None or diagnostics is None:
        asset_pool, diagnostics = _load_asset_pool(repo_root)
    if loaded_from_repo:
        remote_only = [item for item in asset_pool if not _has_exact_media_source(item)]
        asset_pool = [item for item in asset_pool if _has_exact_media_source(item)]
        diagnostics = {**diagnostics, "remote_only_count": len(remote_only), "approval_usable_count": len(asset_pool)}
    else:
        diagnostics = {**diagnostics, "remote_only_count": 0, "approval_usable_count": len(asset_pool)}
    usage = learning.get("asset_usage_ledger", {}) if isinstance(learning, dict) else {}
    recent_names = {str(row.get("asset_name")) for row in usage.get("recent_assets", []) if isinstance(row, dict)}
    fresh_pool = [item for item in asset_pool if str(item.get("asset_name", "")) not in recent_names]
    if len(fresh_pool) >= limit:
        asset_pool = fresh_pool
        diagnostics["recent_reuse_filtered_count"] = len(recent_names)
    scored = [_score_opportunity(item, picker_input, learning) for item in asset_pool]
    scored.sort(key=lambda item: item["picker_score"], reverse=True)
    scored = _prefer_lifestyle(scored, limit=len(scored))
    chosen = _diversify_product_families(scored, limit=limit)
    chosen = _prefer_lifestyle(chosen, limit=limit)
    chosen = _assign_slots(chosen, slot_strategy)

    by_category = Counter(asset.get("category", "reading_glasses") for asset in chosen)
    warnings: list[str] = []
    if diagnostics.get("lifestyle_gap"):
        warnings.append(
            "No lifestyle / on-face / model imagery found in the source pool. "
            "Dave picked the best flat-product shots and is showing this as a known limitation."
        )
    owner_feedback = learning.get("owner_feedback_summary", {}) if isinstance(learning, dict) else {}
    rejected_assets = [str(name) for name in owner_feedback.get("rejected_assets", [])]
    if rejected_assets:
        warnings.append(f"Learning applied: avoiding previously rejected assets where possible: {', '.join(rejected_assets[:5])}.")
    if diagnostics.get("remote_only_count"):
        warnings.append(
            f"Excluded {diagnostics['remote_only_count']} remote-only assets from approval selection because no exact local media file was verified."
        )
    if not chosen:
        warnings.append("No exact local media assets are available for approval; Dave will not create placeholder media.")

    return {
        "worker_name": "content_picker",
        "brand": "TrulyBlue",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "complete",
        "research_run_id": market_research.get("run_id", "") if market_research else "",
        "asset_pool_count": int(diagnostics.get("total_seen", 0)),
        "approval_usable_count": int(diagnostics.get("approval_usable_count", diagnostics.get("total_seen", 0))),
        "remote_only_count": int(diagnostics.get("remote_only_count", 0)),
        "lifestyle_pool_count": int(diagnostics.get("lifestyle_count", 0)),
        "lifestyle_gap": bool(diagnostics.get("lifestyle_gap")),
        "lifestyle_gap_next_steps": LIFESTYLE_GAP_NEXT_STEPS if diagnostics.get("lifestyle_gap") else [],
        "chosen_count": len(chosen),
        "chosen_assets": chosen,
        "chosen_by_category": dict(by_category),
        "market_recommendations": market_research.get("content_recommendations", []) if market_research else [],
        "priority_formats": picker_input.get("priority_formats", []),
        "priority_angles": picker_input.get("priority_angles", []),
        "editing_moves": picker_input.get("editing_moves", []),
        "slot_strategy": slot_strategy,
        "usage_ledger": learning.get("asset_usage_ledger", {}),
        "evidence_strength": picker_input.get("evidence_strength", "unknown"),
        "selection_rules": SELECTION_RULES,
        "learning_guidance": learning.get("next_run_guidance", []) if isinstance(learning, dict) else [],
        "warnings": warnings,
        "next_agent_step": "Send chosen assets to the edit planner worker.",
    }


def write_content_picker_files(summary: dict[str, Any], output_dir: Path | str) -> dict[str, str]:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    json_path = output / "content_picker.json"
    markdown_path = output / "content_picker.md"
    json_path.write_text(json.dumps(summary, indent=2, sort_keys=True), encoding="utf-8")
    markdown_path.write_text(render_content_picker_markdown(summary), encoding="utf-8")
    return {"json_path": str(json_path), "markdown_path": str(markdown_path)}


def render_content_picker_markdown(summary: dict[str, Any]) -> str:
    lines = [
        "# Dave Content Picker",
        "",
        f"Generated: {summary['created_at']}",
        "",
        f"Full asset pool scanned: {summary['asset_pool_count']}",
        f"Lifestyle imagery in pool: {summary['lifestyle_pool_count']}",
        f"Chosen assets: {summary['chosen_count']}",
        f"Chosen by category: {summary.get('chosen_by_category', {})}",
        f"Evidence strength: {summary['evidence_strength']}",
        "",
        "## Market directions being applied",
        "",
    ]
    for item in summary.get("market_recommendations", []):
        lines.append(f"- {item}")
    lines.extend(["", "## Lifestyle gap", ""])
    if summary.get("lifestyle_gap"):
        lines.append("**Status:** No lifestyle / on-face / model imagery found in the source pool.")
        lines.append("")
        lines.append("**Next steps:**")
        for step in summary.get("lifestyle_gap_next_steps", []):
            lines.append(f"- {step}")
    else:
        lines.append(f"{summary['lifestyle_pool_count']} lifestyle assets in pool; picker ranks them above flat product shots.")
    lines.extend(["", "## Chosen assets", ""])
    for index, asset in enumerate(summary.get("chosen_assets", []), start=1):
        lifestyle_tag = " · lifestyle" if asset.get("is_lifestyle") else ""
        lines.append(f"{index}. **{asset.get('asset_name', 'Unknown asset')}** — score {asset.get('picker_score', 0)}{lifestyle_tag}")
        lines.append(f"   - Source: {asset.get('source', 'unknown')}")
        lines.append(f"   - Format: {asset.get('recommended_format', 'unknown')}")
        lines.append(f"   - Angle: {asset.get('content_angle', 'unknown')}")
        lines.append(f"   - Why chosen: {', '.join(asset.get('picker_reasons', [])) or 'base opportunity score'}")
    lines.extend(["", "## Next step", "", summary.get("next_agent_step", ""), ""])
    return "\n".join(lines)


def _asset_family(name: str) -> str:
    stem = Path(name).stem.casefold()
    for tail in ("side", "front", "back", "left", "right", "lifestyle", "300x300"):
        if stem.endswith(tail) and len(stem) > len(tail):
            stem = stem[: -len(tail)]
            break
    return stem.replace("-", "_").strip("_")


def _assign_slots(chosen: list[dict[str, Any]], strategy: dict[str, Any]) -> list[dict[str, Any]]:
    slots = strategy.get("slots", []) if isinstance(strategy, dict) else []
    if not slots:
        return chosen
    assigned: list[dict[str, Any]] = []
    for index, item in enumerate(chosen):
        slot = slots[index % len(slots)]
        assigned.append({**item, "planned_slot": slot.get("slot", ""), "planned_format": slot.get("format", item.get("recommended_format", "")), "edit_recipe": slot.get("edit_recipe", [])})
    return assigned


def _score_opportunity(item: dict[str, Any], picker_input: dict[str, Any], learning: dict[str, Any] | None = None) -> dict[str, Any]:
    score = int(item.get("score", 0) or 0)
    reasons: list[str] = []
    angle = str(item.get("content_angle", ""))
    fmt = str(item.get("recommended_format", "")).lower()
    cta = str(item.get("cta_direction", "")).lower()
    owner_feedback = learning.get("owner_feedback_summary", {}) if isinstance(learning, dict) else {}
    approved_angles = {str(value) for value in owner_feedback.get("approved_angles", [])}
    rejected_assets = {str(value) for value in owner_feedback.get("rejected_assets", [])}

    if item.get("content_role") == "product_only":
        score -= 25
        reasons.append("product-only reference penalty; prefer true content assets")
    elif item.get("content_role"):
        score += 15
        reasons.append(f"content role: {item['content_role']}")

    usage = learning.get("asset_usage_ledger", {}) if isinstance(learning, dict) else {}
    recent_names = {str(row.get("asset_name")) for row in usage.get("recent_assets", []) if isinstance(row, dict)}
    recent_families = {str(value) for value in usage.get("recent_families", [])}
    asset_name = str(item.get("asset_name", ""))
    family = _asset_family(asset_name)
    if asset_name in recent_names:
        score -= 70
        reasons.append("recent-use penalty: exact asset was recently used")
    elif family and family in recent_families:
        score -= 30
        reasons.append("recent-use penalty: product family was recently used")

    if str(item.get("asset_name", "")) in rejected_assets:
        score -= 80
        reasons.append("learning penalty: asset was previously rejected by owner")

    if angle in approved_angles:
        score += 45
        reasons.append(f"owner approved angle {angle}")

    if item.get("is_lifestyle"):
        score += 30
        reasons.append("lifestyle / showcase asset — preferred over flat product shots")

    if angle in set(picker_input.get("priority_angles", [])):
        score += 25
        reasons.append(f"matches priority angle {angle}")

    if "short_reel" in set(picker_input.get("priority_formats", [])) and "reel" in fmt:
        score += 20
        reasons.append("fits priority short-form reel direction")
    elif fmt in {"reel", "feed_or_story", "story", "feed_post"}:
        score += 5

    if "shop_pair" in set(picker_input.get("cta_direction", [])) and any(word in cta for word in ("choose a pair", "shop", "pair")):
        score += 8
        reasons.append("supports shop-pair CTA direction")
    if picker_input.get("editing_moves"):
        score += 4
        reasons.append("has clear edit-planner handoff")

    if item.get("asset_id"):
        score += 2
        reasons.append("has traceable asset id")

    if not reasons:
        reasons.append(f"kept on base score {score} for {item.get('category', 'asset')}")

    return {
        **item,
        "picker_score": score,
        "picker_reasons": reasons,
        "next_step": "send_to_edit_planner",
    }


def _diversify_product_families(scored: list[dict[str, Any]], *, limit: int) -> list[dict[str, Any]]:
    selected: list[dict[str, Any]] = []
    seen_families: set[str] = set()
    skipped_duplicates: list[dict[str, Any]] = []
    for item in scored:
        family = _product_family(str(item.get("asset_name", "")))
        if family and family in seen_families and len(scored) > limit:
            skipped_duplicates.append(item)
            continue
        enriched = dict(item)
        if family:
            enriched["picker_reasons"] = [*enriched.get("picker_reasons", []), f"avoids repeating product family {family}"]
            seen_families.add(family)
        selected.append(enriched)
        if len(selected) >= limit:
            return selected
    return [*selected, *skipped_duplicates][:limit]


def _prefer_lifestyle(chosen: list[dict[str, Any]], *, limit: int) -> list[dict[str, Any]]:
    if not chosen:
        return chosen
    lifestyle = [item for item in chosen if item.get("is_lifestyle")]
    non_lifestyle = [item for item in chosen if not item.get("is_lifestyle")]
    return [*lifestyle, *non_lifestyle][:limit]


def _product_family(asset_name: str) -> str:
    stem = Path(asset_name).stem.casefold()
    for tail in ("side", "front", "back", "left", "right", "300x300"):
        if stem.endswith(tail) and len(stem) > len(tail):
            stem = stem[: -len(tail)]
            break
    return stem.replace("-", "_").strip("_")
