from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from trulyblue_os.dave_posting import build_publish_queue_from_db, write_publish_queue
from trulyblue_os.dave_publish_exec import execute_publish_queue, write_publish_execution_report


SUCCESS_STATUSES = {"dry_run_ready", "posted"}


def run_posting_worker(
    workflow_db_path: Path | str,
    *,
    output_dir: Path | str,
    platform: str = "instagram",
    publish_mode: str = "dry_run",
    publish_provider: str = "meta_simulator",
    composio_account_name: str = "TrulyBlueLive",
    composio_tool_slug: str = "",
    expected_instagram_username: str = "",
    expected_instagram_user_id: str = "",
    as_of: str | None = None,
    include_future: bool = False,
) -> dict[str, Any]:
    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    queue = build_publish_queue_from_db(
        workflow_db_path,
        platform=platform,
        publish_mode=publish_mode,
        publish_provider=publish_provider,
        composio_account_name=composio_account_name,
        composio_tool_slug=composio_tool_slug,
        expected_instagram_username=expected_instagram_username,
        expected_instagram_user_id=expected_instagram_user_id,
        as_of=as_of,
        include_future=include_future,
    )
    queue_written = write_publish_queue(queue, output / "queue")
    results = execute_publish_queue(queue, workflow_db_path=workflow_db_path, as_of=as_of)
    execution_written = write_publish_execution_report(results, output / "execution")
    failures = [item for item in results if item.get("status") not in SUCCESS_STATUSES]
    summary = {
        "worker_name": "posting_worker",
        "brand": "TrulyBlue",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "status": "complete" if not failures else "completed_with_failures",
        "platform": platform,
        "publish_mode": publish_mode,
        "publish_provider": publish_provider,
        "queue_count": len(queue),
        "result_count": len(results),
        "success_count": len(results) - len(failures),
        "failure_count": len(failures),
        "failures": failures,
        "results": results,
        "queue_json_path": queue_written["json_path"],
        "queue_markdown_path": queue_written["markdown_path"],
        "execution_json_path": execution_written["json_path"],
        "execution_markdown_path": execution_written["markdown_path"],
        "safety_rule": "Only scheduled approval records are queued. Unapproved drafts are ignored.",
    }
    _write_summary(summary, output)
    return summary


def _write_summary(summary: dict[str, Any], output_dir: Path) -> None:
    (output_dir / "posting_worker.json").write_text(json.dumps(summary, indent=2, sort_keys=True), encoding="utf-8")
    lines = [
        "# Dave Posting Worker",
        "",
        f"Status: {summary['status']}",
        f"Queued: {summary['queue_count']}",
        f"Results: {summary['result_count']}",
        f"Successes: {summary['success_count']}",
        f"Failures: {summary['failure_count']}",
        "",
        "## Safety",
        "",
        summary["safety_rule"],
        "",
    ]
    if summary["failures"]:
        lines.extend(["## Failures", ""])
        for failure in summary["failures"]:
            lines.append(f"- {failure.get('asset_name', 'unknown')}: {failure.get('error', failure.get('status', 'failed'))}")
    (output_dir / "posting_worker.md").write_text("\n".join(lines), encoding="utf-8")
