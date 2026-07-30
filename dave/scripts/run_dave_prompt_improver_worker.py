from __future__ import annotations

import argparse
import json
from pathlib import Path

from trulyblue_os.dave_prompt_improver_worker import PROMPT_PATH, build_prompt_improvement_plan, write_prompt_improvement_files


def _load_json(path: str | None) -> dict:
    if not path:
        return {}
    target = Path(path)
    if not target.exists():
        return {}
    return json.loads(target.read_text(encoding="utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Dave prompt improver in review-only mode.")
    parser.add_argument("--learning-json", default="reports/learning_worker/latest/learning_worker.json")
    parser.add_argument("--prompt", default=str(PROMPT_PATH))
    parser.add_argument("--output-dir", default="reports/prompt_improver/latest")
    args = parser.parse_args()

    learning = _load_json(args.learning_json)
    prompt_text = Path(args.prompt).read_text(encoding="utf-8")
    plan = build_prompt_improvement_plan(learning, prompt_text)
    written = write_prompt_improvement_files(plan, args.output_dir)
    print(json.dumps({"status": plan["status"], "suggestion_count": len(plan["suggestions"]), **written}, indent=2))


if __name__ == "__main__":
    main()
