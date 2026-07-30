import json
import subprocess

from trulyblue_os.composio_drive import collect_composio_drive_briefing


def test_collect_composio_drive_briefing_reports_missing_cli(tmp_path):
    result = collect_composio_drive_briefing(composio_cli=str(tmp_path / "missing"), runner=lambda *a, **k: None)

    assert result["status"] == "blocked"
    assert result["asset_briefing_loaded"] is False
    assert "not found" in result["blocker"]


def test_collect_composio_drive_briefing_finds_and_downloads_latest_file(tmp_path):
    cli = tmp_path / "composio"
    cli.write_text("stub", encoding="utf-8")
    calls = []

    def fake_runner(command, *, capture_output, text, check, timeout=None):
        calls.append(command)
        if command[2] == "GOOGLEDRIVE_FIND_FILE":
            payload = json.loads(command[-1])
            if "trulyblue_content_asset_briefing" in payload["q"]:
                return subprocess.CompletedProcess(
                    command,
                    0,
                    stdout=json.dumps({"successful": True, "data": {"files": [{"id": "file-1", "name": "trulyblue_content_asset_briefing_2026-07-07.json", "modifiedTime": "2026-07-07T08:00:00Z", "webViewLink": "https://drive/file-1"}]}}),
                    stderr="",
                )
            return subprocess.CompletedProcess(command, 0, stdout=json.dumps({"successful": True, "data": {"files": []}}), stderr="")
        if command[2] == "GOOGLEDRIVE_DOWNLOAD_FILE":
            return subprocess.CompletedProcess(command, 0, stdout=json.dumps({"successful": True, "data": {"downloaded_file_content": "{\"source_asset_summary\":{\"total\":5}}"}}), stderr="")
        raise AssertionError(command)

    result = collect_composio_drive_briefing(composio_cli=str(cli), runner=fake_runner)

    assert result["status"] == "loaded"
    assert result["asset_briefing_loaded"] is True
    assert result["selected_file"]["name"].startswith("trulyblue_content_asset_briefing")
    assert "source_asset_summary" in result["content_preview"]
    assert [call[2] for call in calls] == ["GOOGLEDRIVE_FIND_FILE", "GOOGLEDRIVE_FIND_FILE", "GOOGLEDRIVE_DOWNLOAD_FILE"]


def test_collect_composio_drive_briefing_reports_unlinked_drive_error(tmp_path):
    cli = tmp_path / "composio"
    cli.write_text("stub", encoding="utf-8")

    def fake_runner(command, *, capture_output, text, check, timeout=None):
        return subprocess.CompletedProcess(command, 1, stdout="", stderr="Google Drive account not connected. Run composio link googledrive.")

    result = collect_composio_drive_briefing(composio_cli=str(cli), runner=fake_runner)

    assert result["status"] == "blocked"
    assert result["asset_briefing_loaded"] is False
    assert "googledrive" in result["blocker"].lower()
