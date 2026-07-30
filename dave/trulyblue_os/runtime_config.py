"""Persisted runtime controls for Dave's local operator."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

DEFAULTS: dict[str, Any] = {
    "publish_mode": "dry_run",
    "publish_provider": "meta_simulator",
    "composio_drive_account": "Truly Group",
    "composio_instagram_account": "TrulyBlueLive",
    "instagram_user_id": "",
    "instagram_expected_username": "truly_group_south_africa",
}


def load_runtime_config(repo_root: Path | str = ".") -> dict[str, Any]:
    path = Path(repo_root) / "data" / "dave_runtime.json"
    config = dict(DEFAULTS)
    if path.exists():
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(value, dict):
                config.update(value)
        except (OSError, json.JSONDecodeError):
            pass
    return config
