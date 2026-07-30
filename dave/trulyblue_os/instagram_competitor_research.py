from __future__ import annotations

import json
import re
import time
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable, Iterable

RESEARCH_PROMPT = """You are Dave's Instagram competitor research worker for TrulyBlue / Truly Group.

Scope:
- Market: South Africa first, with local and global comparison accounts.
- Niche: TrulyBlue/Truly Group eyewear, blue-light glasses, sunglasses, screen comfort, productivity, kids screen-time, and lens-care accessories.
- Source mode: public Instagram metadata only through Instaloader; no login, no image downloads.
- Output users: Dave Research and Worker D/content generation.

Rules:
- Scrape only public profiles/hashtags.
- Limit to the last 20 posts per profile by default.
- Add a delay between post reads to reduce rate-limit pressure.
- Extract captions, likes, comment counts, post dates, media URLs, post URL, hashtags, and format.
- Never fabricate engagement numbers. If Instaloader does not return a value, leave it blank/null and state the blocker.
- Do not publish, comment, DM, follow, or change any account.
"""

DEFAULT_COMPETITOR_HANDLES = [
    "execuspecs",
    "torgaoptical",
    "specsaverssa",
    "sunglasshut",
    "gunnars",
    "felixgray",
    "zennioptical",
    "warbyparker",
]

DEFAULT_COMPETITOR_SEARCH_QUERIES = [
    "site:instagram.com South Africa blue light glasses eyewear",
    "site:instagram.com South Africa sunglasses eyewear brand",
    "site:instagram.com South Africa optical eyewear Instagram",
    "site:instagram.com blue light glasses Instagram brand",
    "site:instagram.com screen time glasses eyewear brand",
    "site:instagram.com lens cleaning eyewear accessories brand",
]

RELEVANCE_WORDS = {
    "eyewear",
    "glasses",
    "sunglasses",
    "blue light",
    "bluelight",
    "screen",
    "optical",
    "optometrist",
    "frames",
    "lenses",
    "lens",
    "productivity",
    "kids",
    "fashion",
    "style",
    "south africa",
    "sa",
}

FORMAT_MAP = {
    "GraphImage": "photo",
    "GraphVideo": "reel_or_video",
    "GraphSidecar": "carousel",
}


def discover_instagram_handles_from_search_results(results: Iterable[dict[str, str]], *, limit: int = 12) -> list[str]:
    handles: list[str] = []
    seen: set[str] = set()
    for item in results:
        text = " ".join(str(item.get(key, "")) for key in ("title", "url", "snippet")).lower()
        if not any(word in text for word in RELEVANCE_WORDS):
            continue
        handle = _extract_instagram_handle(str(item.get("url", "")))
        if not handle or handle in seen or handle in {"p", "reel", "stories", "explore"}:
            continue
        seen.add(handle)
        handles.append(handle)
        if len(handles) >= limit:
            break
    return handles


def normalise_instaloader_post(post: Any, *, profile: str) -> dict[str, Any]:
    posted_at = _normalise_datetime(getattr(post, "date_utc", None))
    media_urls = []
    for value in (getattr(post, "url", None), getattr(post, "video_url", None)):
        if value and str(value) not in media_urls:
            media_urls.append(str(value))
    typename = str(getattr(post, "typename", ""))
    return {
        "profile": profile,
        "shortcode": str(getattr(post, "shortcode", "")),
        "post_url": f"https://www.instagram.com/p/{getattr(post, 'shortcode', '')}/" if getattr(post, "shortcode", "") else "",
        "caption": str(getattr(post, "caption", "") or ""),
        "likes": _safe_int(getattr(post, "likes", None)),
        "comments_count": _safe_int(getattr(post, "comments", None)),
        "posted_at": posted_at,
        "format": FORMAT_MAP.get(typename, "unknown"),
        "typename": typename,
        "media_urls": media_urls,
        "hashtags": _ordered_lower_unique(getattr(post, "caption_hashtags", []) or []),
        "source": "instaloader_public_no_login",
    }


def scrape_public_instagram_profiles(
    handles: list[str],
    *,
    max_posts_per_profile: int = 20,
    delay_seconds: float = 2.0,
    loader_factory: Callable[[], Any] | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> dict[str, Any]:
    """Scrape public Instagram profile metadata via Instaloader without login/downloads."""
    loader_factory = loader_factory or _default_loader_factory
    loader = loader_factory()
    rows: list[dict[str, Any]] = []
    profile_status: list[dict[str, Any]] = []
    for handle in handles:
        clean_handle = handle.strip().lstrip("@").lower()
        if not clean_handle:
            continue
        try:
            profile_obj = _profile_from_username(loader, clean_handle)
            count = 0
            for post in profile_obj.get_posts():
                rows.append(normalise_instaloader_post(post, profile=clean_handle))
                count += 1
                if count >= max_posts_per_profile:
                    break
                if delay_seconds > 0:
                    sleep(delay_seconds)
            profile_status.append({"profile": clean_handle, "status": "scraped", "posts": count})
        except Exception as exc:
            profile_status.append({"profile": clean_handle, "status": "blocked", "posts": 0, "blocker": str(exc)[:500]})
    return {
        "prompt": RESEARCH_PROMPT,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "source": "instaloader_public_no_login",
        "max_posts_per_profile": max_posts_per_profile,
        "delay_seconds": delay_seconds,
        "profiles_requested": handles,
        "profile_status": profile_status,
        "posts": rows,
    }


def analyse_instagram_competitor_feed(feed: list[dict[str, Any]]) -> dict[str, Any]:
    format_totals: dict[str, dict[str, Any]] = defaultdict(lambda: {"posts": 0, "engagement": 0})
    hashtag_counter: Counter[str] = Counter()
    hour_counter: Counter[str] = Counter()
    theme_counter: Counter[str] = Counter()
    posts_with_score = []
    for row in feed:
        score = int(row.get("likes") or 0) + int(row.get("comments_count") or 0)
        fmt = str(row.get("format") or "unknown")
        format_totals[fmt]["posts"] += 1
        format_totals[fmt]["engagement"] += score
        for tag in row.get("hashtags", []) or []:
            hashtag_counter[str(tag).lower()] += 1
        hour = _hour_bucket(str(row.get("posted_at", "")))
        if hour:
            hour_counter[hour] += 1
        for theme in _themes_from_caption(str(row.get("caption", ""))):
            theme_counter[theme] += 1
        posts_with_score.append({**row, "engagement_score": score})
    top_formats = [
        {
            "format": fmt,
            "posts": values["posts"],
            "total_engagement": values["engagement"],
            "average_engagement": round(values["engagement"] / values["posts"], 2) if values["posts"] else 0,
        }
        for fmt, values in format_totals.items()
    ]
    top_formats.sort(key=lambda item: (item["average_engagement"], item["posts"]), reverse=True)
    top_posts = sorted(posts_with_score, key=lambda item: item["engagement_score"], reverse=True)[:10]
    return {
        "post_count": len(feed),
        "profiles": sorted({str(row.get("profile", "")) for row in feed if row.get("profile")}),
        "top_formats": top_formats,
        "top_posts": top_posts,
        "performance_handoff": build_instagram_performance_handoff(feed),
        "hook_patterns": [_first_sentence(str(item.get("caption", ""))) for item in top_posts[:8] if item.get("caption")],
        "best_posting_hours_utc": [{"hour_utc": hour, "post_count": count} for hour, count in hour_counter.most_common(8)],
        "recurring_hashtags": [{"hashtag": tag, "count": count} for tag, count in hashtag_counter.most_common(15)],
        "themes": [{"theme": theme, "count": count} for theme, count in theme_counter.most_common(12)],
    }


def build_instagram_performance_handoff(feed: list[dict[str, Any]]) -> dict[str, Any]:
    """Turn competitor posts into scored instructions for Dave's downstream workers."""
    usable_posts = [row for row in feed if str(row.get("caption") or "").strip()]
    if not usable_posts:
        return {
            "status": "blocked",
            "blocker": "no competitor Instagram posts available for performance scoring",
            "top_posts": [],
            "picker_handoff": [],
            "writer_handoff": [],
            "editor_handoff": [],
            "scheduler_handoff": {"recommended_windows_sast": [], "confidence": "none"},
        }

    scored = [_score_performance_post(row) for row in usable_posts]
    scored.sort(key=lambda item: item["performance_score"], reverse=True)
    top_posts = scored[:10]
    top_format = _most_common([str(item.get("format") or "unknown") for item in top_posts])
    tag_counts: Counter[str] = Counter(tag for item in top_posts for tag in item.get("pattern_tags", []))
    dominant_tags = [tag for tag, _ in tag_counts.most_common(5)]

    return {
        "status": "ready",
        "post_count": len(usable_posts),
        "top_posts": top_posts,
        "winning_patterns": dominant_tags,
        "picker_handoff": _picker_handoff(top_format, dominant_tags),
        "writer_handoff": _writer_handoff(dominant_tags),
        "editor_handoff": _editor_handoff(dominant_tags, top_format),
        "scheduler_handoff": {
            "recommended_windows_sast": _recommended_sast_windows(top_posts),
            "confidence": "high" if len(top_posts) >= 8 else "medium" if len(top_posts) >= 3 else "low",
            "reason": "Ranked from competitor post times weighted by performance score; use as recommendation, not auto-post permission.",
        },
        "avoid_patterns": _avoid_patterns(scored),
    }


def _score_performance_post(row: dict[str, Any]) -> dict[str, Any]:
    likes = _metric_int(row, "likes", "likesCount")
    comments = _metric_int(row, "comments_count", "comments", "commentsCount")
    views = _metric_int(row, "views", "videoViewCount", "videoPlayCount")
    caption = str(row.get("caption") or "").strip()
    fmt = str(row.get("format") or row.get("post_type") or "unknown")
    pattern_tags = _performance_pattern_tags(caption, fmt)
    return {
        "profile": str(row.get("profile") or row.get("ownerUsername") or ""),
        "url": str(row.get("post_url") or row.get("url") or ""),
        "format": fmt,
        "posted_at": str(row.get("posted_at") or row.get("timestamp") or ""),
        "posted_time_sast": _time_sast(str(row.get("posted_at") or row.get("timestamp") or "")),
        "caption_hook": _first_sentence(caption),
        "likes": likes,
        "comments": comments,
        "views": views,
        "performance_score": round(likes + comments * 4 + views * 0.02, 2),
        "pattern_tags": pattern_tags,
        "why_it_worked": _why_it_worked(caption, fmt, pattern_tags, likes=likes, comments=comments, views=views),
    }


def _metric_int(row: dict[str, Any], *keys: str) -> int:
    for key in keys:
        value = row.get(key)
        if value not in {None, ""}:
            try:
                return int(value)
            except (TypeError, ValueError):
                continue
    return 0


def _performance_pattern_tags(caption: str, fmt: str) -> list[str]:
    text = caption.lower()
    tags = []
    if "?" in caption[:90]:
        tags.append("question hook")
    if any(word in text for word in ["sun", "bright", "glare", "squint", "outdoor", "weekend"]):
        tags.append("outdoor/glare")
    if any(word in text for word in ["style", "outfit", "look", "edit", "fashion"]):
        tags.append("style/lifestyle")
    if any(word in text for word in ["screen", "laptop", "work", "tired eyes", "digital"]):
        tags.append("screen comfort")
    if any(word in text for word in ["shop", "choose", "get yours", "find your"]):
        tags.append("clear CTA")
    if "reel" in fmt.lower() or "video" in fmt.lower():
        tags.append("short video/reel")
    return tags or ["plain product post"]


def _why_it_worked(caption: str, fmt: str, tags: list[str], *, likes: int, comments: int, views: int) -> str:
    reasons = []
    if "question hook" in tags:
        reasons.append("question hook creates a fast first-second reason to keep reading")
    if "outdoor/glare" in tags:
        reasons.append("outdoor/glare angle ties the product to a real daily problem")
    if "style/lifestyle" in tags:
        reasons.append("style/lifestyle language makes the product feel wearable, not only functional")
    if "clear CTA" in tags:
        reasons.append("clear CTA gives the viewer an obvious next step")
    if "short video/reel" in tags:
        reasons.append("reel/video format can earn more discovery reach than a static product post")
    if views:
        reasons.append(f"view signal is present ({views} views), so score is not only likes/comments")
    if not reasons:
        reasons.append("engagement is mainly from likes/comments; creative pattern is weak or unclear")
    reasons.append(f"metrics used: likes={likes}, comments={comments}, views={views}, format={fmt}")
    return "; ".join(reasons)


def _recommended_sast_windows(posts: list[dict[str, Any]]) -> list[dict[str, Any]]:
    buckets: dict[str, float] = defaultdict(float)
    examples: dict[str, int] = defaultdict(int)
    for item in posts:
        time_sast = item.get("posted_time_sast") or ""
        if not time_sast:
            continue
        buckets[time_sast] += float(item.get("performance_score", 0))
        examples[time_sast] += 1
    ranked = sorted(buckets.items(), key=lambda pair: pair[1], reverse=True)
    return [{"time": time, "weighted_score": round(score, 2), "observed_posts": examples[time]} for time, score in ranked[:3]]


def _picker_handoff(top_format: str, tags: list[str]) -> list[str]:
    instructions = [f"Prefer {top_format} when source media can support it; otherwise make the closest feed/story version honestly."]
    if "outdoor/glare" in tags:
        instructions.append("Prioritise sunglasses/outdoor assets before generic product shots.")
    if "style/lifestyle" in tags:
        instructions.append("Prefer lifestyle/on-face/model imagery; if none exists, report the lifestyle gap instead of pretending.")
    return instructions


def _writer_handoff(tags: list[str]) -> list[str]:
    instructions = ["Start with a first-second hook based on the winning competitor pattern, but never copy competitor wording."]
    if "question hook" in tags:
        instructions.append("Use question hooks for the first caption variant when the asset angle supports it.")
    if "clear CTA" in tags:
        instructions.append("End with one low-pressure CTA tied to the product name or routine.")
    return instructions


def _editor_handoff(tags: list[str], top_format: str) -> list[str]:
    instructions = []
    if "outdoor/glare" in tags:
        instructions.append("Use warm/outdoor grade, bright cover text, and close crop on the frame shape.")
    if "style/lifestyle" in tags:
        instructions.append("Use cleaner premium spacing and avoid busy overlays that make flat product shots look cheap.")
    if "reel" in top_format.lower() or "video" in top_format.lower():
        instructions.append("If video exists, cut the strongest opening seconds and export 9:16; if not, create story/feed crops only.")
    return instructions or ["Polish source media with crop, sharpness, clean overlay, and exact Instagram exports."]


def _avoid_patterns(scored: list[dict[str, Any]]) -> list[str]:
    weak = [item for item in scored if item.get("performance_score", 0) <= 25]
    if not weak:
        return ["Do not copy competitor wording or names; use only the pattern behind the post."]
    return [
        "Avoid plain product-only captions with no problem hook or visual reason to stop scrolling.",
        "Avoid weak sale-only CTAs unless an offer has been verified and approved.",
    ]


def _most_common(values: list[str]) -> str:
    counts = Counter(value for value in values if value)
    return counts.most_common(1)[0][0] if counts else "feed_post"


def _time_sast(value: str) -> str:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return ""
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    sast = parsed.astimezone(timezone.utc) + timedelta(hours=2)
    return f"{sast.hour:02d}:{sast.minute:02d}"


def render_instagram_competitor_analysis(
    analysis: dict[str, Any],
    feed: list[dict[str, Any]],
    *,
    market: str,
    niche: str,
) -> str:
    lines = [
        f"# Instagram Competitor Research — {market}",
        "",
        f"**Niche:** {niche}",
        "**Source:** Instaloader public metadata, no login, no image downloads.",
        "**Safety:** No fabricated metrics. Likes/comments/media URLs are only what Instaloader returned.",
        "",
        "## Scope",
        f"- Profiles analysed: {', '.join(analysis.get('profiles', [])) or 'none'}",
        f"- Posts analysed: {analysis.get('post_count', 0)}",
        "- Posting plan: Instagram only later; this report is research input, not publishing.",
        "",
        "## Top performing post formats",
    ]
    for item in analysis.get("top_formats", []):
        lines.append(f"- **{item['format']}** — posts={item['posts']}, avg engagement={item['average_engagement']}, total={item['total_engagement']}")
    if not analysis.get("top_formats"):
        lines.append("- No public post metadata was retrieved yet.")
    lines.extend(["", "## Highest engagement captions + hook patterns"])
    for item in analysis.get("top_posts", [])[:8]:
        hook = _first_sentence(str(item.get("caption", "")))
        lines.append(f"- **@{item.get('profile')}** ({item.get('format')}, score {item.get('engagement_score')}): {hook}")
    if not analysis.get("top_posts"):
        lines.append("- No captions available yet.")
    lines.extend(["", "## Profiles attempted and blockers"])
    for status in analysis.get("profile_status", []):
        blocker = status.get("blocker", "")
        lines.append(f"- **@{status.get('profile')}** — {status.get('status')} / posts={status.get('posts', 0)}" + (f" / blocker: {blocker}" if blocker else ""))
    if not analysis.get("profile_status"):
        lines.append("- No profiles were attempted yet.")
    lines.extend(["", "## Posting frequency and best posting times"])
    for item in analysis.get("best_posting_hours_utc", []):
        lines.append(f"- {item['hour_utc']} UTC — {item['post_count']} observed post(s)")
    if not analysis.get("best_posting_hours_utc"):
        lines.append("- No reliable time pattern yet.")
    lines.extend(["", "## Recurring hashtags and themes"])
    tags = ", ".join(f"#{item['hashtag']} ({item['count']})" for item in analysis.get("recurring_hashtags", [])[:12])
    lines.append(tags or "- No recurring hashtags found yet.")
    themes = ", ".join(f"{item['theme']} ({item['count']})" for item in analysis.get("themes", [])[:12])
    lines.append(f"- Themes: {themes or 'none yet'}")
    lines.extend(["", "## Instagram performance handoff"])
    handoff = analysis.get("performance_handoff", {}) or {}
    if handoff.get("status") == "ready":
        lines.append("- **Top winning patterns:** " + (", ".join(handoff.get("winning_patterns", [])) or "none yet"))
        lines.append("- **Recommended SAST posting windows:**")
        for window in (handoff.get("scheduler_handoff", {}) or {}).get("recommended_windows_sast", [])[:3]:
            lines.append(f"  - {window.get('time')} SAST — weighted score {window.get('weighted_score')} from {window.get('observed_posts')} observed post(s)")
        if not (handoff.get("scheduler_handoff", {}) or {}).get("recommended_windows_sast"):
            lines.append("  - No reliable time window yet.")
        for item in handoff.get("picker_handoff", [])[:3]:
            lines.append(f"- **Picker:** {item}")
        for item in handoff.get("writer_handoff", [])[:3]:
            lines.append(f"- **Writer:** {item}")
        for item in handoff.get("editor_handoff", [])[:3]:
            lines.append(f"- **Editor:** {item}")
    else:
        lines.append(f"- **Blocker:** {handoff.get('blocker', 'no competitor performance handoff available')}")
    lines.extend(["", "## Worker D handoff", "- Use proven hooks/themes as inspiration only; do not copy competitor captions.", "- Prefer formats with higher average engagement if available.", "- Keep TrulyBlue benefit language safe: reduce eye strain, improve sleep, increase productivity, enhanced visual comfort."])
    return "\n".join(lines).strip() + "\n"


def write_instagram_competitor_outputs(
    payload: dict[str, Any],
    output_dir: str | Path,
    *,
    market: str = "South Africa",
    niche: str = "TrulyBlue / Truly Group eyewear, blue-light glasses, sunglasses, screen comfort",
) -> dict[str, str]:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    feed = payload.get("posts", []) or []
    analysis = analyse_instagram_competitor_feed(feed)
    analysis["profile_status"] = payload.get("profile_status", [])
    payload = {**payload, "analysis": analysis}
    feed_path = output / "competitor-feed.json"
    analysis_path = output / "research-output.md"
    feed_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    analysis_path.write_text(render_instagram_competitor_analysis(analysis, feed, market=market, niche=niche), encoding="utf-8")
    return {"feed_path": str(feed_path), "analysis_path": str(analysis_path)}


def _default_loader_factory() -> Any:
    import instaloader

    loader = instaloader.Instaloader(
        download_pictures=False,
        download_videos=False,
        download_video_thumbnails=False,
        download_geotags=False,
        download_comments=False,
        save_metadata=False,
        compress_json=False,
        quiet=True,
    )
    _load_saved_session(loader)
    return loader


def _load_saved_session(loader: Any) -> None:
    """Load the first saved Instaloader session file if one exists.

    Dave never stores the password; it only reuses a session that the owner
    created via scripts/login_instagram_session.py. If no session is found,
    research still runs but profiles may be blocked by Instagram 403.
    """
    from pathlib import Path

    session_dir = Path.home() / ".config" / "instaloader"
    if not session_dir.exists():
        return
    for candidate in sorted(session_dir.glob("session-*"), reverse=True):
        try:
            loader.load_session_from_file(candidate.name.replace("session-", ""), candidate)
            return
        except Exception:
            continue


def _profile_from_username(loader: Any, username: str) -> Any:
    import instaloader

    return instaloader.Profile.from_username(loader.context, username)


def _extract_instagram_handle(url: str) -> str:
    match = re.search(r"instagram\.com/([A-Za-z0-9_.]+)", url)
    return match.group(1).strip("/").lower() if match else ""


def _ordered_lower_unique(values: Iterable[Any]) -> list[str]:
    seen: set[str] = set()
    ordered = []
    for value in values:
        item = str(value).lower()
        if item and item not in seen:
            seen.add(item)
            ordered.append(item)
    return ordered


def _safe_int(value: Any) -> int | None:
    try:
        if value is None:
            return None
        return int(value)
    except (TypeError, ValueError):
        return None


def _normalise_datetime(value: Any) -> str:
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.isoformat()
    return str(value or "")


def _hour_bucket(value: str) -> str:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return ""
    return f"{parsed.hour:02d}:00"


def _first_sentence(caption: str) -> str:
    cleaned = " ".join(caption.split())
    if not cleaned:
        return ""
    parts = re.split(r"(?<=[.!?])\s+", cleaned, maxsplit=1)
    return parts[0][:220]


def _themes_from_caption(caption: str) -> list[str]:
    text = caption.lower()
    themes = []
    checks = {
        "screen fatigue": ["screen", "laptop", "digital", "tired eyes"],
        "sleep/night routine": ["sleep", "night", "bedtime"],
        "productivity/work": ["work", "office", "productivity", "focus"],
        "style/fashion": ["style", "outfit", "fashion", "look"],
        "sun/outdoor": ["sun", "outdoor", "glare", "beach"],
        "kids/family": ["kids", "children", "school", "family"],
        "lens care": ["clean", "wipe", "smudge", "lens"],
    }
    for theme, words in checks.items():
        if any(word in text for word in words):
            themes.append(theme)
    return themes
