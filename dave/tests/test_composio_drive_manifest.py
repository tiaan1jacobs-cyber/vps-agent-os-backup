import json
import subprocess

from trulyblue_os.composio_drive_manifest import FBI_FOLDER_ID, refresh_composio_drive_manifest


def test_composio_drive_manifest_recursively_scans_fbi_folder(tmp_path):
    calls = []

    def runner(command, **kwargs):
        calls.append(json.loads(command[-1]))
        payload = calls[-1]
        if "name = 'FBI Trulyblue'" in payload["q"]:
            data = {"files": [{"id": FBI_FOLDER_ID, "name": "FBI Trulyblue", "mimeType": "application/vnd.google-apps.folder"}]}
        elif f"'{FBI_FOLDER_ID}' in parents" in payload["q"]:
            data = {"files": [{"id": "video-1", "name": "Demo.mp4", "mimeType": "video/mp4"}]}
        else:
            data = {"files": []}
        return subprocess.CompletedProcess(command, 0, stdout=json.dumps({"successful": True, "data": data}), stderr="")

    result = refresh_composio_drive_manifest(tmp_path / "fbi.json", runner=runner)
    assert result["status"] == "complete"
    assert result["asset_count"] == 1
    assert json.loads((tmp_path / "fbi.json").read_text())[0]["id"] == "video-1"


def test_composio_drive_manifest_does_not_fabricate_when_children_missing(tmp_path):
    def runner(command, **kwargs):
        return subprocess.CompletedProcess(command, 0, stdout=json.dumps({"successful": True, "data": {"files": [{"id": FBI_FOLDER_ID, "name": "FBI Trulyblue", "mimeType": "application/vnd.google-apps.folder"}]}}), stderr="")

    result = refresh_composio_drive_manifest(tmp_path / "fbi.json", runner=runner)
    assert result["status"] == "blocked"
    assert "no child files" in result["blocker"]
