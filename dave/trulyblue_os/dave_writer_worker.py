from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from trulyblue_os.dave_ai import AIModelRunner
from trulyblue_os.quality import check_post_quality

WRITER_PROMPT = """You are Dave's Instagram copywriter for TrulyBlue.

Write one post that sounds like a sharp human brand manager who has actually watched the asset.

For every asset, use the handoff fields: visual role, audience, problem, content angle, product trait, format, and CTA direction. Never write from the filename alone. Never mention internal filenames such as Snip 1, Full, Screenshot, removebg, campaign names, or card numbers. If the name is internal, use the honest public product category from the handoff, such as TrulyBlue screen glasses or TrulyBlue polarised sunglasses.

Copy structure:
- Hook: a specific, scroll-stopping situation or observation; do not start with a file name.
- Caption: natural spoken language with a concrete scene, one useful/product-specific point, and no template filler.
- CTA: one human next action matched to the format: comment, save, share, visit profile, or shop.
- Hashtags: 3–6 relevant tags based on the audience and angle, not a generic block.

Rules:
- Every asset gets a different creative idea, not just a different product name. Hooks, captions, and CTAs must be unique across the batch.
- Sound South African, confident, practical, stylish and lightly witty where it fits.
- Do not say “tap to see”, “click below”, “this product is being used for”, “fits your workday”, “was made for days like this”, “link in bio”, or other internal/test-card language.
- Do not make medical, guaranteed, clinical, or unsupported performance claims.
- Keep the first two caption lines strong before Instagram's “more” fold.
- Keep Reels concise; use a question or action when it genuinely earns engagement.
- Never use a generic filler sentence such as “keeps the look clean” without naming the scene, audience problem, or useful product point.
"""


def _compact_ai_context(value: Any, depth: int = 0) -> Any:
    if depth > 2:
        return str(value)[:240]
    if isinstance(value, str):
        return value[:500]
    if isinstance(value, list):
        return [_compact_ai_context(item, depth + 1) for item in value[:8]]
    if isinstance(value, dict):
        keys = list(value)[:12]
        return {key: _compact_ai_context(value[key], depth + 1) for key in keys}
    return value


def build_writer_drafts(
    edit_planner_summary: dict[str, Any],
    market_research: dict[str, Any],
    *,
    limit: int = 5,
    ai_runner: AIModelRunner | None = None,
) -> dict[str, Any]:
    picker_input = market_research.get("content_picker_input", {})
    recommendations = market_research.get("content_recommendations", [])
    learning = _compact_ai_context(market_research.get("learning_worker_summary", {}))
    research_posting_windows = _research_posting_windows(market_research)
    plans = edit_planner_summary.get("edit_plans", [])[:limit]
    used_hooks: set[str] = set()
    used_ctas: set[str] = set()
    used_captions: set[str] = set()
    drafts = []
    for index, plan in enumerate(plans):
        draft = _build_one_draft(
            plan,
            picker_input,
            recommendations,
            research_posting_windows,
            learning,
            post_index=index,
            used_hooks=used_hooks,
            used_ctas=used_ctas,
            used_captions=used_captions,
        )
        if ai_runner is not None:
            ai_copy = ai_runner.run_json(
                "writer",
                {
                    "asset": {
                        "name": draft.get("asset_name"),
                        "category": draft.get("category"),
                        "media_kind": draft.get("media_kind"),
                        "visual_role": draft.get("visual_role"),
                    },
                    "strategy": {
                        "audience": draft.get("persona"),
                        "problem": draft.get("problem"),
                        "angle": draft.get("content_angle"),
                        "product_trait": draft.get("product_trait"),
                        "format": draft.get("post_type"),
                        "cta_direction": draft.get("cta_direction"),
                    },
                    "learning": learning,
                    "owner_feedback": _compact_ai_context(market_research.get("owner_feedback_summary", {})),
                    "avoid": {"hooks": sorted(used_hooks), "ctas": sorted(used_ctas), "captions": sorted(used_captions)},
                },
                output_schema="object with hook, caption, cta, hashtags (array), alt_text and cover_text",
            )
            draft.update(_normalise_ai_copy(ai_copy))
            draft["generation_mode"] = "ai_model"
            draft["ai_metadata"] = ai_copy.get("ai_metadata", {})
            draft["quality_check"] = check_post_quality(draft, draft["post_type"])
        used_hooks.add(draft["hook"])
        used_ctas.add(draft["cta"])
        used_captions.add(draft["caption"])
        drafts.append(draft)
    return {
        "worker_name": "writer_worker",
        "brand": "TrulyBlue",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "complete_ai" if ai_runner is not None else "complete",
        "ai_required": ai_runner is not None,
        "writer_prompt": WRITER_PROMPT,
        "research_run_id": edit_planner_summary.get("research_run_id", ""),
        "draft_count": len(drafts),
        "unique_hooks": len({draft["hook"] for draft in drafts}) == len(drafts),
        "unique_ctas": len({draft["cta"] for draft in drafts}) == len(drafts),
        "unique_captions": len({draft["caption"] for draft in drafts}) == len(drafts),
        "quality_failures": [
            {"asset_name": draft["asset_name"], "issues": draft["quality_check"]["issues"]}
            for draft in drafts
            if not draft["quality_check"]["passed"]
        ],
        "drafts": drafts,
        "next_agent_step": "Send drafts to the post prep worker.",
    }


def _normalise_ai_copy(ai_copy: dict[str, Any]) -> dict[str, Any]:
    required = ("hook", "caption", "cta", "alt_text", "cover_text")
    missing = [field for field in required if not str(ai_copy.get(field, "")).strip()]
    hashtags = ai_copy.get("hashtags")
    if missing or not isinstance(hashtags, list) or not hashtags:
        raise ValueError(f"AI writer output missing required fields: {missing or ['hashtags']}")
    clean_tags = [str(tag).strip() for tag in hashtags if str(tag).strip().startswith("#")]
    if not clean_tags:
        raise ValueError("AI writer output did not contain valid hashtags")
    return {
        "hook": str(ai_copy["hook"]).strip(),
        "caption": str(ai_copy["caption"]).strip(),
        "cta": str(ai_copy["cta"]).strip(),
        "hashtags": clean_tags[:8],
        "alt_text": str(ai_copy["alt_text"]).strip(),
        "cover_text": str(ai_copy["cover_text"]).strip(),
        "hook_variants": [str(ai_copy["hook"]).strip()],
        "cta_variants": [str(ai_copy["cta"]).strip()],
    }


def write_writer_files(summary: dict[str, Any], output_dir: Path | str) -> dict[str, str]:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    json_path = output / "writer_worker.json"
    markdown_path = output / "writer_worker.md"
    json_path.write_text(json.dumps(summary, indent=2, sort_keys=True), encoding="utf-8")
    markdown_path.write_text(render_writer_markdown(summary), encoding="utf-8")
    return {"json_path": str(json_path), "markdown_path": str(markdown_path)}


def render_writer_markdown(summary: dict[str, Any]) -> str:
    lines = [
        "# Dave Writer Worker",
        "",
        f"Generated: {summary['created_at']}",
        "",
        f"Drafts created: {summary['draft_count']}",
        f"All hooks unique: {summary.get('unique_hooks', False)}",
        f"All CTAs unique: {summary.get('unique_ctas', False)}",
        "",
        "## Drafts",
        "",
    ]
    for index, draft in enumerate(summary.get("drafts", []), start=1):
        lines.append(f"{index}. **{draft['asset_name']}** — {draft['post_type']}")
        lines.append(f"   - Hook: {draft['hook']}")
        lines.append(f"   - Caption: {draft['caption']}")
        lines.append(f"   - CTA: {draft['cta']}")
        lines.append(f"   - Hashtags: {' '.join(draft['hashtags'])}")
        lines.append(f"   - Cover text: {draft['cover_text']}")
        lines.append(f"   - Alt text: {draft['alt_text']}")
        lines.append(f"   - Quality passed: {draft['quality_check']['passed']}")
        lines.append(f"   - Hook variants: {' | '.join(draft['hook_variants'])}")
        lines.append(f"   - CTA variants: {' | '.join(draft['cta_variants'])}")
        lines.append("")
    lines.extend(["## Next step", "", summary.get("next_agent_step", ""), ""])
    return "\n".join(lines)


# --- product-aware trait extraction -----------------------------------------

COLOR_WORDS = {
    "black": "deep black",
    "white": "clean white",
    "grey": "soft grey",
    "gray": "soft grey",
    "pink": "warm pink",
    "blue": "bold blue",
    "navy": "navy blue",
    "green": "fresh green",
    "purple": "rich purple",
    "yellow": "bright yellow",
    "red": "striking red",
    "tan": "warm tan",
    "brown": "earthy brown",
    "salmon": "soft salmon",
    "turquoise": "cool turquoise",
    "charcoal": "smoky charcoal",
    "coral": "sunset coral",
    "gold": "golden",
    "crystal": "clear crystal",
    "demi": "classic demi",
}

PRODUCT_WORDS = {
    "strap": "strap",
    "chain": "chain strap",
    "case": "case",
    "pouch": "pouch",
    "wipe": "lens wipes",
    "cloth": "cleaning cloth",
    "cleaner": "lens cleaner",
    "reader": "reading glasses",
    "kids": "kids glasses",
    "nose pad": "nose pads",
}

CATEGORY_PRODUCT_WORDS = {
    "reading_glasses": "screen glasses",
    "blue_light": "screen glasses",
    "sunglasses": "polarised sunglasses",
    "kids_glasses": "kids screen glasses",
    "accessory": "eyewear accessory",
}


def _product_traits(asset_name: str, category: str) -> dict[str, str]:
    stem = Path(asset_name).stem
    lower = stem.lower()
    color = next((pretty for word, pretty in COLOR_WORDS.items() if word in lower), "")
    product = next((pretty for word, pretty in PRODUCT_WORDS.items() if word in lower), "")
    if not product:
        if category == "sunglasses":
            product = "polarised sunglasses"
        elif category == "kids_glasses":
            product = "kids glasses"
        elif category == "accessory":
            product = "eyewear accessory"
        else:
            product = CATEGORY_PRODUCT_WORDS.get(category, "eyewear")
    raw_display_name = stem.replace("-", " ").replace("_", " ").strip()
    opaque_name = bool(re.fullmatch(r"(?:oct[\s_-]*)?\d+", lower.strip("-_ ")))
    internal_name = opaque_name or any(token in lower for token in ("screenshot", "removebg", "fotor", "snip ", "full", "card ", "campaign"))
    display_name = f"TrulyBlue {product}" if internal_name else raw_display_name
    return {"display_name": display_name, "color": color, "product": product}


def _stable_pick(options: list[str], asset_name: str, salt: int, used: set[str] | None = None) -> str:
    """Deterministically pick an option per asset, skipping already-used copy."""
    if not options:
        return ""
    digest = int(hashlib.sha1(f"{asset_name}:{salt}".encode()).hexdigest(), 16)
    ordered = options[digest % len(options):] + options[: digest % len(options)]
    if used:
        for option in ordered:
            if option not in used:
                return option
    return ordered[0]


# --- unique copy libraries ---------------------------------------------------

def _hook_options(traits: dict[str, str], angle: str) -> list[str]:
    name = traits["display_name"]
    color = traits["color"]
    product = traits["product"]
    color_bit = f"{color} " if color else ""
    if angle == "outdoor_glare":
        return [
            "The sun is doing the most — your eyes shouldn't have to.",
            "Bright-day plans? Start with the pair you will actually wear.",
            "POV: the glare shows up before the good outfit does.",
            "A sunny day needs more than a good playlist.",
            "When the light gets loud, keep the look effortless.",
        ]
    if angle == "eyewear_care":
        return [
            f"Your lenses deserve better than a shirt corner — {name}.",
            f"The 10-second habit that keeps every pair like new: {name}.",
            f"Blurry isn't your prescription. It's your smudges. {name} fixes that.",
            f"Small kit, big difference: {name}.",
        ]
    if angle == "screen_comfort":
        return [
            "Screens all day? Make visual comfort part of the setup.",
            "One more tab, one more meeting — keep the screen day comfortable.",
            "If your day lives online, your eyewear should keep up.",
            "The 2pm screen slump is real. Make the view feel easier.",
            "Long screen day ahead? Start with the right pair.",
        ]
    if angle == "parent_screen_time":
        return [
            f"Little eyes, long school screens — {name} has them covered.",
            f"Homework happens on screens now. {name} makes it easier.",
        ]
    return [
        f"Some frames just work. {color_bit}{name} is one of them.",
        f"Not loud. Just right. {name}.",
        f"The {color_bit}{product} that finishes the outfit: {name}.",
        f"Everyday {product}, upgraded — {name}.",
    ]


def _cta_options(traits: dict[str, str], angle: str) -> list[str]:
    name = traits["display_name"]
    product = traits["product"]
    if angle == "outdoor_glare":
        return [
            f"Would you wear {name} for your next bright-day drive?",
            f"Save {name} for the next proper sunny day.",
            f"Which look gets your vote: {name} or your current pair?",
        ]
    if angle == "eyewear_care":
        return [
            f"Add {name} to your next order.",
            f"Keep a {product} pack wherever your glasses go.",
            f"Grab {name} before your next clean-lens emergency.",
        ]
    if angle == "screen_comfort":
        return [
            f"Save {name} for your next long screen day.",
            f"See the {product} range for your desk setup.",
            f"Send this to the teammate with 37 open tabs — {name}.",
            f"Choose your screen pair before the next workday: {name}.",
            f"Which screen-day habit would you change first? Start with {name}.",
        ]
    return [
        f"See {name} up close — link in bio.",
        f"Find your fit with {name}.",
        f"Style it your way with {name}.",
    ]


def _caption_options(traits: dict[str, str], angle: str, recommendations: list[str]) -> list[str]:
    name = traits["display_name"]
    color = traits["color"]
    product = traits["product"]
    color_line = f" The {color} finish keeps it easy to style." if color else ""
    if angle == "outdoor_glare":
        return [
            f"The sun is doing the most. {name} keeps the bright-day look sharp without making the outfit work too hard.{color_line}",
            f"You can tell a good sunny-day pair by what happens when the light hits. {name} keeps the look clean and the view comfortable.{color_line}",
            f"Morning drive, lunch outside, golden hour. {name} is ready for the whole bright-day itinerary.{color_line}",
        ]
    if angle == "eyewear_care":
        return [
            f"Every pair of glasses has a worst enemy: fingerprints. {name} clears them in seconds, no scratches, no streaks. Keep one at your desk, one in the car.",
            f"Clean lenses change how the whole day looks. {name} makes it a two-second habit instead of a shirt-corner gamble.",
        ]
    if angle == "screen_comfort":
        return [
            f"Tabs, meetings, messages, repeat. {name} brings visual comfort to the desk setup without taking over your look.{color_line}",
            f"When the screen day runs long, {name} keeps visual comfort part of the routine from first login to last scroll.{color_line}",
            f"One more email? Make the view more comfortable before you open it. {name} is a practical addition to a screen-heavy day.{color_line}",
            f"The best desk setup is the one you actually use. Add {name} to the routine that starts when the laptop opens.{color_line}",
            f"From first login to last scroll, {name} brings a little more comfort to a screen-heavy day.{color_line}",
        ]
    return [
        f"{name} — the {product} that doesn't try too hard.{color_line} Made to be worn daily and noticed quietly.",
        f"Some things earn their spot in the rotation. {name} is one of them.{color_line}",
    ]


def _hashtag_options(traits: dict[str, str], category: str, asset_name: str) -> list[str]:
    base = ["#TrulyBlue", "#Eyewear"]
    color = traits["color"].split()[-1].title() if traits["color"] else ""
    per_category = {
        "sunglasses": ["#Sunglasses", "#PolarisedSunglasses", "#SunStyle", "#GlareFree", "#SummerEssentials"],
        "accessory": ["#LensCare", "#EyewearCare", "#CleanLenses", "#EyewearAccessories"],
        "kids_glasses": ["#KidsGlasses", "#ScreenTimeKids", "#HealthyHabits"],
        "lifestyle_style": ["#EyewearStyle", "#DailyFit", "#StyleDetails"],
        "reading_glasses": ["#BlueLight", "#ScreenComfort", "#WorkdayEssentials"],
    }
    pool = per_category.get(category, per_category["reading_glasses"])
    picked = [_stable_pick(pool, asset_name, salt) for salt in range(3)]
    tags = base + list(dict.fromkeys(picked))
    if color:
        tags.append(f"#{color}Accents")
    return tags[:8]


def _build_one_draft(
    plan: dict[str, Any],
    picker_input: dict[str, Any],
    recommendations: list[str],
    research_posting_windows: list[str],
    learning: dict[str, Any] | None = None,
    *,
    post_index: int = 0,
    used_hooks: set[str] | None = None,
    used_ctas: set[str] | None = None,
    used_captions: set[str] | None = None,
) -> dict[str, Any]:
    post_type = _post_type_for(plan)
    angle = str(plan.get("content_angle", "style"))
    asset_name = str(plan.get("asset_name", "Unknown asset"))
    category = str(plan.get("category", "eyewear"))
    traits = _product_traits(asset_name, category)

    hook_pool = _hook_options(traits, angle)
    cta_pool = _cta_options(traits, angle)
    caption_pool = _caption_options(traits, angle, recommendations)

    hook = _stable_pick(hook_pool, asset_name, 1, used_hooks)
    cta = _stable_pick(cta_pool, asset_name, 2, used_ctas)
    caption = _stable_pick(caption_pool, asset_name, 3, used_captions)
    learning_guidance = _learning_guidance_for_asset(asset_name, learning)
    caption = _apply_learning_to_caption(caption, traits, learning_guidance)
    caption = _fit_caption(caption, post_type)
    cover_text = str(plan.get("cover_text", "")).strip() or _cover_text_for(traits, angle)
    hashtags = _hashtag_options(traits, category, asset_name)
    alt_text = _alt_text_for(traits, angle)

    posting_window = _posting_window_for(post_type, post_index, research_posting_windows)
    writer_metadata = {
        "source_edit_mode": plan.get("edit_mode", ""),
        "source_writer_brief": plan.get("writer_brief", ""),
        "evidence_strength": picker_input.get("evidence_strength", "medium"),
        "priority_angles": picker_input.get("priority_angles", []),
        "cta_direction": picker_input.get("cta_direction", []),
        "music_direction": plan.get("music_direction", ""),
        "post_index": post_index,
        "posting_window_source": "instagram_performance_research" if research_posting_windows else "default_post_type_window",
        "learning_applied": bool(learning_guidance),
        "learning_guidance": learning_guidance,
        "picker_reasons": list(plan.get("picker_reasons", [])),
        "product_traits": traits,
    }
    draft = {
        "asset_name": asset_name,
        "asset_id": plan.get("asset_id") or plan.get("id", ""),
        "drive_url": plan.get("drive_url") or plan.get("webViewLink", ""),
        "local_path": plan.get("local_path", ""),
        "mime_type": plan.get("mime_type") or plan.get("mimeType", ""),
        "path": plan.get("path", ""),
        "category": category,
        "is_lifestyle": bool(plan.get("is_lifestyle")),
        "post_type": post_type,
        "posting_window": posting_window,
        "generation_mode": "existing_asset",
        "hook": hook,
        "caption": caption,
        "cta": cta,
        "hashtags": hashtags,
        "cover_text": cover_text,
        "alt_text": alt_text,
        "hook_variants": _unique_head(hook_pool, hook),
        "caption_variants": _unique_head(caption_pool, caption),
        "cta_variants": _unique_head(cta_pool, cta),
        "edit_plan": plan.get("media_edit_plan", {}),
        "writer_prompt": WRITER_PROMPT,
        "reason": _draft_reason(traits, angle, learning_guidance),
        "learning_summary": _draft_learning_summary(plan, learning_guidance),
        "writer_metadata": writer_metadata,
    }
    draft["quality_check"] = check_post_quality(draft, post_type)
    return draft


def _unique_head(pool: list[str], chosen: str) -> list[str]:
    ordered = [chosen] + [item for item in pool if item != chosen]
    return ordered[:3]


def _learning_guidance_for_asset(asset_name: str, learning: dict[str, Any] | None) -> list[str]:
    if not isinstance(learning, dict):
        return []
    owner_feedback = learning.get("owner_feedback_summary", {}) or {}
    lessons = list(owner_feedback.get("change_lessons", [])) + list(owner_feedback.get("rejection_lessons", []))
    general = list(learning.get("next_run_guidance", []))
    stem = Path(asset_name).stem.lower()
    matched = [str(item) for item in lessons if stem in str(item).lower()]
    adaptive_terms = ("generic", "before/after", "before_after", "problem_solution", "problem-to-solution")
    if matched:
        return matched + [str(item) for item in general if any(term in str(item).lower() for term in adaptive_terms)]
    return [str(item) for item in general if any(term in str(item).lower() for term in adaptive_terms)]


def _apply_learning_to_caption(caption: str, traits: dict[str, str], learning_guidance: list[str]) -> str:
    joined = " ".join(learning_guidance).lower()
    if not joined:
        return caption
    name = traits["display_name"]
    if "problem_solution" in joined or "problem-to-solution" in joined:
        return f"Problem: everyday smudges make the view feel dull. Solution: {name} clears the distraction quickly, so your lenses look ready for the day."
    if "before/after" in joined or "before after" in joined or "before_after" in joined:
        return f"Before/after check: smudged lenses make every pair feel tired. {name} brings the clear view back in seconds, so your glasses look ready before you leave the house."
    if "generic" in joined:
        return f"{name} gets a more specific job in this post: show the exact daily problem it solves, then make the next step clear."
    return caption


def _draft_reason(traits: dict[str, str], angle: str, learning_guidance: list[str]) -> str:
    reason = f"Written specifically for {traits['display_name']} ({traits['product']}) using the {angle} angle."
    if learning_guidance:
        reason += " Updated from owner feedback in the learning report."
    return reason


def _draft_learning_summary(plan: dict[str, Any], learning_guidance: list[str]) -> dict[str, Any]:
    picker_reasons = list(plan.get("picker_reasons", []))
    return {
        "picker_reasons": picker_reasons,
        "writer_learning_applied": bool(learning_guidance),
        "writer_learning_guidance": learning_guidance,
        "visible_notes": [*picker_reasons, *learning_guidance],
    }


def _fit_caption(caption: str, post_type: str) -> str:
    from trulyblue_os.quality import MAX_CAPTION_LENGTH

    max_len = MAX_CAPTION_LENGTH.get(post_type, 300)
    if len(caption) <= max_len:
        return caption
    cut = caption[: max_len - 1]
    if "." in cut:
        cut = cut.rsplit(".", 1)[0] + "."
    return cut


def _post_type_for(plan: dict[str, Any]) -> str:
    fmt = str(plan.get("recommended_format", "")).lower()
    if "reel" in fmt:
        return "reel"
    if "story" in fmt:
        return "story"
    return "feed_post"


def _posting_window_for(post_type: str, post_index: int = 0, research_windows: list[str] | None = None) -> str:
    if research_windows:
        return research_windows[post_index % len(research_windows)]
    windows = {"story": ["12:30", "13:15"], "reel": ["18:00", "19:00"], "feed_post": ["17:30", "18:30", "08:30"]}
    options = windows.get(post_type, ["18:00"])
    return options[post_index % len(options)]


def _research_posting_windows(market_research: dict[str, Any]) -> list[str]:
    handoff = market_research.get("instagram_performance_handoff", {}) or {}
    scheduler = handoff.get("scheduler_handoff", {}) or {}
    windows = []
    for item in scheduler.get("recommended_windows_sast", []) or []:
        time = str(item.get("time", "")).strip()
        if time:
            windows.append(time)
    return windows


def _cover_text_for(traits: dict[str, str], angle: str) -> str:
    name = traits["display_name"].upper()
    short = name.split()[0][:12]
    if angle == "outdoor_glare":
        return f"{short} · SUN READY"
    if angle == "eyewear_care":
        return f"{short} · CLEAR LENSES"
    if angle == "screen_comfort":
        return f"{short} · SCREEN RELIEF"
    return f"{short} · TRULYBLUE"


def _alt_text_for(traits: dict[str, str], angle: str) -> str:
    color = f"{traits['color']} " if traits["color"] else ""
    return (
        f"TrulyBlue {color}{traits['product']} named {traits['display_name']}, "
        f"shown for a {angle.replace('_', ' ')} social post."
    )
