from __future__ import annotations

import re
from pathlib import Path

from trulyblue_os.dave_system_registry import SYSTEM_PATHS, WORKERS

ROOT = Path(__file__).resolve().parent.parent


def test_dave_registry_points_to_existing_source_files_and_tests():
    for worker in WORKERS:
        for key in ("module", "runner", "test"):
            relative = worker[key].split("::", 1)[0]
            path = ROOT / relative
            assert path.exists(), f"{worker['key']} {key} missing: {relative}"


def test_dave_registry_has_complete_handoffs():
    required = {"key", "name", "purpose", "inputs", "output", "module", "runner", "test", "runtime"}
    for worker in WORKERS:
        assert required <= worker.keys(), f"Incomplete registry entry: {worker.get('key')}"
        assert worker["inputs"]
        assert worker["output"]


def test_dave_system_paths_are_current():
    assert SYSTEM_PATHS["dashboard_url"] == "http://127.0.0.1:5173/"
    assert (ROOT / SYSTEM_PATHS["workflow_db"]).exists()
    assert (ROOT / SYSTEM_PATHS["autopilot"]).exists()
    assert (ROOT / SYSTEM_PATHS["scheduler_installer"]).exists()
    assert (ROOT / SYSTEM_PATHS["portable_installer"]).exists()
    assert (ROOT / SYSTEM_PATHS["installer_archive_builder"]).exists()


def test_dave_context_is_the_canonical_router_and_has_safety_rules():
    content = (ROOT / "DAVE.md").read_text(encoding="utf-8")
    assert content.startswith("# Dave System Context")
    assert "## Question-to-file Routing" in content
    assert "## Source-of-Truth Hierarchy" in content
    assert "Nothing posts live without explicit owner approval" in content
    assert "http://127.0.0.1:5173/" in content
    assert "192.168." not in content
    assert "truly-dashboard" not in content


def test_historical_maps_point_to_dave_context():
    paths = [
        ROOT / "reports/dave/dave_system_map.md",
        ROOT / "reports/dave/dave_master_build_checklist.md",
        ROOT / "docs/SYSTEM_TASK_MAP.md",
    ]
    for path in paths:
        assert path.exists()
        content = path.read_text(encoding="utf-8")
        assert "DAVE.md" in content
