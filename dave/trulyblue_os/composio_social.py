from __future__ import annotations

import json
import os
import subprocess
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Callable

from trulyblue_os.runtime_paths import composio_executable

DEFAULT_COMPOSIO_CLI = composio_executable()

Runner = Callable[..., subprocess.CompletedProcess[str]]


def collect_composio_social_research(
    *,
    composio_cli: str = DEFAULT_COMPOSIO_CLI,
    instagram_user_ids: list[str] | None = None,
    twitter_queries: list[str] | None = None,
    runner: Runner | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Collect safe read-only social research through the local Composio CLI.

    The function never links accounts or writes/posts. Missing toolkits are reported
    as blockers so Dave can show the truth in the OS instead of pretending.
    """
    runner = runner or subprocess.run
    now = now or datetime.now(timezone.utc)
    cli_path = Path(composio_cli)
    status = {
        "mode": "research_only_no_posting",
        "posting_scope": "Instagram posting only later; X/Twitter is read-only research signal only.",
        "instagram": {"connected": False, "status": "not_checked", "items": [], "blocker": ""},
        "twitter": {"connected": False, "status": "not_checked", "items": [], "blocker": ""},
        "checked_at": now.isoformat(),
    }
    if not cli_path.exists():
        blocker = f"Composio CLI not found at {composio_cli}."
        status["instagram"].update({"status": "blocked", "blocker": blocker})
        status["twitter"].update({"status": "blocked", "blocker": blocker})
        return status

    if not instagram_user_ids:
        configured_id = os.environ.get("DAVE_INSTAGRAM_USER_ID", "26926296510378454")
        instagram_users = [configured_id] if configured_id else None
    else:
        instagram_users = instagram_user_ids
    if not instagram_users:
        status["instagram"].update({
            "status": "blocked",
            "blocker": "Dave requires the verified TrulyBlue Instagram Business Account ID in DAVE_INSTAGRAM_USER_ID; refusing Composio's default 'me' because it resolves to an unverified account.",
        })
        instagram_users = []
    instagram_items: list[dict[str, Any]] = []
    instagram_errors: list[str] = []
    since = int((now - timedelta(hours=24)).timestamp())
    until = int(now.timestamp())
    for user_id in instagram_users:
        profile_payload = {
            "ig_user_id": user_id,
            "graph_api_version": "v21.0",
        }
        profile = _execute_json(composio_cli, "INSTAGRAM_GET_USER_INFO", profile_payload, runner=runner, account=os.environ.get("DAVE_INSTAGRAM_COMPOSIO_ACCOUNT", "TrulyBlueLive"))
        profile_data = profile.get("data") if isinstance(profile, dict) else {}
        if not profile.get("successful") or not isinstance(profile_data, dict):
            instagram_errors.append(f"Instagram account identity lookup failed for configured account {user_id}.")
            continue
        expected_username = os.environ.get("DAVE_INSTAGRAM_EXPECTED_USERNAME", "truly_group_south_africa")
        actual_username = str(profile_data.get("username") or "")
        status["instagram"]["account"] = {"username": actual_username, "id": str(profile_data.get("id") or ""), "media_count": profile_data.get("media_count"), "followers_count": profile_data.get("followers_count")}
        if expected_username and actual_username.casefold() != expected_username.casefold():
            instagram_errors.append(f"Wrong Instagram account: Composio resolved @{actual_username}; expected @{expected_username}. No media was used for learning.")
            continue
        payload = {
            "ig_user_id": user_id,
            "limit": 25,
            "since": since,
            "until": until,
            "fields": "id,caption,media_type,media_product_type,permalink,timestamp,username,like_count,comments_count",
            "graph_api_version": "v21.0",
            "auto_resolve_fb_page_id": True,
        }
        result = _execute_json(composio_cli, "INSTAGRAM_GET_IG_USER_MEDIA", payload, runner=runner, account=os.environ.get("DAVE_INSTAGRAM_COMPOSIO_ACCOUNT", "TrulyBlueLive"))
        if result.get("successful"):
            instagram_items.extend(_normalise_instagram_media(result, source_account=user_id, window="last_24h"))
        else:
            instagram_errors.append(str(result.get("error") or result)[:500])
        if not instagram_items:
            fallback_payload = {
                "ig_user_id": user_id,
                "limit": 10,
                "fields": payload["fields"],
                "graph_api_version": "v21.0",
                "auto_resolve_fb_page_id": True,
            }
            fallback = _execute_json(composio_cli, "INSTAGRAM_GET_IG_USER_MEDIA", fallback_payload, runner=runner, account=os.environ.get("DAVE_INSTAGRAM_COMPOSIO_ACCOUNT", "TrulyBlueLive"))
            if fallback.get("successful"):
                instagram_items.extend(_normalise_instagram_media(fallback, source_account=user_id, window="latest_available"))
    for item in instagram_items[:10]:
        insights = _fetch_instagram_media_insights(composio_cli, str(item.get("id", "")), runner=runner, account=os.environ.get("DAVE_INSTAGRAM_COMPOSIO_ACCOUNT", "TrulyBlueLive"))
        if insights.get("metrics"):
            item["insights"] = insights["metrics"]
        elif insights.get("blocker"):
            item["insights_blocker"] = insights["blocker"]
    if instagram_users and (instagram_items or not instagram_errors):
        status["instagram"].update({"connected": True, "status": "connected", "items": instagram_items})
    elif instagram_users and instagram_errors:
        status["instagram"].update({"status": "blocked", "blocker": "; ".join(instagram_errors)[:700]})

    twitter_items: list[dict[str, Any]] = []
    twitter_errors: list[str] = []
    for query in twitter_queries or []:
        payload = {
            "query": query,
            "max_results": 10,
            "start_time": (now - timedelta(hours=24)).isoformat().replace("+00:00", "Z"),
            "end_time": now.isoformat().replace("+00:00", "Z"),
            "tweet_fields": ["created_at", "public_metrics", "author_id"],
            "expansions": ["author_id"],
        }
        result = _execute_json(composio_cli, "TWITTER_RECENT_SEARCH", payload, runner=runner)
        if result.get("successful"):
            twitter_items.extend(_normalise_twitter_posts(result, query=query))
        else:
            twitter_errors.append(str(result.get("error") or result)[:500])
    if twitter_items:
        status["twitter"].update({"connected": True, "status": "connected", "items": twitter_items})
    elif twitter_errors:
        status["twitter"].update({"status": "blocked", "blocker": "; ".join(twitter_errors)[:700]})
    else:
        status["twitter"].update({"status": "not_linked", "blocker": "Twitter toolkit is discoverable in Composio, but no connected toolkit/query result is available yet. Link with: composio link twitter."})
    return status


def _fetch_instagram_media_insights(composio_cli: str, media_id: str, *, runner: Runner, account: str | None = None) -> dict[str, Any]:
    if not media_id:
        return {"metrics": {}, "blocker": "No Instagram media id available for insights."}
    result = _execute_json(
        composio_cli,
        "INSTAGRAM_GET_IG_MEDIA_INSIGHTS",
        {
            "ig_media_id": media_id,
            "metric": ["views", "reach", "likes", "comments", "saved", "shares", "total_interactions"],
            "period": "lifetime",
            "graph_api_version": "v21.0",
        },
        runner=runner,
        account=account,
    )
    if not result.get("successful"):
        return {"metrics": {}, "blocker": str(result.get("error") or result)[:500]}
    metrics = _normalise_insight_metrics(result)
    return {"metrics": metrics, "blocker": "" if metrics else "Instagram insights returned no metric values."}


def _normalise_insight_metrics(payload: dict[str, Any]) -> dict[str, Any]:
    metrics: dict[str, Any] = {}
    for row in _deep_find_lists(payload):
        if not isinstance(row, dict) or not row.get("name"):
            continue
        value: Any = row.get("total_value", {}).get("value") if isinstance(row.get("total_value"), dict) else row.get("total_value")
        if value is None and isinstance(row.get("values"), list) and row["values"]:
            first = row["values"][0]
            value = first.get("value") if isinstance(first, dict) else first
        if value is not None:
            metrics[str(row.get("name"))] = value
    return metrics


def social_findings_to_market_items(social: dict[str, Any]) -> list[dict[str, str]]:
    items: list[dict[str, str]] = []
    for item in social.get("instagram", {}).get("items", []) or []:
        caption = str(item.get("caption") or "")
        title = f"Instagram {item.get('media_type', 'media')} from {item.get('username') or item.get('source_account') or 'connected account'}"
        snippet = " ".join(
            part
            for part in [
                caption[:300],
                f"Posted {item.get('timestamp', '')}",
                f"likes={item.get('like_count', '')}",
                f"comments={item.get('comments_count', '')}",
                _insights_snippet(item.get("insights", {})),
            ]
            if part
        )
        items.append({"query": "composio_instagram_recent_media", "title": title, "url": str(item.get("permalink") or ""), "snippet": snippet})
    for item in social.get("twitter", {}).get("items", []) or []:
        text = str(item.get("text") or "")
        title = f"X/Twitter recent post from {item.get('username') or item.get('author_id') or 'source'}"
        items.append({"query": "composio_twitter_recent_search", "title": title, "url": str(item.get("url") or ""), "snippet": text[:500]})
    return items


def _insights_snippet(insights: Any) -> str:
    if not isinstance(insights, dict) or not insights:
        return ""
    parts = [f"{key}={value}" for key, value in insights.items() if key in {"views", "reach", "saved", "shares", "total_interactions"}]
    return "insights: " + ", ".join(parts) if parts else ""


def _execute_json(composio_cli: str, slug: str, payload: dict[str, Any], *, runner: Runner, account: str | None = None) -> dict[str, Any]:
    command = [composio_cli, "execute", slug]
    if account:
        command.extend(["--account", account])
    command.extend(["-d", json.dumps(payload)])
    try:
        result = runner(command, capture_output=True, text=True, check=False, timeout=120)
    except TypeError:
        result = runner(command, capture_output=True, text=True, check=False)
    except Exception as exc:
        return {"successful": False, "error": str(exc)}
    if result.returncode != 0:
        return {"successful": False, "error": (result.stderr or result.stdout or "Composio command failed.").strip()}
    try:
        parsed = json.loads(result.stdout or "{}")
    except json.JSONDecodeError:
        return {"successful": False, "error": (result.stdout or result.stderr or "Composio returned non-JSON output.").strip()}
    if "successful" not in parsed:
        parsed["successful"] = not parsed.get("error")
    return parsed


def _normalise_instagram_media(payload: dict[str, Any], *, source_account: str, window: str) -> list[dict[str, Any]]:
    rows = _deep_find_lists(payload)
    media = []
    for row in rows:
        if not isinstance(row, dict) or not row.get("id"):
            continue
        media.append(
            {
                "id": str(row.get("id", "")),
                "source_account": source_account,
                "username": str(row.get("username", "")),
                "caption": str(row.get("caption", "")),
                "media_type": str(row.get("media_type", "")),
                "media_product_type": str(row.get("media_product_type", "")),
                "permalink": str(row.get("permalink", "")),
                "timestamp": str(row.get("timestamp", "")),
                "like_count": row.get("like_count", ""),
                "comments_count": row.get("comments_count", ""),
                "window": window,
            }
        )
    return media


def _normalise_twitter_posts(payload: dict[str, Any], *, query: str) -> list[dict[str, Any]]:
    rows = _deep_find_lists(payload)
    posts = []
    for row in rows:
        if not isinstance(row, dict) or not row.get("id") or not row.get("text"):
            continue
        posts.append(
            {
                "id": str(row.get("id", "")),
                "query": query,
                "text": str(row.get("text", "")),
                "created_at": str(row.get("created_at", "")),
                "author_id": str(row.get("author_id", "")),
                "public_metrics": row.get("public_metrics", {}),
                "url": f"https://x.com/i/web/status/{row.get('id')}",
            }
        )
    return posts


def _deep_find_lists(value: Any) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    if isinstance(value, list):
        if all(isinstance(item, dict) for item in value):
            found.extend(value)
        for item in value:
            found.extend(_deep_find_lists(item))
    elif isinstance(value, dict):
        for key, item in value.items():
            if key in {"data", "items", "results"}:
                found.extend(_deep_find_lists(item))
            elif isinstance(item, (dict, list)):
                found.extend(_deep_find_lists(item))
    return found
