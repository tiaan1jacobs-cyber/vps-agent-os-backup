"""Read-only recursive FBI Trulyblue Drive scan through Composio."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

from trulyblue_os.runtime_paths import composio_executable
from typing import Any, Callable

DEFAULT_COMPOSIO_CLI = composio_executable()
FBI_FOLDER_ID = "1nMFco9orZxYrRJ-pwJluZUVUnnP4ror4"
FBI_FOLDER_NAME = "FBI Trulyblue"
Runner = Callable[..., subprocess.CompletedProcess[str]]


def refresh_composio_drive_manifest(
    output_path: Path | str,
    *,
    composio_cli: str = DEFAULT_COMPOSIO_CLI,
    runner: Runner | None = None,
    max_items: int = 5000,
) -> dict[str, Any]:
    runner = runner or subprocess.run
    if not Path(composio_cli).exists():
        return _result("blocked", output_path, blocker=f"Composio CLI not found at {composio_cli}.")
    root = _execute("GOOGLEDRIVE_FIND_FILE", composio_cli, {"q": f"name = '{FBI_FOLDER_NAME}' and trashed = false", "fields": "files(id,name,mimeType,modifiedTime,size,webViewLink,parents)", "spaces": "drive", "corpora": "allDrives", "pageSize": 50, "supportsAllDrives": True, "includeItemsFromAllDrives": True}, runner)
    roots = _files(root)
    folder = next((item for item in roots if str(item.get("id")) == FBI_FOLDER_ID), None)
    if not folder:
        return _result("blocked", output_path, blocker="Composio could not resolve the FBI Trulyblue folder through the connected Drive account.")

    manifest: list[dict[str, Any]] = []
    queue = [(FBI_FOLDER_ID, FBI_FOLDER_NAME)]
    while queue and len(manifest) < max_items:
        parent_id, parent_path = queue.pop(0)
        file_response = _execute("GOOGLEDRIVE_FIND_FILE", composio_cli, {"q": f"'{parent_id}' in parents and trashed = false", "fields": "files(id,name,mimeType,modifiedTime,size,webViewLink,parents)", "spaces": "drive", "corpora": "allDrives", "pageSize": 1000, "supportsAllDrives": True, "includeItemsFromAllDrives": True}, runner)
        folder_response = {"successful": True, "data": {"files": []}}
        if not _files(file_response):
            folder_response = _execute("GOOGLEDRIVE_FIND_FOLDER", composio_cli, {"parent_folder_id": parent_id}, runner)
        if not folder_response.get("successful") or not file_response.get("successful"):
            return _result("blocked", output_path, blocker=str(folder_response.get("error") or file_response.get("error") or "Composio Drive child scan failed")[:800])
        children = [*(_files(folder_response)), *(_files(file_response))]
        unique_children = {}
        for item in children:
            if str(item.get("id")) != parent_id:
                unique_children[str(item.get("id"))] = item
        children = list(unique_children.values())
        for item in children:
            item = {**item, "path": f"{parent_path}/{item.get('name', '')}"}
            manifest.append(item)
            if item.get("mimeType") == "application/vnd.google-apps.folder":
                queue.append((str(item["id"]), str(item["path"])))
            if len(manifest) >= max_items:
                break

    if not manifest:
        return _result("blocked", output_path, blocker="Composio resolved the FBI Trulyblue folder but returned no child files. Dave kept the cached FBI manifest and did not switch to the old local library.", folder=folder)
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return _result("complete", output_path, folder=folder, asset_count=len(manifest), manifest_path=str(path))


def _execute(slug: str, cli: str, payload: dict[str, Any], runner: Runner) -> dict[str, Any]:
    command = [cli, "execute", slug, "--account", "Truly Group", "-d", json.dumps(payload)]
    try:
        result = runner(command, capture_output=True, text=True, check=False, timeout=120)
    except Exception as exc:
        return {"successful": False, "error": str(exc)}
    if result.returncode != 0:
        return {"successful": False, "error": (result.stderr or result.stdout or "Composio Drive command failed").strip()}
    try:
        value = json.loads(result.stdout or "{}")
    except json.JSONDecodeError:
        return {"successful": False, "error": "Composio Drive returned non-JSON output."}
    value.setdefault("successful", not value.get("error"))
    return value


def _files(payload: dict[str, Any]) -> list[dict[str, Any]]:
    data = payload.get("data", payload)
    return list(data.get("files", [])) if isinstance(data, dict) and isinstance(data.get("files"), list) else []


def _result(status: str, output_path: Path | str, *, blocker: str = "", **extra: Any) -> dict[str, Any]:
    result = {"status": status, "source": "composio_google_drive", "folder_id": FBI_FOLDER_ID, "folder_name": FBI_FOLDER_NAME, "manifest_path": str(output_path), "blocker": blocker, **extra}
    report = Path(output_path).with_suffix(".status.json")
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result
