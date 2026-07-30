"""Persistent handoff ledger for the sequential Dave worker chain."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ORDER = ["research", "source_asset_analyser", "content_picker", "edit_planner", "writer", "post_prep", "asset_editor", "approval", "posting", "analytics", "learning", "prompt_improver"]


def begin_pipeline(path: Path | str, *, run_id: str) -> dict[str, Any]:
    state = {"run_id": run_id, "updated_at": _now(), "stages": {key: {"status": "waiting", "updated_at": _now()} for key in ORDER}}
    return _write(path, state)


def mark_stage(path: Path | str, key: str, *, status: str, input_path: str = "", output_path: str = "", handoff: str = "", blocker: str = "") -> dict[str, Any]:
    path = Path(path)
    state = _read(path)
    stage = state.setdefault("stages", {}).setdefault(key, {})
    stage.update({"status": status, "updated_at": _now(), "input_path": input_path, "output_path": output_path, "handoff": handoff, "blocker": blocker})
    state["updated_at"] = _now()
    return _write(path, state)


def _read(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {"stages": {}}
    except (OSError, json.JSONDecodeError):
        return {"stages": {}}


def _write(path: Path | str, state: dict[str, Any]) -> dict[str, Any]:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2, sort_keys=True), encoding="utf-8")
    return state


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()
