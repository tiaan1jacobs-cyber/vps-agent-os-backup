from __future__ import annotations

import html
import json
import base64
import re
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Any

from trulyblue_os.instagram_competitor_research import build_instagram_performance_handoff

SearchFetcher = Callable[[str], str]

RESEARCH_AGENT_PROMPT = """You are the Daily Research Worker for TrulyBlue.

Who TrulyBlue is:
- TrulyBlue is a South African premium blue-light blocking eyewear brand and sub-brand of Truly Group.
- Niche: blue-light blocking glasses, polarised sunglasses, kids eyewear, and lens-care accessories.
- Primary market: South Africa. Currency: ZAR. Timezone: SAST.
- Tagline: A Real-World Solution to Combat Digital Eye Strain.

Role boundary:
You do not decide how many posts, reels, or stories get published today. The Content Planner decides the 2-5 output mix later. Your job is to give the planner structured daily intelligence: strongest topics, personas, hooks, timing windows, visual patterns, competitor/context signals, and what to avoid.

Primary input rule:
Use today's asset briefing or content inventory as the directional source when available. Only research angles that map to available categories, active personas, and approved anchors. If asset briefing/inventory is missing, log the missing input and continue from local brand rules and available reports.

Research focus:
- Persona A: screen-heavy professionals, WFH, productivity, eye strain, late nights, screen fatigue.
- Persona B: concerned parents, kids screen time, school tablets, bedtime routines.
- Persona C: style-first adults, eyewear style, OOTD, accessories.
- Persona D: sun and outdoor lifestyle, SA outdoor moments, polarised sunglasses.

Avoid:
- Generic ecommerce pages unless they reveal useful strategy.
- Dictionary/definition pages, medical virus pages, generic viral news, app-store/screen-mirroring noise.
- Competitor names in final published copy.
- Unsupported medical/clinical/regulatory claims.
- Specific prices, stock, SKU, or offers unless verified.

Approved benefit language only:
reduce eye strain; improve sleep; increase productivity; enhanced visual comfort; preventative.

Output exactly these markdown sections:
Daily Research — TrulyBlue — {today YYYY-MM-DD}
1. Top 10 trending IG/TikTok hooks (last 24 hours)
2. Top 5 caption styles working right now
3. Best posting windows today (SAST)
4. Visual + aesthetic patterns trending
5. Competitor moves (last 24 hours)
6. Recommendations for today's content

If a claim is not sourceable, write “no clear pattern this week”. Keep the report under 1500 words, scannable, and useful for the Content Planner.

7. Instagram competitor research via Apify (read-only)
- Apify is a research-only source. Live Instagram posting stays on Composio. X/Twitter stays read-only.
- Skip this section entirely if APIFY_TOKEN is missing; report the exact blocker and fall back to the web search / Instaloader paths.
- Free-tier safety rules:
  - Max 5 profiles OR 5 hashtags per run.
  - Max 20 results per profile / hashtag.
  - Date window: only posts from the last 30 days.
  - Track monthly result usage in `~/.dave/apify_usage.json`; abort if the free-tier cap would be exceeded.
  - Never fabricate engagement. Use only what the Apify actor returns.
- Output contract for this section:
  - Tool: `apify/instagram-scraper`
  - Profiles attempted / returned / blocked
  - Date window
  - Total posts collected
  - Monthly Apify usage (X / 5000 results)
  - Blocker (if any)
  - Top hooks, top hashtags, posting times seen, engagement patterns
"""

DAILY_REPORT_SECTIONS = [
    "1. Top 10 trending IG/TikTok hooks (last 24 hours)",
    "2. Top 5 caption styles working right now",
    "3. Best posting windows today (SAST)",
    "4. Visual + aesthetic patterns trending",
    "5. Competitor moves (last 24 hours)",
    "6. Recommendations for today's content",
]

DEFAULT_QUERIES = [
    "eyewear brand Instagram reels examples",
    "sunglasses Instagram reel ideas",
    "blue light glasses viral video hooks",
    "how brands turn long-form videos into short reels",
    "viral reel hook examples for product brands",
    "eyewear accessories lens wipes social media content",
    "screen time kids blue light glasses parent marketing",
]

RELEVANCE_HINTS = {
    "include_any": [
        "eyewear",
        "glasses",
        "sunglasses",
        "blue light",
        "reel",
        "video",
        "clip",
        "hook",
        "instagram",
        "tiktok",
        "viral",
        "caption",
        "music",
        "cleaning",
        "clean",
        "demo",
    ],
    "exclude_any": [
        "wikipedia",
        "hex code",
        "shade of blue",
        "color blue",
        "colour blue",
        "rgb",
        "cmyk",
        "nanometres",
        "top 100 brands",
        "list of brands",
        "world's best brands",
        "worlds best brands",
        "most valuable brands",
        "viral definition",
        "definition & meaning",
        "meaning of viral",
        "viral infection",
        "from a virus",
        "from viruses",
        "caused by a virus",
        "viral news",
        "screen mirroring",
        "apps on google play",
        "app store",
        "trending memes",
        "social media gossip",
        "imdb",
        "directed by",
        "outbreak of a virus",
        "human population",
    ],
    "prefer_any": [
        "viral",
        "hook",
        "hooks",
        "strategy",
        "break down",
        "breakdown",
        "how to",
        "short-form",
        "captions",
        "pacing",
        "editing",
        "cut",
        "reels",
    ],
    "deprioritize_any": [
        "buy",
        "shop",
        "affordable",
        "prescription lenses",
        "free shipping",
        "online store",
        "frames starting at",
    ],
}

PATTERNS = {
    "hook_patterns": {
        "screen_time": ["screen time", "screen-time", "screens"],
        "sleep_routine": ["sleep", "night routine", "bedtime"],
        "eye_strain": ["eye strain", "tired eyes", "visual comfort"],
        "style_identity": ["style", "outfit", "fashion", "lifestyle"],
        "outdoor_glare": ["glare", "sun", "outdoor", "beach"],
    },
    "format_patterns": {
        "before_after": ["before and after", "before/after", "transformation"],
        "short_reel": ["reel", "short", "tiktok", "quick"],
        "close_up": ["close up", "close-up", "product close", "macro"],
        "routine": ["routine", "day in the life", "everyday"],
        "cleaning_demo": ["clean", "cleaning", "wipe", "smudge"],
    },
    "cta_patterns": {
        "comfort": ["comfort", "comfortable", "visual comfort"],
        "shop_pair": ["shop", "choose", "find a pair", "pair"],
        "routine_addon": ["routine", "add", "essentials", "care"],
        "learn_more": ["learn", "guide", "tips"],
    },
}


def fetch_duckduckgo_html(query: str) -> str:
    url = "https://duckduckgo.com/html/?q=" + urllib.parse.quote(query)
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 TrulyBlueResearchBot/1.0"})
    with urllib.request.urlopen(request, timeout=20) as response:
        return response.read().decode("utf-8", errors="replace")


def fetch_bing_html(query: str) -> str:
    url = "https://www.bing.com/search?q=" + urllib.parse.quote(query)
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 TrulyBlueResearchBot/1.0"})
    with urllib.request.urlopen(request, timeout=20) as response:
        return response.read().decode("utf-8", errors="replace")


def fetch_url_html(url: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 TrulyBlueResearchBot/1.0"})
    with urllib.request.urlopen(request, timeout=25) as response:
        return response.read().decode("utf-8", errors="replace")


def parse_duckduckgo_results(html_text: str, query: str) -> list[dict[str, str]]:
    title_matches = list(
        re.finditer(
            r'<a[^>]+class="result__a"[^>]+href="(?P<href>[^"]+)"[^>]*>(?P<title>.*?)</a>',
            html_text,
            flags=re.IGNORECASE | re.DOTALL,
        )
    )
    snippet_matches = list(
        re.finditer(
            r'<a[^>]+class="result__snippet"[^>]*>(?P<snippet>.*?)</a>',
            html_text,
            flags=re.IGNORECASE | re.DOTALL,
        )
    )
    results = []
    for index, match in enumerate(title_matches):
        title = _clean_html(match.group("title"))
        url = _decode_duckduckgo_url(match.group("href"))
        snippet = ""
        if index < len(snippet_matches):
            snippet = _clean_html(snippet_matches[index].group("snippet"))
        if title and url:
            results.append({"query": query, "title": title, "url": url, "snippet": snippet})
    return results


def parse_bing_results(html_text: str, query: str) -> list[dict[str, str]]:
    blocks = re.split(r'<li class="b_algo"', html_text, flags=re.IGNORECASE)[1:]
    results = []
    for block in blocks:
        block = block.split('<li class="b_algo"', 1)[0]
        link = re.search(r'<h2[^>]*>\s*<a[^>]+href="(?P<href>[^"]+)"[^>]*>(?P<title>.*?)</a>\s*</h2>', block, flags=re.IGNORECASE | re.DOTALL)
        if not link:
            continue
        snippet = re.search(r'<p[^>]*>(?P<snippet>.*?)</p>', block, flags=re.IGNORECASE | re.DOTALL)
        results.append(
            {
                "query": query,
                "title": _clean_html(link.group("title")),
                "url": _decode_bing_url(link.group("href")),
                "snippet": _clean_html(snippet.group("snippet")) if snippet else "",
            }
        )
    return results


def collect_market_research(
    queries: list[str] | None = None,
    *,
    fetcher: SearchFetcher = fetch_bing_html,
    max_results_per_query: int = 5,
) -> list[dict[str, str]]:
    items: list[dict[str, str]] = []
    for query in queries or DEFAULT_QUERIES:
        html_text = fetcher(query)
        parsed = parse_bing_results(html_text, query=query) or parse_duckduckgo_results(html_text, query=query)
        items.extend(parsed)
    filtered = _filter_relevant_results(items)
    ranked = sorted(filtered, key=_result_priority, reverse=True)
    query_count = len(queries or DEFAULT_QUERIES)
    return _dedupe_results(ranked)[: max_results_per_query * query_count]


def collect_source_research(urls: list[str], *, fetcher: Callable[[str], str] = fetch_url_html) -> list[dict[str, str]]:
    items = []
    for url in urls:
        html_text = fetcher(url)
        title = _extract_title(html_text) or url
        text = _extract_page_text(html_text)
        items.append({"query": "source_url", "title": title, "url": url, "snippet": text[:500]})
    return items


def analyse_market_patterns(
    items: list[dict[str, str]],
    *,
    social_research: dict[str, Any] | None = None,
    drive_briefing: dict[str, Any] | None = None,
    instagram_competitor_status: dict[str, Any] | None = None,
    apify_social_research: dict[str, Any] | None = None,
) -> dict[str, Any]:
    social_research = social_research or {}
    drive_briefing = drive_briefing or {}
    instagram_competitor_status = instagram_competitor_status or {}
    apify_social_research = apify_social_research or {}
    text_by_item = [_searchable_text(item) for item in items]
    matched = {section: _matched_patterns(patterns, text_by_item) for section, patterns in PATTERNS.items()}
    recommendations = _recommend_actions(matched)
    content_picker_input = _build_content_picker_input(matched, items)
    detailed_research_brief = _build_detailed_research_brief(items, matched, recommendations, content_picker_input)
    instagram_performance_handoff = _build_instagram_performance_handoff(
        instagram_competitor_status,
        apify_social_research,
    )
    return {
        "brand": "TrulyBlue",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "research_type": "external_search_market_research",
        "research_agent_prompt": RESEARCH_AGENT_PROMPT,
        "asset_briefing_loaded": bool(drive_briefing.get("asset_briefing_loaded")),
        "drive_briefing_status": drive_briefing,
        "verified_last_24h_social_sources": _has_connected_social_items(social_research),
        "social_source_status": social_research,
        "instagram_competitor_status": instagram_competitor_status,
        "apify_social_research": apify_social_research,
        "instagram_performance_handoff": instagram_performance_handoff,
        "drive_input_status": _drive_input_status_text(drive_briefing),
        "known_limitations": [
            _drive_limitation_text(drive_briefing),
            _social_limitation_text(social_research),
            _apify_limitation_text(apify_social_research),
        ],
        "source_count": len(items),
        "sources": items,
        **matched,
        "content_recommendations": recommendations,
        "content_picker_input": content_picker_input,
        "detailed_research_brief": detailed_research_brief,
        "next_agent_step": "Feed these patterns into the content opportunity scorer and AI writer.",
    }


def _build_instagram_performance_handoff(
    instagram_competitor_status: dict[str, Any],
    apify_social_research: dict[str, Any],
) -> dict[str, Any]:
    apify_items = [
        item
        for item in apify_social_research.get("items", []) or []
        if not item.get("empty") and str(item.get("caption") or "").strip()
    ]
    if apify_items:
        return build_instagram_performance_handoff(apify_items)
    embedded = ((instagram_competitor_status.get("analysis") or {}).get("performance_handoff") or {})
    if embedded:
        return embedded
    return build_instagram_performance_handoff([])


def _apify_limitation_text(apify_social_research: dict[str, Any]) -> str:
    if not apify_social_research:
        return "Apify Instagram research is optional and not configured; skipping it."
    if not apify_social_research.get("token_present"):
        return "Apify token missing. Set APIFY_TOKEN or write ~/.dave/apify_token; otherwise this run falls back to web search + Instaloader session."
    if apify_social_research.get("blocker"):
        return f"Apify Instagram research: {apify_social_research['blocker']}"
    return f"Apify Instagram research: {len(apify_social_research.get('items', []))} posts collected (free-tier usage {apify_social_research.get('results_used_before', 0)}/{apify_social_research.get('monthly_cap', 0)})."


def _build_detailed_research_brief(
    items: list[dict[str, str]],
    matched: dict[str, dict[str, Any]],
    recommendations: list[str],
    content_picker_input: dict[str, Any],
) -> dict[str, Any]:
    source_notes = [_source_quality_note(item) for item in items]
    angles = _content_angles_from_patterns(matched)
    return {
        "objective": "Find current social content ideas for TrulyBlue eyewear, sunglasses, lens care, and eye-comfort content.",
        "prompt_used": RESEARCH_AGENT_PROMPT,
        "source_quality": {
            "usable_source_count": len(items),
            "useful_strategy_source_count": sum(1 for note in source_notes if note.get("quality") == "useful"),
            "weak_source_count": sum(1 for note in source_notes if note.get("quality") == "weak"),
            "confidence_basis": _confidence_basis(source_notes, matched),
            "notes": source_notes,
        },
        "content_angles": angles,
        "hook_library": _hook_library(matched),
        "format_library": _format_library(matched),
        "cta_library": _cta_library(matched),
        "what_dave_should_make_next": recommendations,
        "what_to_avoid": [
            "Do not use medical guarantees or claims like clinically proven, cures, treats, or doctor recommended.",
            "Do not copy competitor names into published captions.",
            "Do not trust generic ecommerce pages as creative proof unless they show a useful content pattern.",
            "Do not post from missing or fuzzy-matched source media.",
        ],
        "handoff_to_content_picker": content_picker_input,
    }


def _source_quality_note(item: dict[str, str]) -> dict[str, str]:
    text = _result_relevance_text(item)
    if any(word in text for word in ("hook", "reel", "strategy", "caption", "editing", "tiktok", "instagram")):
        quality = "useful"
        reason = "Shows content, hook, format, or social-platform signal."
    elif any(word in text for word in RELEVANCE_HINTS["deprioritize_any"]):
        quality = "weak"
        reason = "Looks more like a store page than a content strategy source."
    else:
        quality = "medium"
        reason = "Relevant to eyewear, but creative strategy signal is limited."
    return {
        "title": item.get("title", "Untitled"),
        "url": item.get("url", ""),
        "query": item.get("query", ""),
        "quality": quality,
        "reason": reason,
    }


def _confidence_basis(source_notes: list[dict[str, str]], matched: dict[str, dict[str, Any]]) -> str:
    pattern_count = sum(len(section) for section in matched.values())
    useful_count = sum(1 for note in source_notes if note.get("quality") == "useful")
    weak_count = sum(1 for note in source_notes if note.get("quality") == "weak")
    if useful_count >= 5 and pattern_count >= 4:
        return "High: enough strategy-oriented sources and multiple repeated hook/format/CTA signals."
    if useful_count >= 2 and pattern_count >= 2:
        return "Medium: some useful strategy signals exist, but source depth is still thin."
    if weak_count > useful_count:
        return "Low: most sources are store pages or weak creative evidence; use only as rough direction."
    return "Low: not enough high-quality sources; research should be expanded before relying on it."


def _drive_input_status_text(drive_briefing: dict[str, Any]) -> str:
    if drive_briefing.get("asset_briefing_loaded"):
        selected = drive_briefing.get("selected_file", {}) or {}
        return f"Composio Google Drive briefing loaded: {selected.get('name', 'selected briefing file')}."
    if drive_briefing.get("status") == "found":
        selected = drive_briefing.get("selected_file", {}) or {}
        return f"Composio Google Drive found {selected.get('name', 'a briefing file')}, but inline text was not available yet."
    if drive_briefing.get("status") == "not_found":
        return "Composio Google Drive is connected, but no TrulyBlue briefing/content inventory file was found."
    blocker = drive_briefing.get("blocker") or "Google Drive is not linked through Composio yet."
    return f"Composio Google Drive briefing not loaded: {blocker} Missing input logged: asset_briefing_and_inventory."


def _drive_limitation_text(drive_briefing: dict[str, Any]) -> str:
    if drive_briefing.get("asset_briefing_loaded"):
        return "Drive asset briefing loaded through Composio; use it as the directional source for today's planning."
    return "Drive asset briefing is not loaded yet; link Composio Google Drive or add the briefing file before Dave can do full Drive-based daily research."


def _has_connected_social_items(social_research: dict[str, Any]) -> bool:
    return any(
        item.get("window") == "last_24h"
        for platform in ("instagram", "twitter")
        for item in ((social_research.get(platform, {}) or {}).get("items", []) or [])
    )


def _social_limitation_text(social_research: dict[str, Any]) -> str:
    instagram = social_research.get("instagram", {}) or {}
    twitter = social_research.get("twitter", {}) or {}
    if instagram.get("items") or twitter.get("items"):
        missing = []
        if not instagram.get("items"):
            missing.append("Instagram returned no recent items")
        if not twitter.get("items"):
            missing.append("X/Twitter is not linked or returned no recent items")
        return "Composio social research ran; " + (", ".join(missing) if missing else "recent social items were found.")
    return "True last-24-hour Instagram/X competitor feeds are not fully connected yet; Composio status is visible in the report."


def _drive_evidence_lines(drive_briefing: dict[str, Any]) -> list[str]:
    if drive_briefing.get("asset_briefing_loaded"):
        selected = drive_briefing.get("selected_file", {}) or {}
        return [
            f"- **Google Drive:** loaded through Composio — {selected.get('name', 'selected briefing file')}.",
            f"- **Preview:** {str(drive_briefing.get('content_preview', '')).replace(chr(10), ' ')[:220]}",
        ]
    if drive_briefing.get("status") in {"found", "not_found"}:
        selected = drive_briefing.get("selected_file", {}) or {}
        file_name = selected.get("name") or "no briefing file selected"
        return [f"- **Google Drive:** {drive_briefing.get('status')} — {file_name}. {drive_briefing.get('blocker', '')}".strip()]
    return [f"- **Google Drive:** {drive_briefing.get('status', 'blocked')} — {drive_briefing.get('blocker') or 'Link with composio link googledrive.'}"]


def _social_status_line(social_research: dict[str, Any]) -> str:
    instagram = social_research.get("instagram", {}) or {}
    twitter = social_research.get("twitter", {}) or {}
    return (
        f"Instagram={instagram.get('status', 'not_checked')} "
        f"items={len(instagram.get('items', []) or [])}; "
        f"X/Twitter={twitter.get('status', 'not_checked')} "
        f"items={len(twitter.get('items', []) or [])}; "
        f"mode={social_research.get('mode', 'research_only_no_posting')}"
    )


def _social_evidence_lines(social_research: dict[str, Any]) -> list[str]:
    lines = []
    instagram = social_research.get("instagram", {}) or {}
    twitter = social_research.get("twitter", {}) or {}
    if instagram.get("items"):
        lines.append(f"- **Instagram:** read-only Composio research; {len(instagram.get('items', []))} media item(s) returned for the connected account.")
        for item in instagram.get("items", [])[:5]:
            caption = str(item.get("caption") or "").replace("\n", " ").strip()
            caption = caption[:160] + ("..." if len(caption) > 160 else "")
            insights = item.get("insights", {}) or {}
            insight_text = ", ".join(f"{key}={value}" for key, value in insights.items()) if insights else item.get("insights_blocker", "insights unavailable")
            lines.append(f"  - {item.get('timestamp', 'unknown time')} / {item.get('window', 'unknown_window')} / {item.get('media_type', 'media')} / {item.get('media_product_type', '')}: {caption or 'no caption'}")
            lines.append(f"    - View/engagement signals: {insight_text}")
    else:
        lines.append(f"- **Instagram:** {instagram.get('status', 'not_checked')} — {instagram.get('blocker') or 'no recent media returned.'}")
    if twitter.get("items"):
        lines.append(f"- **X/Twitter:** read-only Composio research; {len(twitter.get('items', []))} recent post(s) returned. Dave will not post on X.")
    else:
        lines.append(f"- **X/Twitter:** {twitter.get('status', 'not_checked')} — {twitter.get('blocker') or 'link Composio Twitter to enable real X competitor search.'}")
    return lines


def _content_angles_from_patterns(matched: dict[str, dict[str, Any]]) -> list[dict[str, str]]:
    candidates = {
        "screen_time": ("Screen-time relief", "Speak to parents/adults who spend long hours near screens."),
        "sleep_routine": ("Night routine", "Frame blue-light glasses as part of a calmer evening screen routine."),
        "eye_strain": ("Visual comfort", "Focus on reducing eye strain and improving comfort without medical guarantees."),
        "style_identity": ("Style/lifestyle", "Make the frames feel wearable, premium, and outfit-friendly."),
        "outdoor_glare": ("Outdoor glare", "Use bright outdoor/sunglasses assets for glare, sun, and lifestyle moments."),
    }
    hooks = matched.get("hook_patterns", {})
    angles = []
    for key, (title, direction) in candidates.items():
        if key in hooks:
            angles.append({"angle": title, "why_it_matters": direction, "evidence_matches": str(hooks[key].get("matches", 0))})
    return angles or [{"angle": "General product benefit", "why_it_matters": "Research did not find strong repeated angles yet.", "evidence_matches": "0"}]


def _hook_library(matched: dict[str, dict[str, Any]]) -> list[str]:
    hooks = []
    if "screen_time" in matched.get("hook_patterns", {}):
        hooks.extend(["Too much screen time today?", "Your screen routine needs one small upgrade."])
    if "outdoor_glare" in matched.get("hook_patterns", {}):
        hooks.extend(["Bright day out? Let your frames do more.", "Glare outside, comfort on."])
    if "style_identity" in matched.get("hook_patterns", {}):
        hooks.extend(["Frames that fit the outfit and the day.", "Make eye comfort look effortless."])
    if "eye_strain" in matched.get("hook_patterns", {}):
        hooks.extend(["Tired eyes after work?", "Screen-heavy day? Add visual comfort."])
    return hooks or ["Start with a simple problem/benefit hook; research needs stronger examples."]


def _format_library(matched: dict[str, dict[str, Any]]) -> list[str]:
    formats = []
    if "short_reel" in matched.get("format_patterns", {}):
        formats.append("Short Reel: 1-second hook text, quick product close-up, simple benefit, CTA.")
    if "before_after" in matched.get("format_patterns", {}):
        formats.append("Before/after: screen glare or smudged lens problem → clearer, more comfortable routine.")
    if "cleaning_demo" in matched.get("format_patterns", {}):
        formats.append("Cleaning demo: show lens wipe/accessory in fast practical steps.")
    if "routine" in matched.get("format_patterns", {}):
        formats.append("Routine clip: desk, commute, outdoor, or evening flow with the product as one small habit.")
    return formats or ["Static/story test: clean product image, benefit hook, CTA, source-safe caption."]


def _cta_library(matched: dict[str, dict[str, Any]]) -> list[str]:
    ctas = []
    if "comfort" in matched.get("cta_patterns", {}):
        ctas.append("Choose the pair that keeps your day feeling comfortable.")
    if "shop_pair" in matched.get("cta_patterns", {}):
        ctas.append("Find your everyday pair.")
    if "routine_addon" in matched.get("cta_patterns", {}):
        ctas.append("Add it to your daily screen routine.")
    if "learn_more" in matched.get("cta_patterns", {}):
        ctas.append("Learn what fits your screen habits.")
    return ctas or ["Keep the CTA low-pressure and benefit-led."]


def render_market_research_markdown(brief: dict[str, Any]) -> str:
    detailed = brief.get("detailed_research_brief", {})
    generated_date = str(brief.get("created_at", "")).split("T", 1)[0] or datetime.now(timezone.utc).date().isoformat()
    source_quality = detailed.get("source_quality", {})
    hooks = _daily_hook_rows(detailed)
    caption_styles = _daily_caption_styles(detailed)
    windows = _daily_posting_windows()
    aesthetics = _daily_visual_patterns(detailed)
    competitor_moves = _daily_competitor_moves(source_quality.get("notes", []))
    social_status = brief.get("social_source_status", {}) or {}
    drive_status = brief.get("drive_briefing_status", {}) or {}
    handoff = detailed.get("handoff_to_content_picker", brief.get("content_picker_input", {}))

    lines = [
        f"# Daily Research — TrulyBlue — {generated_date}",
        "",
        "**Prompt used:** Daily Research Worker for TrulyBlue. Full prompt is visible in Dave OS Agent Flow.",
        f"**Drive input status:** {brief.get('drive_input_status', _drive_input_status_text(drive_status))}",
        f"**Social source status:** {_social_status_line(social_status)}",
        "",
        f"## {DAILY_REPORT_SECTIONS[0]}",
        "",
    ]
    for index, item in enumerate(hooks[:10], start=1):
        lines.append(f"{index}. **{item['hook']}** — {item['why']} Persona: {item['persona']}. Anchor: {item['anchor']}.")
    lines.extend(["", f"## {DAILY_REPORT_SECTIONS[1]}", ""])
    for index, item in enumerate(caption_styles[:5], start=1):
        lines.append(f"{index}. **{item['name']}** — {item['structure']}")
        lines.append(f"   - Example: {item['example']}")
    lines.extend(["", "## Social source evidence from Composio", ""])
    for line in _social_evidence_lines(social_status):
        lines.append(line)
    lines.extend(["", "## Drive briefing evidence from Composio", ""])
    for line in _drive_evidence_lines(drive_status):
        lines.append(line)
    lines.extend(["", f"## {DAILY_REPORT_SECTIONS[2]}", ""])
    for platform, items in windows.items():
        joined = "; ".join(items)
        lines.append(f"- **{platform}:** {joined}")
    lines.extend(["", f"## {DAILY_REPORT_SECTIONS[3]}", ""])
    for item in aesthetics:
        lines.append(f"- **{item['label']}** — {item['description']} Where: {item['where']}. Fit: {item['fit']}.")
    lines.extend(["", f"## {DAILY_REPORT_SECTIONS[4]}", ""])
    for item in competitor_moves:
        lines.append(f"- **{item['brand']}** — {item['move']} Why it matters: {item['why']}.")
    lines.extend(["", f"## {DAILY_REPORT_SECTIONS[5]}", ""])
    lines.append(f"- **Best hook archetype to lean into today:** {_best_hook_archetype(detailed)}")
    lines.append(f"- **Best persona to focus on today:** {_best_persona(detailed)}")
    lines.append(f"- **Caption pattern worth testing:** {caption_styles[0]['name']} — adapt it with a clean, premium TrulyBlue tone and approved benefit language.")
    lines.append(f"- **Priority categories/anchors:** {', '.join(handoff.get('priority_angles', ['no clear pattern this week']))}.")
    lines.append(f"- **Formats to support planner decisions:** {', '.join(handoff.get('priority_formats', ['no clear pattern this week']))}.")
    lines.append("- **Cool down / avoid:** competitor names in final captions, unsupported medical claims, exact prices/offers unless verified, and any asset category with high reuse risk until the asset briefing is available.")
    lines.append("- **Planner note:** outdoor/style signals can support more than one creative direction if exact assets exist; weak-source categories should be single-touch only. The planner still decides the final 2–5 output mix.")
    apify_section = _apify_section_lines(brief.get("apify_social_research", {}))
    if apify_section:
        lines.extend(apify_section)
    performance_section = _instagram_performance_section_lines(brief.get("instagram_performance_handoff", {}))
    if performance_section:
        lines.extend(performance_section)
    return "\n".join(lines)[:9000]


def _instagram_performance_section_lines(handoff: dict[str, Any]) -> list[str]:
    if not handoff:
        return []
    lines = ["", "## 8. Instagram performance research handoff", ""]
    if handoff.get("status") != "ready":
        lines.append(f"- **Blocker:** {handoff.get('blocker', 'no competitor performance data available yet')}")
        return lines
    lines.append(f"- **Posts scored:** {handoff.get('post_count', 0)}")
    lines.append(f"- **Winning patterns:** {', '.join(handoff.get('winning_patterns', [])) or 'none yet'}")
    top_posts = handoff.get("top_posts", [])
    if top_posts:
        lines.append("- **Top scored competitor examples:**")
        for item in top_posts[:3]:
            lines.append(f"  - @{item.get('profile', '?')} score={item.get('performance_score')} ({item.get('format', 'unknown')}): {item.get('caption_hook', '')}")
            lines.append(f"    - Why: {item.get('why_it_worked', '')}")
    windows = (handoff.get("scheduler_handoff", {}) or {}).get("recommended_windows_sast", [])
    if windows:
        lines.append("- **Scheduler:**")
        for window in windows[:3]:
            lines.append(f"  - {window.get('time')} SAST — weighted score {window.get('weighted_score')}, observed posts {window.get('observed_posts')}")
    for key, label in (("picker_handoff", "Picker"), ("writer_handoff", "Writer"), ("editor_handoff", "Editor")):
        for item in handoff.get(key, [])[:3]:
            lines.append(f"- **{label}:** {item}")
    for item in handoff.get("avoid_patterns", [])[:3]:
        lines.append(f"- **Avoid:** {item}")
    return lines


def _apify_section_lines(apify_status: dict[str, Any]) -> list[str]:
    if not apify_status:
        return []
    lines = ["", "## 7. Instagram competitor research via Apify (read-only)", ""]
    if not apify_status.get("token_present"):
        lines.append("- **Blocker:** Apify token missing. Set APIFY_TOKEN or write `~/.dave/apify_token`.")
        return lines
    if apify_status.get("blocker"):
        lines.append(f"- **Blocker:** {apify_status['blocker']}")
        return lines
    lines.append(f"- **Tool:** `{apify_status.get('actor', 'apify~instagram-scraper')}` (read-only)")
    lines.append(f"- **Date window:** last {apify_status.get('date_window_days', 30)} days")
    lines.append(f"- **Profiles requested:** {', '.join(apify_status.get('profiles_requested', [])) or 'none'}")
    lines.append(f"- **Hashtags requested:** {', '.join(apify_status.get('hashtags_requested', [])) or 'none'}")
    lines.append(f"- **Total posts collected:** {len(apify_status.get('items', []))}")
    lines.append(f"- **Monthly free-tier usage:** {apify_status.get('results_used_before', 0)} / {apify_status.get('monthly_cap', 0)} results used this month")
    profile_status = apify_status.get("profile_status", [])
    if profile_status:
        lines.append("- **Profile status:**")
        for entry in profile_status:
            lines.append(f"  - @{entry.get('profile', '?')}: {entry.get('status', 'unknown')} ({entry.get('posts', 0)} posts){(' — ' + entry.get('blocker')) if entry.get('blocker') else ''}")
    items = [item for item in apify_status.get("items", []) if not item.get("empty") and item.get("caption")]
    if items:
        lines.append("- **Top hooks (first 5):**")
        for item in items[:5]:
            caption = (item.get("caption", "") or "").split("\n", 1)[0][:160]
            lines.append(f"  - @{item.get('profile', '?')}: {caption}")
        hashtags: list[str] = []
        for item in items:
            for tag in item.get("hashtags", []) or []:
                tag_str = str(tag)
                if tag_str and tag_str not in hashtags:
                    hashtags.append(tag_str)
        if hashtags:
            lines.append(f"- **Top hashtags:** {' '.join(hashtags[:10])}")
        lines.append(f"- **Engagement signals:** total interactions across {len(items)} posts: {sum(int(item.get('engagement', 0)) for item in items)}")
    return lines


def _daily_hook_rows(detailed: dict[str, Any]) -> list[dict[str, str]]:
    rows = [
        ("Too much screen time today?", "A", "screen fatigue / productivity"),
        ("Your screen routine needs one small upgrade.", "A", "enhanced visual comfort"),
        ("Late-night laptop again?", "A", "sleep & recovery"),
        ("School tablet time adds up fast.", "B", "kids screen time"),
        ("Bedtime starts before the lights go off.", "B", "sleep routine"),
        ("Frames that fit the outfit and the day.", "C", "style/lifestyle"),
        ("Make eye comfort look effortless.", "C", "premium everyday style"),
        ("Bright day out? Let your frames do more.", "D", "SA outdoor glare"),
        ("Glare outside, comfort on.", "D", "polarised sunglasses"),
        ("From desk light to daylight, keep it easy.", "A/D", "screen-to-outdoor routine"),
    ]
    return [
        {
            "hook": hook,
            "why": "Works as a concise first-second opener because it names a real daily moment and leaves room for the product visual.",
            "persona": persona,
            "anchor": anchor,
        }
        for hook, persona, anchor in rows
    ]


def _daily_caption_styles(detailed: dict[str, Any]) -> list[dict[str, str]]:
    return [
        {
            "name": "Problem → tiny routine upgrade",
            "structure": "Name a daily friction, introduce one simple habit/product role, end with a low-pressure CTA.",
            "example": "Screen-heavy day? One small routine upgrade can make the evening feel easier.",
        },
        {
            "name": "Myth vs truth mini-caption",
            "structure": "Open with a misconception, correct it gently, keep claims within approved benefit language.",
            "example": "Myth: eye comfort is only about brightness. Truth: your screen routine matters too.",
        },
        {
            "name": "Lifestyle proof caption",
            "structure": "Tie the product to a real setting: desk, school run, commute, sunny weekend, or outfit detail.",
            "example": "For the desk, the drive, and the bright parts of the day.",
        },
        {
            "name": "Quick care demo",
            "structure": "Make accessories practical: problem, fast demo, clean finish, simple CTA.",
            "example": "Smudges happen. Keep the clean-up quick and the routine simple.",
        },
        {
            "name": "Question hook + benefit",
            "structure": "Ask a relatable question, answer with one approved benefit, avoid medical certainty.",
            "example": "Too many tabs open today? Give your eyes a little more comfort.",
        },
    ]


def _daily_posting_windows() -> dict[str, list[str]]:
    return {
        "Instagram": ["12:00–14:00 SAST for lunch-scroll testing", "18:00–21:00 SAST for evening browse; no clear pattern this week beyond these defaults"],
        "TikTok": ["18:00–21:00 SAST for after-work/school scrolling", "no clear pattern this week for a narrower window"],
        "X": ["07:30–09:00 SAST for workday start", "12:00–13:30 SAST for lunch check-ins"],
        "Facebook": ["18:00–21:00 SAST for family/evening audience testing", "no clear pattern this week for a narrower window"],
    }


def _daily_visual_patterns(detailed: dict[str, Any]) -> list[dict[str, str]]:
    formats = detailed.get("format_library", [])
    return [
        {
            "label": "Clean product close-up with short overlay",
            "description": "Use one strong product frame, high whitespace, and a direct 3–6 word overlay. Keep it premium, not loud.",
            "where": "IG Reels covers, feed posts, stories",
            "fit": "Persona C and D; sunglasses, style, outdoor glare assets.",
        },
        {
            "label": "POV screen routine",
            "description": "Show the laptop/phone moment first, then the eyewear as part of a practical routine. Avoid medical certainty.",
            "where": "TikTok/Reels short clips",
            "fit": "Persona A and B; blue-light and kids eyewear assets.",
        },
        {
            "label": "Fast practical care demo",
            "description": "Use quick hands-in-frame cuts for lens wipes or accessories. Show the before/after visually, not as a medical claim.",
            "where": "Stories, Reels, carousels",
            "fit": "Lens wipes/accessories and cleaning-demo formats." if formats else "Use only if matching assets exist.",
        },
    ]


def _daily_competitor_moves(source_notes: list[dict[str, str]]) -> list[dict[str, str]]:
    known_terms = ("gunnar", "felix gray", "pixel eyewear", "blutech", "warby", "zenni", "lenscrafters", "visionworks")
    candidates = [
        note for note in source_notes
        if any(term in f"{note.get('title', '')} {note.get('url', '')}".lower() for term in known_terms)
    ][:4]
    if not candidates:
        return [
            {
                "brand": "Competitor scan",
                "move": "no clear pattern this week — no trustworthy last-24-hour competitor move was found in the local scan.",
                "why": "Planner should use this as a gap, not as evidence. Better competitor source feeds are still needed.",
            }
        ]
    return [
        {
            "brand": note.get("title", "Observed competitor/source"),
            "move": "Relevant competitor/source appeared in today's scan, but no verified last-24-hour campaign change was available.",
            "why": "Use as positioning awareness only; do not name or copy competitors in final captions.",
        }
        for note in candidates
    ]


def _best_hook_archetype(detailed: dict[str, Any]) -> str:
    hooks = " ".join(detailed.get("hook_library", [])).lower()
    if "screen" in hooks:
        return "Problem/relief hook for screen fatigue or routine improvement."
    if "glare" in hooks or "bright" in hooks:
        return "Outdoor moment hook for glare, sun, and lifestyle context."
    return "Question hook with one approved benefit."


def _best_persona(detailed: dict[str, Any]) -> str:
    angles = " ".join(str(item) for item in detailed.get("content_angles", [])).lower()
    if "screen" in angles:
        return "Persona A/B depending on available blue-light or kids assets."
    if "outdoor" in angles or "glare" in angles:
        return "Persona D, with Persona C as secondary if style assets are strong."
    return "Persona C if lifestyle assets are strongest; otherwise no clear pattern this week."


def write_market_research_files(brief: dict[str, Any], output_dir: Path | str) -> dict[str, str]:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    json_path = output / "market_research.json"
    markdown_path = output / "market_research.md"
    json_path.write_text(json.dumps(brief, indent=2, sort_keys=True), encoding="utf-8")
    markdown_path.write_text(render_market_research_markdown(brief), encoding="utf-8")
    return {"json_path": str(json_path), "markdown_path": str(markdown_path)}


def _clean_html(value: str) -> str:
    value = re.sub(r"<.*?>", " ", value)
    value = html.unescape(value)
    return " ".join(value.split())


def _extract_title(html_text: str) -> str:
    match = re.search(r"<title[^>]*>(?P<title>.*?)</title>", html_text, flags=re.IGNORECASE | re.DOTALL)
    return _clean_html(match.group("title")) if match else ""


def _extract_page_text(html_text: str) -> str:
    html_text = re.sub(r"<script.*?</script>", " ", html_text, flags=re.IGNORECASE | re.DOTALL)
    html_text = re.sub(r"<style.*?</style>", " ", html_text, flags=re.IGNORECASE | re.DOTALL)
    body = re.search(r"<body[^>]*>(?P<body>.*?)</body>", html_text, flags=re.IGNORECASE | re.DOTALL)
    return _clean_html(body.group("body") if body else html_text)


def _decode_duckduckgo_url(href: str) -> str:
    href = html.unescape(href)
    if href.startswith("//"):
        href = "https:" + href
    parsed = urllib.parse.urlparse(href)
    params = urllib.parse.parse_qs(parsed.query)
    if "uddg" in params:
        return params["uddg"][0]
    return href


def _decode_bing_url(href: str) -> str:
    href = html.unescape(href)
    parsed = urllib.parse.urlparse(href)
    params = urllib.parse.parse_qs(parsed.query)
    encoded = params.get("u", [""])[0]
    if encoded.startswith("a1"):
        try:
            raw = encoded[2:]
            padded = raw + "=" * (-len(raw) % 4)
            return base64.urlsafe_b64decode(padded).decode("utf-8")
        except Exception:
            return href
    return href


def _searchable_text(item: dict[str, str]) -> str:
    return f"{item.get('query', '')} {item.get('title', '')} {item.get('snippet', '')}".lower()


def _result_relevance_text(item: dict[str, str]) -> str:
    return f"{item.get('title', '')} {item.get('snippet', '')} {item.get('url', '')}".lower()


def _result_priority(item: dict[str, str]) -> int:
    text = _result_relevance_text(item)
    score = 0
    score += sum(2 for keyword in RELEVANCE_HINTS["prefer_any"] if keyword in text)
    score -= sum(2 for keyword in RELEVANCE_HINTS["deprioritize_any"] if keyword in text)
    if "example.com/store" not in text and any(keyword in text for keyword in ("strategy", "how to", "viral", "editing", "captions")):
        score += 2
    return score


def _matched_patterns(patterns: dict[str, list[str]], texts: list[str]) -> dict[str, dict[str, Any]]:
    matched = {}
    for pattern_name, keywords in patterns.items():
        evidence = []
        for text in texts:
            if any(keyword in text for keyword in keywords):
                evidence.append(text[:220])
        if evidence:
            matched[pattern_name] = {"matches": len(evidence), "evidence": evidence[:3]}
    return matched


def _recommend_actions(matched: dict[str, dict[str, Any]]) -> list[str]:
    actions = []
    hooks = matched.get("hook_patterns", {})
    formats = matched.get("format_patterns", {})
    ctas = matched.get("cta_patterns", {})
    if "screen_time" in hooks:
        actions.append("Create parent/screen-time hooks for kids and everyday blue-light content.")
    if "outdoor_glare" in hooks:
        actions.append("Use sunny outdoor/glare angles for sunglasses assets.")
    if "before_after" in formats:
        actions.append("Test before/after Reel structures for comfort, cleaning, and style changes.")
    if "short_reel" in formats:
        actions.append("Prioritize short Reels with fast first-second hooks.")
    if "cleaning_demo" in formats:
        actions.append("Use lens-wipe/accessory assets as practical cleaning demos, not only product photos.")
    if "comfort" in ctas:
        actions.append("Keep CTAs focused on comfort and routine improvement, not medical claims.")
    if not actions:
        actions.append("Research found weak signals; collect more sources before final content planning.")
    return actions


def _build_content_picker_input(matched: dict[str, dict[str, Any]], items: list[dict[str, str]]) -> dict[str, Any]:
    hooks = matched.get("hook_patterns", {})
    formats = matched.get("format_patterns", {})
    ctas = matched.get("cta_patterns", {})

    priority_formats = []
    if "short_reel" in formats:
        priority_formats.append("short_reel")
    if "before_after" in formats:
        priority_formats.append("before_after_reel")
    if "cleaning_demo" in formats:
        priority_formats.append("cleaning_demo")
    if not priority_formats:
        priority_formats.append("static_or_story_test")

    priority_angles = []
    if "outdoor_glare" in hooks:
        priority_angles.append("outdoor_glare")
    if "screen_time" in hooks:
        priority_angles.append("screen_time_relief")
    if "eye_strain" in hooks:
        priority_angles.append("visual_comfort")
    if "style_identity" in hooks:
        priority_angles.append("style_lifestyle")
    if not priority_angles:
        priority_angles.append("general_product_benefit")

    editing_moves = []
    text = " ".join(_searchable_text(item) for item in items)
    if "short_reel" in formats or "quick" in text:
        editing_moves.append("cut_into_short_clips")
    if "caption" in text:
        editing_moves.append("add_on_screen_hook_text")
    if "music" in text or "beat" in text:
        editing_moves.append("test_music_led_cuts")
    if "before_after" in formats:
        editing_moves.append("open_with_before_after_pattern_interrupt")
    if not editing_moves:
        editing_moves.append("keep_edit_simple_and_fast")

    evidence_score = len(items) + sum(len(section) for section in matched.values())
    if evidence_score >= 8:
        evidence_strength = "high"
    elif evidence_score >= 4:
        evidence_strength = "medium"
    else:
        evidence_strength = "low"

    return {
        "priority_formats": priority_formats,
        "priority_angles": priority_angles,
        "cta_direction": sorted(ctas.keys()),
        "editing_moves": editing_moves,
        "evidence_strength": evidence_strength,
    }


def _dedupe_results(items: list[dict[str, str]]) -> list[dict[str, str]]:
    seen: set[str] = set()
    deduped = []
    for item in items:
        url = item.get("url", "")
        if url in seen:
            continue
        seen.add(url)
        deduped.append(item)
    return deduped


def _filter_relevant_results(items: list[dict[str, str]]) -> list[dict[str, str]]:
    filtered = []
    for item in items:
        text = _result_relevance_text(item)
        if any(blocked in text for blocked in RELEVANCE_HINTS["exclude_any"]):
            continue
        if not any(keyword in text for keyword in RELEVANCE_HINTS["include_any"]):
            continue
        filtered.append(item)
    return filtered
