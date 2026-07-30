from __future__ import annotations

import argparse
import json
from pathlib import Path

from trulyblue_os.dave_publish_exec import execute_publish_queue, write_publish_execution_report


def main() -> None:
    parser = argparse.ArgumentParser(description="Execute Dave's publish queue in a deterministic dry-run or live simulation mode.")
    parser.add_argument("--queue-json", required=True, help="Path to dave_publish_queue.json")
    parser.add_argument("--workflow-db", help="Optional workflow SQLite DB path for status feedback")
    parser.add_argument("--as-of", help="Optional ISO timestamp used to decide whether scheduled items are due")
    parser.add_argument("--output", default="reports/dave/publish_exec/latest")
    args = parser.parse_args()

    queue = json.loads(Path(args.queue_json).read_text(encoding="utf-8"))
    results = execute_publish_queue(queue, workflow_db_path=args.workflow_db, as_of=args.as_of)
    written = write_publish_execution_report(results, args.output)
    print(json.dumps({"status": "dave_publish_exec_complete", "result_count": len(results), **written}, indent=2))


if __name__ == "__main__":
    main()
