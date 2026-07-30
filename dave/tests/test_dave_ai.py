from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

import pytest

from trulyblue_os.dave_ai import AIModelRunner, AIWorkerBlocked, activate_prompt, ensure_ai_files, save_prompt_draft


class _Response:
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return json.dumps({"choices": [{"message": {"content": '{"ok": true, "value": "hello"}'}}]}).encode()


def _enable_ai(tmp_path):
    path = tmp_path / "data/dave_ai_config.json"
    config = json.loads(path.read_text())
    config["enabled"] = True
    path.write_text(json.dumps(config))


def test_ai_runner_records_model_prompt_and_rules_metadata(tmp_path):
    ensure_ai_files(tmp_path)
    _enable_ai(tmp_path)
    runner = AIModelRunner(tmp_path)
    assert runner.enabled is True
    with patch("trulyblue_os.dave_ai.urllib.request.urlopen", return_value=_Response()):
        result = runner.run_json("research", {"evidence": ["one"]})

    assert result["ok"] is True
    metadata = result["ai_metadata"]
    assert metadata["worker"] == "research"
    assert metadata["prompt_version"] == "v1"
    assert metadata["rules_version"] == "rules-v1"
    ledger = (tmp_path / "reports/ai_runs/latest/ai_run_ledger.jsonl").read_text()
    assert '"status": "complete"' in ledger


def test_required_ai_worker_blocks_without_route(tmp_path):
    ensure_ai_files(tmp_path)
    _enable_ai(tmp_path)
    config = json.loads((tmp_path / "data/dave_ai_config.json").read_text())
    config["workers"]["writer"]["base_url"] = ""
    (tmp_path / "data/dave_ai_config.json").write_text(json.dumps(config))

    with pytest.raises(AIWorkerBlocked, match="No model route"):
        AIModelRunner(tmp_path).run_json("writer", {"asset": "x"})

    ledger = (tmp_path / "reports/ai_runs/latest/ai_run_ledger.jsonl").read_text()
    assert '"status": "blocked"' in ledger


def test_prompt_draft_and_activation_are_versioned_and_worker_scoped(tmp_path):
    ensure_ai_files(tmp_path)
    saved = save_prompt_draft(tmp_path, "writer", "new writer rules", author="Tiaan")
    assert saved["version"] == "v2"
    assert saved["status"] == "draft"
    active = activate_prompt(tmp_path, "writer", "v2")
    assert active["version"] == "v2"
    assert AIModelRunner(tmp_path).prompt("writer") == ("new writer rules", "v2")
    assert AIModelRunner(tmp_path).prompt("research")[1] == "v1"
