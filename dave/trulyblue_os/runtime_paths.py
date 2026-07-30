"""Portable executable and project path discovery for Dave."""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path


def project_root() -> Path:
    override = os.environ.get("DAVE_PROJECT_ROOT", "").strip()
    return Path(override).expanduser().resolve() if override else Path(__file__).resolve().parent.parent


def python_executable(root: Path | None = None) -> str:
    override = os.environ.get("DAVE_PYTHON", "").strip()
    if override:
        return str(Path(override).expanduser())
    root = root or project_root()
    candidates = [root / ".venv" / "bin" / "python", root / ".venv" / "Scripts" / "python.exe"]
    for candidate in candidates:
        if candidate.exists():
            return str(candidate)
    return sys.executable


def composio_executable() -> str:
    override = os.environ.get("COMPOSIO_CLI", "").strip()
    if override:
        return str(Path(override).expanduser())
    discovered = shutil.which("composio")
    if discovered:
        return discovered
    return str(Path.home() / ".composio" / "composio")
