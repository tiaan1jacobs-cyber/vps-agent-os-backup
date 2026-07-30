from __future__ import annotations

import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable


# --- Free-tier safety defaults (read-only research) -------------------------
APIFY_MAX_PROFILES_PER_RUN = 5
APIFY_MAX_HASHTAGS_PER_RUN = 5
APIFY_MAX_RESULTS_PER_PROFILE = 20
APIFY_DATE_WINDOW_DAYS = 30
APIFY_TIMEOUT_SECONDS = 300
APIFY_MONTHLY_RESULT_CAP = 5000

APIFY_TRACKING_DIR = Path.home() / ".dave"
APIFY_TRACKING_FILE = APIFY_TRACKING_DIR / "apify_usage.json"

# Default target list for the South Africa + global eyewear niche.
DEFAULT_PROFILES_SOUTH_AFRICA = [
    "execuspecs",
    "torgaoptical",
    "specsaverssa",
    "sunglasshut",
    "lenshutt",
]
DEFAULT_PROFILES_GLOBAL = [
    "gunnars",
    "felixgray",
    "zennioptical",
    "warbyparker",
]
DEFAULT_HASHTAGS = [
    "blueLightGlasses",
    "southAfricaEyewear",
    "polarisedSunglasses",
    "screenGlasses",
    "laptopGlasses",
    "eyewearStyle",
    "workFromHomeSA",
]

REDACTED_TOKEN = "[REDACTED]"


# --- Redaction ---------------------------------------------------------------

def redact_token(value: str | None) -> str:
    """Return ``[REDACTED]`` for anything that looks like a token, otherwise the value unchanged."""
    if not value:
        return ""
    return REDACTED_TOKEN


def redact_in_text(text: str, *, tokens: list[str] | None = None) -> str:
    """Scrub tokens (already-redacted or otherwise) from free text before logging."""
    if not text:
        return text
    scrub_targets: list[str] = []
    for token in tokens or []:
        if token and len(token) > 8:
            scrub_targets.append(token)
    scrub_targets.extend(["apify_api_", "Bearer "])
    scrubbed = text
    for token in scrub_targets:
        scrubbed = re.sub(re.escape(token), REDACTED_TOKEN, scrubbed)
    return scrubbed


# --- Token resolution --------------------------------------------------------

def resolve_apify_token(env: dict[str, str] | None = None) -> str | None:
    """Return the Apify token from the provided env, current process env, or None.

    Order:
    1. explicit env arg
    2. ``APIFY_TOKEN``
    3. ``APIFY_API_KEY`` (older alias)
    4. ``~/.dave/apify_token`` (created by the human via the setup helper)

    Never logs the token. If a candidate is ``[REDACTED]`` or empty, treat as missing.
    """
    if env is not None:
        for key in ("APIFY_TOKEN", "APIFY_API_KEY"):
            value = (env.get(key) or "").strip()
            if value and value != REDACTED_TOKEN and not value.startswith("[REDACTED]"):
                return value
    import os

    for key in ("APIFY_TOKEN", "APIFY_API_KEY"):
        value = (os.environ.get(key) or "").strip()
        if value and value != REDACTED_TOKEN and not value.startswith("[REDACTED]"):
            return value
    candidate = APIFY_TRACKING_DIR / "apify_token"
    if candidate.exists():
        try:
            value = candidate.read_text(encoding="utf-8").strip()
            if value and value != REDACTED_TOKEN and not value.startswith("[REDACTED]"):
                return value
        except OSError:
            return None
    return None


# --- Budget tracker ----------------------------------------------------------

def _current_month_key() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m")


def _load_tracking() -> dict[str, Any]:
    if not APIFY_TRACKING_FILE.exists():
        return {"month": _current_month_key(), "results_used": 0, "runs": 0, "last_run_at": ""}
    try:
        payload = json.loads(APIFY_TRACKING_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {"month": _current_month_key(), "results_used": 0, "runs": 0, "last_run_at": ""}
    if payload.get("month") != _current_month_key():
        return {"month": _current_month_key(), "results_used": 0, "runs": 0, "last_run_at": ""}
    payload.setdefault("results_used", 0)
    payload.setdefault("runs", 0)
    payload.setdefault("last_run_at", "")
    return payload


def _save_tracking(payload: dict[str, Any]) -> None:
    APIFY_TRACKING_DIR.mkdir(parents=True, exist_ok=True)
    APIFY_TRACKING_FILE.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def budget_status(*, monthly_cap: int = APIFY_MONTHLY_RESULT_CAP) -> dict[str, Any]:
    payload = _load_tracking()
    used = int(payload.get("results_used", 0))
    return {
        "month": payload.get("month"),
        "results_used": used,
        "monthly_cap": monthly_cap,
        "results_remaining": max(monthly_cap - used, 0),
        "cap_reached": used >= monthly_cap,
    }


def _record_usage(results: int) -> None:
    if results <= 0:
        return
    payload = _load_tracking()
    payload["results_used"] = int(payload.get("results_used", 0)) + results
    payload["runs"] = int(payload.get("runs", 0)) + 1
    payload["last_run_at"] = datetime.now(timezone.utc).isoformat()
    _save_tracking(payload)


# --- Apify actor call --------------------------------------------------------

def _since_for_apify(date_window_days: int) -> str:
    """Return the date string the Apify instagram-scraper accepts.

    The actor pattern requires either a strict ``YYYY-MM-DD`` (optionally with
    ``THH:MM[:SS][.frac][Z]``) or a relative form like ``30 days``. We use the
    date form because it is unambiguous and timezone-free.
    """
    cutoff = datetime.now(timezone.utc) - __import__("datetime").timedelta(days=date_window_days)
    return cutoff.strftime("%Y-%m-%d")


def _actor_input(profiles: list[str] | None, hashtags: list[str] | None, *, results_limit: int, since_iso: str) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "resultsType": "posts",
        "resultsLimit": results_limit,
        "onlyPostsNewerThan": since_iso,
        "addUserInfo": True,
        "scrapeComments": False,
    }
    if profiles:
        payload["usernames"] = profiles
    if hashtags:
        payload["hashtags"] = hashtags
    return payload


def _iso_days_ago(days: int) -> str:
    return (datetime.now(timezone.utc) - __import__("datetime").timedelta(days=days)).isoformat()


def call_apify_actor(
    *,
    actor: str,
    arguments: dict[str, Any],
    token: str,
    timeout_seconds: int = APIFY_TIMEOUT_SECONDS,
    transport: Callable[..., Any] | None = None,
) -> dict[str, Any]:
    """POST to the Apify actor-run endpoint and return ``{"successful": bool, "items": [...], "error": str}``.

    The transport is injectable so tests can replace the network call.
    The token is never echoed back in the result; any error string is redacted
    before it leaves this function.
    """
    import json as _json
    import urllib.parse
    import urllib.request

    if transport is None:
        def _default_transport(_url, _payload, _token, _timeout):
            request = urllib.request.Request(
                _url,
                data=_json.dumps(_payload).encode("utf-8"),
                method="POST",
                headers={
                    "Authorization": f"Bearer {_token}",
                    "Content-Type": "application/json",
                },
            )
            with urllib.request.urlopen(request, timeout=_timeout) as response:
                raw = response.read().decode("utf-8", errors="replace")
                return _json.loads(raw)

        transport = _default_transport

    url = f"https://api.apify.com/v2/acts/{urllib.parse.quote(actor, safe='~')}/run-sync-get-dataset-items?token={urllib.parse.quote(token, safe='')}"
    try:
        raw = transport(url, arguments, token, timeout_seconds)
    except Exception as exc:  # noqa: BLE001 - we want to capture any error
        return {"successful": False, "items": [], "error": redact_in_text(str(exc), tokens=[token])}
    if not isinstance(raw, list):
        return {"successful": False, "items": [], "error": f"Unexpected Apify response shape: {type(raw).__name__}"}
    return {"successful": True, "items": raw, "error": ""}


# --- Public collector -------------------------------------------------------

def collect_apify_social_research(
    *,
    profiles: list[str] | None = None,
    hashtags: list[str] | None = None,
    token: str | None = None,
    actor: str = "apify~instagram-scraper",
    max_profiles: int = APIFY_MAX_PROFILES_PER_RUN,
    max_hashtags: int = APIFY_MAX_HASHTAGS_PER_RUN,
    results_per_profile: int = APIFY_MAX_RESULTS_PER_PROFILE,
    date_window_days: int = APIFY_DATE_WINDOW_DAYS,
    monthly_cap: int = APIFY_MONTHLY_RESULT_CAP,
    transport: Callable[..., Any] | None = None,
) -> dict[str, Any]:
    """Read-only Instagram research via Apify with free-tier safety.

    Always returns a structured status payload. If the token is missing, the
    monthly cap is hit, or the profile/hashtag list exceeds the per-run cap,
    the call is skipped and the status records the exact blocker.
    """
    resolved_token = token or resolve_apify_token()
    status: dict[str, Any] = {
        "source": "apify_social_research",
        "mode": "research_only_no_posting",
        "actor": actor,
        "token_present": bool(resolved_token),
        "profiles_requested": list(profiles or []),
        "hashtags_requested": list(hashtags or []),
        "date_window_days": date_window_days,
        "max_results_per_profile": results_per_profile,
        "monthly_cap": monthly_cap,
        "items": [],
        "profile_status": [],
        "blocker": "",
    }
    if not resolved_token:
        status["blocker"] = "Apify token missing. Set APIFY_TOKEN in env or run the setup helper to write ~/.dave/apify_token."
        return status

    budget = budget_status(monthly_cap=monthly_cap)
    status.update({
        "month": budget["month"],
        "results_used_before": budget["results_used"],
        "results_remaining_before": budget["results_remaining"],
    })

    chosen_profiles = list(profiles or DEFAULT_PROFILES_SOUTH_AFRICA + DEFAULT_PROFILES_GLOBAL)[:max_profiles]
    chosen_hashtags = list(hashtags or DEFAULT_HASHTAGS)[:max_hashtags]
    planned_results = len(chosen_profiles + chosen_hashtags) * results_per_profile
    if budget["cap_reached"] or (budget["results_used"] + planned_results) > monthly_cap:
        status["blocker"] = (
            f"Apify free-tier monthly cap reached: used {budget['results_used']}/{monthly_cap} results, "
            f"this run would need {planned_results}. Fall back to web search + Instaloader session."
        )
        return status

    since_iso = _since_for_apify(date_window_days)
    arguments = _actor_input(chosen_profiles, chosen_hashtags, results_limit=results_per_profile, since_iso=since_iso)
    call = call_apify_actor(actor=actor, arguments=arguments, token=resolved_token, transport=transport)
    if not call.get("successful"):
        status["blocker"] = f"Apify call failed: {call.get('error', 'unknown error')}"
        return status

    raw_items = call.get("items", [])
    status["items"] = _normalize_apify_items(raw_items, chosen_profiles, chosen_hashtags)
    status["profile_status"] = _summarise_profile_status(chosen_profiles, chosen_hashtags, status["items"])
    _record_usage(planned_results)
    return status


# --- Normalization ----------------------------------------------------------

def _safe_int(value: Any) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _normalize_apify_items(raw_items: list[dict[str, Any]], profiles: list[str], hashtags: list[str]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for entry in raw_items:
        if not isinstance(entry, dict):
            continue
        owner = entry.get("ownerUsername") or entry.get("username") or entry.get("inputUrl") or ""
        post_type = entry.get("type") or entry.get("postType") or ""
        caption = (entry.get("caption") or entry.get("text") or "").strip()
        like_count = _safe_int(entry.get("likesCount") or entry.get("likes"))
        comment_count = _safe_int(entry.get("commentsCount") or entry.get("comments"))
        view_count = _safe_int(entry.get("videoViewCount") or entry.get("videoPlayCount") or entry.get("views"))
        timestamp = entry.get("timestamp") or entry.get("takenAtTimestamp") or entry.get("publishedAt") or ""
        url = entry.get("url") or entry.get("postUrl") or entry.get("shortCode") or ""
        hashtags_in_post = entry.get("hashtags") or []
        if isinstance(hashtags_in_post, str):
            hashtags_in_post = re.findall(r"#\w+", hashtags_in_post)
        out.append({
            "source": "apify_instagram_scraper",
            "profile": str(owner).lstrip("@"),
            "hashtags": [str(tag) for tag in hashtags_in_post],
            "post_type": str(post_type),
            "caption": caption[:1500],
            "likes": like_count,
            "comments": comment_count,
            "views": view_count,
            "timestamp": str(timestamp),
            "url": str(url),
            "engagement": like_count + comment_count,
        })
    if not out and (profiles or hashtags):
        # Apify returned no posts (or wrong shape). Surface empty but tagged so the report can see it.
        for profile in profiles:
            out.append({
                "source": "apify_instagram_scraper",
                "profile": profile,
                "hashtags": [],
                "post_type": "",
                "caption": "",
                "likes": 0,
                "comments": 0,
                "views": 0,
                "timestamp": "",
                "url": "",
                "engagement": 0,
                "empty": True,
            })
    return out


def _summarise_profile_status(profiles: list[str], hashtags: list[str], items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_profile: dict[str, dict[str, Any]] = {}
    for profile in profiles:
        by_profile[profile] = {"profile": profile, "status": "blocked", "posts": 0, "blocker": "no posts returned"}
    for item in items:
        profile = item.get("profile") or ""
        if not profile:
            continue
        bucket = by_profile.setdefault(profile, {"profile": profile, "status": "blocked", "posts": 0, "blocker": "no posts returned"})
        if not item.get("empty"):
            bucket["status"] = "ok"
            bucket["posts"] = int(bucket.get("posts", 0)) + 1
            bucket.pop("blocker", None)
    return list(by_profile.values())


def apify_findings_to_market_items(status: dict[str, Any]) -> list[dict[str, str]]:
    items: list[dict[str, str]] = []
    for entry in status.get("items", []):
        if entry.get("empty"):
            continue
        if not entry.get("caption"):
            continue
        profile = entry.get("profile", "competitor")
        caption = entry["caption"]
        title = f"Apify Instagram competitor — @{profile}".strip()
        items.append({
            "query": f"site:instagram.com/{profile} Apify",
            "title": title[:200],
            "url": entry.get("url", ""),
            "snippet": caption[:500],
        })
    return items
