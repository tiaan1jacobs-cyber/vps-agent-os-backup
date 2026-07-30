from __future__ import annotations

import argparse
import json

from trulyblue_os.dave_posting_worker import run_posting_worker


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Dave posting worker from scheduled approval records.")
    parser.add_argument("--workflow-db", default="data/trulyblue.sqlite")
    parser.add_argument("--output-dir", default="reports/posting_worker/latest")
    parser.add_argument("--platform", default="instagram")
    parser.add_argument("--publish-mode", default="dry_run", choices=["dry_run", "live"])
    parser.add_argument("--provider", default="meta_simulator", choices=["meta_simulator", "composio"])
    parser.add_argument("--composio-account-name", default="TrulyBlueLive")
    parser.add_argument("--composio-tool-slug", default="")
    parser.add_argument("--expected-instagram-username", default="")
    parser.add_argument("--expected-instagram-user-id", default="")
    parser.add_argument("--as-of", help="Optional ISO timestamp used to decide which scheduled records are due")
    parser.add_argument("--include-future", action="store_true", help="Include future scheduled records instead of only due records")
    args = parser.parse_args()

    summary = run_posting_worker(
        args.workflow_db,
        output_dir=args.output_dir,
        platform=args.platform,
        publish_mode=args.publish_mode,
        publish_provider=args.provider,
        composio_account_name=args.composio_account_name,
        composio_tool_slug=args.composio_tool_slug,
        expected_instagram_username=args.expected_instagram_username,
        expected_instagram_user_id=args.expected_instagram_user_id,
        as_of=args.as_of,
        include_future=args.include_future,
    )
    print(json.dumps({"status": summary["status"], "queue_count": summary["queue_count"], "failure_count": summary["failure_count"], "summary_json_path": f"{args.output_dir}/posting_worker.json"}, indent=2))


if __name__ == "__main__":
    main()
