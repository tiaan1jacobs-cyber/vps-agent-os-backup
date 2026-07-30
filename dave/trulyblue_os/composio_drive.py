from __future__ import annotations

import json
import subprocess
from pathlib import Path

from trulyblue_os.runtime_paths import composio_executable
from typing import Any, Callable

DEFAULT_COMPOSIO_CLI = composio_executable()
BRIEFING_NAMES = ["trulyblue_content_asset_briefing", "content_inventory"]

Runner = Callable[..., subprocess.CompletedProcess[str]]


def collect_composio_drive_briefing(
    *,
    composio_cli: str = DEFAULT_COMPOSIO_CLI,
    runner: Runner | None = None,
    manifest_path: Path | str | None = None,
) -> dict[str, Any]:
    """Find the latest TrulyBlue briefing/inventory through Composio Google Drive.

    Read-only. Does not edit or delete Drive files. If Drive is not linked, returns a
    clear blocker for Dave OS instead of pretending the briefing was loaded.
    """
    runner = runner or subprocess.run
    manifest = Path(manifest_path) if manifest_path is not None else Path.cwd() / "data" / "drive_cache" / "fbi_trulyblue_composio_manifest.json"
    if not Path(composio_cli).exists():
        return _blocked(f"Composio CLI not found at {composio_cli}.")

    errors: list[str] = []
    candidates: list[dict[str, Any]] = []
    for name in BRIEFING_NAMES:
        query = f"name contains '{name}' and trashed = false"
        result = _execute_json(
            composio_cli,
            "GOOGLEDRIVE_FIND_FILE",
            {
                "q": query,
                "fields": "files(id,name,mimeType,modifiedTime,webViewLink,size)",
                "spaces": "drive",
                "corpora": "allDrives",
                "pageSize": 10,
                "supportsAllDrives": True,
                "includeItemsFromAllDrives": True,
            },
            runner=runner,
        )
        if result.get("successful"):
            candidates.extend(_normalise_drive_files(result))
        else:
            errors.append(str(result.get("error") or result)[:500])
    candidates = _dedupe_files(candidates)
    if not candidates:
        if errors:
            return _blocked("; ".join(errors)[:800], connected=False)
        manifest_briefing = _load_manifest_briefing(manifest)
        if manifest_briefing:
            return manifest_briefing
        return {"connected": True, "status": "not_found", "asset_briefing_loaded": False, "candidates": [], "blocker": "Google Drive is connected, but no TrulyBlue asset briefing/content inventory file was found."}

    latest = sorted(candidates, key=lambda item: str(item.get("modifiedTime", "")), reverse=True)[0]
    downloaded = _download_drive_file(composio_cli, latest, runner=runner)
    if not downloaded.get("content"):
        manifest_briefing = _load_manifest_briefing(manifest)
        if manifest_briefing:
            manifest_briefing["optional_briefing_file"] = latest
            return manifest_briefing
    return {
        "connected": True,
        "status": "loaded" if downloaded.get("content") else "found",
        "asset_briefing_loaded": bool(downloaded.get("content")),
        "selected_file": latest,
        "candidates": candidates[:10],
        "content_preview": str(downloaded.get("content", ""))[:2500],
        "blocker": downloaded.get("blocker", "") if not downloaded.get("content") else "",
    }


def _download_drive_file(composio_cli: str, file_info: dict[str, Any], *, runner: Runner) -> dict[str, str]:
    file_id = str(file_info.get("id") or "")
    if not file_id:
        return {"content": "", "blocker": "Drive file has no id."}
    result = _execute_json(composio_cli, "GOOGLEDRIVE_DOWNLOAD_FILE", {"fileId": file_id, "mime_type": "text/plain"}, runner=runner)
    if not result.get("successful"):
        return {"content": "", "blocker": str(result.get("error") or result)[:800]}
    content = _extract_download_text(result)
    return {"content": content, "blocker": "" if content else "Drive download succeeded, but no inline text content was returned."}


def _load_manifest_briefing(path: Path) -> dict[str, Any]:
    """Use the last verified FBI inventory when no optional prose brief exists."""
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    if not isinstance(payload, list) or not payload:
        return {}
    assets = [item for item in payload if isinstance(item, dict) and item.get("id") and item.get("name")]
    if not assets:
        return {}
    preview = {
        "source": "authoritative_fbi_trulyblue_inventory",
        "folder_id": "1nMFco9orZxYrRJ-pwJluZUVUnnP4ror4",
        "asset_count": len(assets),
        "sample_assets": [
            {"id": item.get("id"), "name": item.get("name"), "mimeType": item.get("mimeType", "")}
            for item in assets[:25]
        ],
    }
    return {
        "connected": True,
        "status": "loaded",
        "source": "cached_fbi_manifest",
        "asset_briefing_loaded": True,
        "selected_file": {
            "id": preview["folder_id"],
            "name": "FBI Trulyblue authoritative inventory manifest",
        },
        "candidates": [],
        "asset_count": len(assets),
        "content_preview": json.dumps(preview, ensure_ascii=False),
        "blocker": "",
    }


def _execute_json(composio_cli: str, slug: str, payload: dict[str, Any], *, runner: Runner) -> dict[str, Any]:
    try:
        result = runner([composio_cli, "execute", slug, "-d", json.dumps(payload)], capture_output=True, text=True, check=False, timeout=120)
    except TypeError:
        result = runner([composio_cli, "execute", slug, "-d", json.dumps(payload)], capture_output=True, text=True, check=False)
    except Exception as exc:
        return {"successful": False, "error": str(exc)}
    if result.returncode != 0:
        return {"successful": False, "error": (result.stderr or result.stdout or "Composio command failed.").strip()}
    try:
        parsed = json.loads(result.stdout or "{}")
    except json.JSONDecodeError:
        return {"successful": False, "error": (result.stdout or result.stderr or "Composio returned non-JSON output.").strip()}
    if "successful" not in parsed:
        parsed["successful"] = not parsed.get("error")
    return parsed


def _normalise_drive_files(payload: dict[str, Any]) -> list[dict[str, Any]]:
    files = []
    for row in _deep_find_lists(payload):
        if not isinstance(row, dict) or not row.get("id") or not row.get("name"):
            continue
        files.append({key: row.get(key, "") for key in ("id", "name", "mimeType", "modifiedTime", "webViewLink", "size")})
    return files


def _extract_download_text(payload: dict[str, Any]) -> str:
    candidates = []
    def walk(value: Any) -> None:
        if isinstance(value, dict):
            for key, item in value.items():
                if key in {"content", "text", "file_content", "downloaded_file_content"} and isinstance(item, str):
                    candidates.append(item)
                elif isinstance(item, (dict, list)):
                    walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)
    walk(payload)
    return max(candidates, key=len, default="")


def _deep_find_lists(value: Any) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    if isinstance(value, list):
        if all(isinstance(item, dict) for item in value):
            found.extend(value)
        for item in value:
            found.extend(_deep_find_lists(item))
    elif isinstance(value, dict):
        for key, item in value.items():
            if key in {"files", "data", "items", "results"}:
                found.extend(_deep_find_lists(item))
            elif isinstance(item, (dict, list)):
                found.extend(_deep_find_lists(item))
    return found


def _dedupe_files(files: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[str] = set()
    unique = []
    for item in files:
        file_id = str(item.get("id", ""))
        if file_id and file_id not in seen:
            seen.add(file_id)
            unique.append(item)
    return unique


def _blocked(blocker: str, *, connected: bool = False) -> dict[str, Any]:
    return {"connected": connected, "status": "blocked", "asset_briefing_loaded": False, "candidates": [], "blocker": blocker}
