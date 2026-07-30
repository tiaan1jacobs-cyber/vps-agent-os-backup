from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any


def build_learning_summary(
    analytics: list[dict[str, Any]],
    *,
    as_of: str | None = None,
    max_age_days: int | None = None,
) -> dict[str, Any]:
    analytics = analytics or []
    active, expired = _fresh_evidence(analytics, as_of=as_of, max_age_days=max_age_days)
    analytics = active
    freshness = {
        "as_of": _as_of(as_of).isoformat(),
        "max_age_days": max_age_days,
        "active_evidence_count": len(active),
        "expired_evidence_count": len(expired),
        "rule": "New evidence refreshes the current strategy; evidence outside the rolling window is expired, not treated as a permanent rule.",
    }
    if not analytics:
        return {
            "sample_size": 0,
            "best_posting_window": "unknown",
            "best_format": "unknown",
            "best_angle": "unknown",
            "best_hook_family": "unknown",
            "next_changes": ["Collect more current post results before changing strategy."],
            "learning_mode": "rolling_refresh",
            "freshness": freshness,
        }

    window_scores = _mean_scores(analytics, "posted_at", transform=_posted_window)
    format_scores = _mean_scores(analytics, "post_type")
    angle_scores = _total_scores(analytics, "content_angle")
    hook_scores = _total_scores(analytics, "hook_family")

    best_window = _best_key(window_scores)
    best_format = _best_key(format_scores)
    best_angle = _best_key(angle_scores)
    best_hook = _best_key(hook_scores)

    return {
        "sample_size": len(analytics),
        "learning_mode": "rolling_refresh",
        "freshness": freshness,
        "best_posting_window": best_window,
        "best_format": best_format,
        "best_angle": best_angle,
        "best_hook_family": best_hook,
        "top_posts": sorted(analytics, key=_score, reverse=True)[:3],
        "next_changes": [
            f"Post more often around {best_window} because it is currently performing best.",
            f"Lean harder into {best_format} format because it is winning right now.",
            f"Repeat more {best_angle} content angles and {best_hook} hooks in the next batch.",
        ],
    }


def render_learning_markdown(summary: dict[str, Any]) -> str:
    lines = [
        "# Dave Learning Report",
        "",
        f"Sample size: {summary['sample_size']}",
        f"Best posting window: {summary['best_posting_window']}",
        f"Best format: {summary['best_format']}",
        f"Best angle: {summary['best_angle']}",
        f"Best hook family: {summary['best_hook_family']}",
        "",
        "## Next changes",
        "",
    ]
    for item in summary.get("next_changes", []):
        lines.append(f"- {item}")
    lines.extend(["", "## Top posts", ""])
    for post in summary.get("top_posts", []):
        lines.append(f"- {post.get('asset_name', post.get('post_id', 'unknown'))}: score {_score(post):.3f}")
    return "\n".join(lines)


def write_learning_report(summary: dict[str, Any], output_dir: Path | str) -> dict[str, str]:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    json_path = output / "dave_learning_report.json"
    markdown_path = output / "dave_learning_report.md"
    json_path.write_text(json.dumps(summary, indent=2, sort_keys=True), encoding="utf-8")
    markdown_path.write_text(render_learning_markdown(summary), encoding="utf-8")
    return {"json_path": str(json_path), "markdown_path": str(markdown_path)}


def _as_of(value: str | None) -> datetime:
    if value:
        parsed = datetime.fromisoformat(value)
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc)


def _fresh_evidence(
    analytics: list[dict[str, Any]],
    *,
    as_of: str | None,
    max_age_days: int | None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    if max_age_days is None:
        return list(analytics), []
    cutoff = _as_of(as_of) - timedelta(days=max(1, max_age_days))
    active: list[dict[str, Any]] = []
    expired: list[dict[str, Any]] = []
    for item in analytics:
        raw = str(item.get("collected_at") or item.get("posted_at") or "")
        try:
            observed = datetime.fromisoformat(raw)
            observed = observed if observed.tzinfo else observed.replace(tzinfo=timezone.utc)
        except ValueError:
            expired.append(item)
            continue
        (active if observed >= cutoff else expired).append(item)
    return active, expired


def _score(item: dict[str, Any]) -> float:
    return float(item.get("engagement_rate", 0) or 0) + float(item.get("saves", 0) or 0) * 0.002


def _posted_window(value: Any) -> str:
    text = str(value or "")
    if "T" not in text:
        return "unknown"
    return text.split("T", 1)[1][:5]


def _mean_scores(analytics: list[dict[str, Any]], key: str, transform=None) -> dict[str, float]:
    buckets: dict[str, list[float]] = defaultdict(list)
    for item in analytics:
        raw = item.get(key, "unknown")
        label = transform(raw) if transform else str(raw or "unknown")
        buckets[label].append(_score(item))
    return {label: sum(values) / len(values) for label, values in buckets.items() if values}


def _total_scores(analytics: list[dict[str, Any]], key: str, transform=None) -> dict[str, float]:
    buckets: dict[str, float] = defaultdict(float)
    for item in analytics:
        raw = item.get(key, "unknown")
        label = transform(raw) if transform else str(raw or "unknown")
        buckets[label] += _score(item)
    return dict(buckets)


def _best_key(scores: dict[str, float]) -> str:
    return max(scores, key=scores.get) if scores else "unknown"
