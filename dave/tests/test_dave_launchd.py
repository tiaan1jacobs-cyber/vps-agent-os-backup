"""Tests for the Dave autopilot launchd packaging."""
from __future__ import annotations

import os
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = REPO_ROOT / "scripts" / "dave-autopilot.sh"
PLIST_PATH = REPO_ROOT / "scripts" / "dave-autopilot.plist"


def test_dave_autopilot_script_exists():
    assert SCRIPT_PATH.exists(), f"Missing autopilot script at {SCRIPT_PATH}"


def test_dave_autopilot_script_is_executable():
    assert os.access(str(SCRIPT_PATH), os.X_OK), "dave-autopilot.sh must be executable"


def test_dave_autopilot_script_discovers_portable_python():
    text = SCRIPT_PATH.read_text(encoding="utf-8")
    assert ".venv/bin/python" in text
    assert "command -v python3" in text
    assert "/Users/Topg" not in text
    assert "/opt/anaconda3" not in text
    assert "run_dave_autopilot.py" in text
    assert "--force-research" in text


def test_launchd_plist_exists():
    assert PLIST_PATH.exists(), f"Missing launchd plist at {PLIST_PATH}"


def test_launchd_plist_uses_eight_hour_interval():
    text = PLIST_PATH.read_text(encoding="utf-8")
    assert "<integer>28800</integer>" in text, "StartInterval must be 28800 seconds (8 hours)"


def test_install_script_exists_and_is_executable():
    install_script = REPO_ROOT / "scripts" / "install_dave_scheduler.sh"
    assert install_script.exists()
    assert os.access(str(install_script), os.X_OK)
    text = install_script.read_text(encoding="utf-8")
    assert '"0 7 * * *"' in text
    assert '"every 15m"' in text
