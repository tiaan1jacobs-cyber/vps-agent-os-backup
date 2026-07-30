from __future__ import annotations

import argparse
import json
from pathlib import Path

from trulyblue_os.dave_posting import (
    DEFAULT_COMPOSIO_ACCOUNT_NAME,
    build_publish_queue,
    build_publish_queue_from_db,
    write_publish_queue,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Dave's dry-run publish queue from approval cards or workflow records.")
    parser.add_argument("--approval-json", help="Path to approval_cards.json")
    parser.add_argument("--workflow-db", help="Path to workflow SQLite DB; when set, scheduled records become the queue source")
    parser.add_argument("--platform", default="instagram")
    parser.add_argument("--publish-mode", default="dry_run", choices=["dry_run", "live"])
    parser.add_argument("--provider", default="meta_simulator", choices=["meta_simulator", "composio"])
    parser.add_argument("--composio-account-name", default=DEFAULT_COMPOSIO_ACCOUNT_NAME)
    parser.add_argument("--composio-tool-slug", default="")
    parser.add_argument("--as-of", help="Optional ISO timestamp used to decide which scheduled records are due")
    parser.add_argument("--include-future", action="store_true", help="Include scheduled records whose publish time has not arrived yet")
    parser.add_argument("--output", default="reports/dave/publish/latest")
    args = parser.parse_args()

    if args.workflow_db:
        queue = build_publish_queue_from_db(
            args.workflow_db,
            platform=args.platform,
            publish_mode=args.publish_mode,
            as_of=args.as_of,
            include_future=args.include_future,
            publish_provider=args.provider,
            composio_account_name=args.composio_account_name,
            composio_tool_slug=args.composio_tool_slug,
        )
    else:
        if not args.approval_json:
            raise SystemExit("--approval-json is required when --workflow-db is not provided")
        approval_cards = json.loads(Path(args.approval_json).read_text(encoding="utf-8"))
        queue = build_publish_queue(
            approval_cards,
            platform=args.platform,
            publish_mode=args.publish_mode,
            publish_provider=args.provider,
            composio_account_name=args.composio_account_name,
            composio_tool_slug=args.composio_tool_slug,
        )
    written = write_publish_queue(queue, args.output)
    print(json.dumps({"status": "dave_publish_queue_created", "queue_count": len(queue), **written}, indent=2))


if __name__ == "__main__":
    main()
