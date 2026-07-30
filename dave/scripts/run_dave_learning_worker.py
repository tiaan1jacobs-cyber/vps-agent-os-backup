from __future__ import annotations

import argparse
import json
from pathlib import Path

from trulyblue_os.dave_learning_worker import build_learning_worker_summary, write_learning_worker_files


def _load_json(path: str | None, default):
    if not path:
        return default
    target = Path(path)
    if not target.exists():
        return default
    return json.loads(target.read_text(encoding="utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Dave learning worker from analytics and publish execution results.")
    parser.add_argument("--analytics-json", help="Optional analytics JSON list")
    parser.add_argument("--execution-json", default="reports/posting_worker/latest/execution/dave_publish_execution.json")
    parser.add_argument("--output-dir", default="reports/learning_worker/latest")
    args = parser.parse_args()

    analytics = _load_json(args.analytics_json, [])
    executions = _load_json(args.execution_json, [])
    summary = build_learning_worker_summary(analytics, executions)
    written = write_learning_worker_files(summary, args.output_dir)
    print(json.dumps({"status": summary["status"], "sample_size": summary["learning_summary"]["sample_size"], **written}, indent=2))


if __name__ == "__main__":
    main()
