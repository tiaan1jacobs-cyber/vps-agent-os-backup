from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from trulyblue_os.composio_drive import collect_composio_drive_briefing
from trulyblue_os.db import init_db
from trulyblue_os.composio_social import collect_composio_social_research, social_findings_to_market_items
from trulyblue_os.apify_social import (
    apify_findings_to_market_items,
    collect_apify_social_research,
)
from trulyblue_os.instagram_competitor_research import (
    DEFAULT_COMPETITOR_HANDLES,
    scrape_public_instagram_profiles,
    write_instagram_competitor_outputs,
)
from trulyblue_os.market_research import (
    SearchFetcher,
    analyse_market_patterns,
    collect_market_research,
    write_market_research_files,
)


def run_research_worker(
    *,
    db_path: Path | str,
    output_dir: Path | str,
    queries: list[str] | None = None,
    fetcher: Any | None = None,
    max_results_per_query: int = 5,
    use_composio_social: bool = False,
    use_composio_drive: bool = False,
    use_instagram_competitor_research: bool = False,
    instagram_handles: list[str] | None = None,
    max_instagram_posts: int = 20,
    instagram_delay: float = 2.0,
    use_apify_social: bool = False,
    apify_profiles: list[str] | None = None,
    apify_hashtags: list[str] | None = None,
    apify_token: str | None = None,
    repo_root: Path | str | None = None,
) -> dict[str, str]:
    items = collect_market_research(queries, fetcher=fetcher, max_results_per_query=max_results_per_query)
    drive_briefing = collect_composio_drive_briefing() if use_composio_drive else {}
    social_research = collect_composio_social_research(twitter_queries=_default_twitter_queries()) if use_composio_social else {}
    items.extend(social_findings_to_market_items(social_research))

    apify_status: dict[str, Any] = {}
    if use_apify_social:
        apify_status = collect_apify_social_research(
            profiles=apify_profiles,
            hashtags=apify_hashtags,
            token=apify_token,
        )
        items.extend(apify_findings_to_market_items(apify_status))

    instagram_competitor_status: dict[str, Any] = {}
    if use_instagram_competitor_research:
        handles = instagram_handles or DEFAULT_COMPETITOR_HANDLES
        instagram_payload = scrape_public_instagram_profiles(
            handles,
            max_posts_per_profile=max_instagram_posts,
            delay_seconds=instagram_delay,
        )
        root = Path(repo_root) if repo_root else Path(output_dir).parent.parent
        competitor_output_dir = root / "01_BRAND_ANALYSIS"
        written_competitor = write_instagram_competitor_outputs(instagram_payload, competitor_output_dir)
        instagram_competitor_status = {
            "enabled": True,
            "feed_path": written_competitor["feed_path"],
            "analysis_path": written_competitor["analysis_path"],
            "profiles_requested": handles,
            "profile_status": instagram_payload.get("profile_status", []),
            "posts_collected": len(instagram_payload.get("posts", [])),
        }

    brief = analyse_market_patterns(
        items,
        social_research=social_research,
        drive_briefing=drive_briefing,
        instagram_competitor_status=instagram_competitor_status,
        apify_social_research=apify_status,
    )
    summary = _worker_summary(brief)
    written = write_market_research_files(summary, output_dir)
    persist_research_run(db_path, summary, written)
    return written


def _default_twitter_queries() -> list[str]:
    return [
        '("blue light glasses" OR eyewear OR sunglasses) (reel OR caption OR routine OR screen) lang:en -is:retweet',
        '(GUNNAR OR "Felix Gray" OR Warby OR Zenni) (glasses OR eyewear OR sunglasses) lang:en -is:retweet',
    ]


def persist_research_run(db_path: Path | str, summary: dict[str, Any], written: dict[str, str]) -> None:
    conn = sqlite3.connect(db_path)
    try:
        init_db(conn)
        conn.execute(
            """
            insert into research_runs (
                run_id, worker_name, research_type, summary_json, report_json_path, report_markdown_path
            ) values (?, ?, ?, ?, ?, ?)
            on conflict(run_id) do update set
                worker_name=excluded.worker_name,
                research_type=excluded.research_type,
                summary_json=excluded.summary_json,
                report_json_path=excluded.report_json_path,
                report_markdown_path=excluded.report_markdown_path
            """,
            (
                summary["run_id"],
                summary["worker_name"],
                summary["research_type"],
                json.dumps(summary, sort_keys=True),
                written["json_path"],
                written["markdown_path"],
            ),
        )
        conn.commit()
    finally:
        conn.close()



def get_latest_research_run(db_path: Path | str) -> dict[str, Any]:
    conn = sqlite3.connect(db_path)
    try:
        init_db(conn)
        row = conn.execute(
            """
            select summary_json, report_json_path, report_markdown_path
            from research_runs
            order by datetime(created_at) desc, run_id desc
            limit 1
            """
        ).fetchone()
    finally:
        conn.close()
    if not row:
        return {
            "worker_name": "researcher",
            "status": "idle",
            "source_count": 0,
            "sources": [],
            "patterns_found": {"hook_patterns": {}, "format_patterns": {}, "cta_patterns": {}},
            "recommendations": [],
            "confidence": "unknown",
            "report_json_path": None,
            "report_markdown_path": None,
        }
    payload = json.loads(row[0])
    payload["report_json_path"] = row[1]
    payload["report_markdown_path"] = row[2]
    return payload



def _worker_summary(brief: dict[str, Any]) -> dict[str, Any]:
    patterns_found = {
        "hook_patterns": brief.get("hook_patterns", {}),
        "format_patterns": brief.get("format_patterns", {}),
        "cta_patterns": brief.get("cta_patterns", {}),
    }
    source_count = int(brief.get("source_count", 0) or 0)
    matched_pattern_count = sum(len(section) for section in patterns_found.values())
    if source_count >= 6 and matched_pattern_count >= 4:
        confidence = "high"
    elif source_count >= 3 and matched_pattern_count >= 2:
        confidence = "medium"
    else:
        confidence = "low"
    return {
        **brief,
        "run_id": str(brief.get("created_at") or "research-run"),
        "worker_name": "researcher",
        "status": "complete",
        "patterns_found": patterns_found,
        "recommendations": brief.get("content_recommendations", []),
        "confidence": confidence,
    }
