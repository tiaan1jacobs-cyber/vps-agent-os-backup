from __future__ import annotations

import os
from pathlib import Path

from trulyblue_os.runtime_paths import composio_executable, python_executable, project_root


ROOT = Path(__file__).resolve().parent.parent


def test_runtime_paths_support_portable_overrides(monkeypatch, tmp_path):
    monkeypatch.setenv("DAVE_PROJECT_ROOT", str(tmp_path / "portable-dave"))
    monkeypatch.setenv("DAVE_PYTHON", str(tmp_path / "python"))
    monkeypatch.setenv("COMPOSIO_CLI", str(tmp_path / "composio"))
    assert project_root() == (tmp_path / "portable-dave").resolve()
    assert python_executable() == str(tmp_path / "python")
    assert composio_executable() == str(tmp_path / "composio")


def test_installer_is_executable_and_excludes_credentials():
    installer = ROOT / "scripts" / "install_dave.sh"
    builder = ROOT / "scripts" / "build_dave_installer.py"
    assert installer.exists() and os.access(installer, os.X_OK)
    assert builder.exists() and os.access(builder, os.X_OK)
    text = installer.read_text(encoding="utf-8")
    assert "data/dave_runtime.json" in text
    assert "--exclude '.env'" in text
    assert '"publish_mode": "dry_run"' in text
    assert "unset PYTHONPATH PYTHONHOME VIRTUAL_ENV" in text
    assert "/Users/Topg" not in text
    assert "/opt/anaconda3" not in text


def test_start_script_uses_local_venv_and_bare_local_url():
    text = (ROOT / "scripts" / "start_dave_os.sh").read_text(encoding="utf-8")
    assert ".venv/bin/python" in text
    assert "http://127.0.0.1:5173/" in text
    assert "/Users/Topg" not in text