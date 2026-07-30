#!/usr/bin/env python3
"""Refresh the generated current-state section in DAVE.md."""
from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOC = ROOT / "DAVE.md"
START = "<!-- DAVE_CONTEXT_GENERATED_START -->"
END = "<!-- DAVE_CONTEXT_GENERATED_END -->"


def read_json(path: Path, fallback):
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return fallback
    return value


def launchd_state() -> str:
    try:
        result = subprocess.run(
            ["launchctl", "list"], capture_output=True, text=True, check=False, timeout=10
        )
    except (FileNotFoundError, subprocess.SubprocessError):
        return "not_verified"
    for line in result.stdout.splitlines():
        if "com.trulyblue.dave-autopilot" in line:
            parts = line.split()
            return "failed_exit_" + parts[0] if parts and parts[0] != "-" else "loaded"
    return "not_loaded"


def build_section() -> str:
    autopilot = read_json(ROOT / "reports/autopilot/latest/autopilot_state.json", {})
    runtime = read_json(ROOT / "data/dave_runtime.json", {})
    analytics = read_json(ROOT / "reports/analytics/latest/analytics.json", [])
    learning = read_json(ROOT / "reports/learning_worker/latest/learning_worker.json", {})
    picker = read_json(ROOT / "reports/content_picker/latest/content_picker.json", {})
    intelligence = read_json(ROOT / "reports/asset_intelligence/latest/asset_intelligence.json", {})
    slot_plan = read_json(ROOT / "reports/strategy/latest/slot_plan.json", {})
    connection = read_json(ROOT / "reports/analytics/latest/instagram_connection_check.json", {})
    usernames = sorted({str(item.get("username")) for item in analytics if item.get("username")})
    current = datetime.now(timezone.utc).isoformat()
    lines = [
        START,
        f"- Context refreshed: `{current}`",
        f"- Autopilot: `{autopilot.get('status', 'not_run_yet')}`; last run `{autopilot.get('last_run_at', 'unknown')}`",
        f"- Native launchd scheduler: `{launchd_state()}`",
        f"- Hermes scheduler: `{'enabled' if autopilot else 'not_verified'}`",
        f"- Cycle interval: `{autopilot.get('cycle_interval_hours', 8)}h`; research interval: `{autopilot.get('research_interval_hours', 24)}h`",
        f"- Publish mode: `{runtime.get('publish_mode', autopilot.get('publish_mode', 'unknown'))}`; explicit approval required: `{autopilot.get('live_posting_requires_explicit_approval', True)}`",
        f"- Instagram connection: `{connection.get('status', 'not_checked')}`; account `{connection.get('connected_account', {}).get('username', 'unknown')}`; expected `{connection.get('expected_account', 'unknown')}`",
        f"- Analytics: `{len(analytics)}` rows; usernames: `{', '.join(usernames) or 'none recorded'}`",
        f"- Learning sample size: `{learning.get('learning_summary', {}).get('sample_size', 0)}`",
        f"- Learned best angle/format/window: `{learning.get('learning_summary', {}).get('best_angle', 'unknown')}` / `{learning.get('learning_summary', {}).get('best_format', 'unknown')}` / `{learning.get('learning_summary', {}).get('best_posting_window', 'unknown')}`",
        f"- Asset intelligence: `{intelligence.get('asset_count', 'unknown')}` records; refreshed `{intelligence.get('refreshed_count', 'unknown')}`; reused `{intelligence.get('reused_count', 'unknown')}`",
        f"- Slot plan: `{slot_plan.get('cadence', 'not_created')}`",
        f"- Current picker asset pool: `{picker.get('asset_pool_count', 'unknown')}`; lifestyle gap: `{picker.get('lifestyle_gap', 'unknown')}`",
        f"- Dashboard: `http://127.0.0.1:5173/`",
        END,
    ]
    return "\n".join(lines)


def main() -> None:
    content = DOC.read_text(encoding="utf-8")
    start = content.index(START)
    end = content.index(END, start) + len(END)
    updated = content[:start] + build_section() + content[end:]
    DOC.write_text(updated, encoding="utf-8")
    print(json.dumps({"status": "updated", "path": str(DOC)}, indent=2))


if __name__ == "__main__":
    import json
    main()
