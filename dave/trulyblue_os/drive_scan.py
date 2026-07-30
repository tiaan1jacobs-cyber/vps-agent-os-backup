from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

GOOGLE_TOKEN_PATH = Path.home() / ".hermes" / "google_token.json"
DRIVE_FIELDS = "nextPageToken, files(id, name, mimeType, modifiedTime, size, webViewLink, parents)"
FOLDER_MIME = "application/vnd.google-apps.folder"


def load_drive_service(token_path: Path = GOOGLE_TOKEN_PATH):
    creds = Credentials.from_authorized_user_file(str(token_path))
    return build("drive", "v3", credentials=creds, cache_discovery=False)


def list_children(service: Any, folder_id: str) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    page_token = None
    while True:
        response = (
            service.files()
            .list(
                q=f"'{folder_id}' in parents and trashed=false",
                fields=DRIVE_FIELDS,
                pageSize=1000,
                pageToken=page_token,
                supportsAllDrives=True,
                includeItemsFromAllDrives=True,
            )
            .execute()
        )
        items.extend(response.get("files", []))
        page_token = response.get("nextPageToken")
        if not page_token:
            return items


def scan_folder(service: Any, folder_id: str, folder_name: str, *, max_items: int = 5000) -> list[dict[str, Any]]:
    """Recursively scan Drive folder metadata without downloading file contents."""
    manifest: list[dict[str, Any]] = []
    queue: list[tuple[str, str]] = [(folder_id, folder_name)]

    while queue:
        current_id, current_path = queue.pop(0)
        for item in list_children(service, current_id):
            item_path = f"{current_path}/{item['name']}"
            item["path"] = item_path
            manifest.append(item)
            if item.get("mimeType") == FOLDER_MIME:
                queue.append((item["id"], item_path))
            if len(manifest) >= max_items:
                return manifest
    return manifest


def save_manifest(path: Path, manifest: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")


def load_manifest(path: Path) -> list[dict[str, Any]]:
    return json.loads(path.read_text(encoding="utf-8"))
