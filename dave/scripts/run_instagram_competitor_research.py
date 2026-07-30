from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path
from typing import Any

from trulyblue_os.instagram_competitor_research import (
    DEFAULT_COMPETITOR_SEARCH_QUERIES,
    discover_instagram_handles_from_search_results,
    scrape_public_instagram_profiles,
    write_instagram_competitor_outputs,
)
from trulyblue_os.market_research import collect_market_research, fetch_bing_html

DRIVE_FOLDER_NAME = "01_BRAND_ANALYSIS"


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Dave Instagram competitor research via Instaloader")
    parser.add_argument("--handle", action="append", dest="handles", help="Instagram handle to scrape, without login")
    parser.add_argument("--discover", action="store_true", help="Discover likely competitor Instagram handles from search first")
    parser.add_argument("--max-posts", type=int, default=20)
    parser.add_argument("--delay", type=float, default=2.0)
    parser.add_argument("--output-dir", default="01_BRAND_ANALYSIS")
    parser.add_argument("--upload-drive", action="store_true", help="Upload/update outputs in Google Drive 01_BRAND_ANALYSIS via Composio")
    parser.add_argument("--no-upload-drive", action="store_true", help="Skip Drive upload even if --upload-drive is set")
    args = parser.parse_args()

    handles = [handle.strip().lstrip("@") for handle in (args.handles or []) if handle.strip()]
    discovered = []
    if args.discover:
        search_items = collect_market_research(DEFAULT_COMPETITOR_SEARCH_QUERIES, fetcher=fetch_bing_html, max_results_per_query=5)
        discovered = discover_instagram_handles_from_search_results(search_items, limit=12)
        for handle in discovered:
            if handle not in handles:
                handles.append(handle)

    if not handles:
        raise SystemExit("No Instagram handles found. Pass --handle @name or use --discover.")

    payload = scrape_public_instagram_profiles(handles, max_posts_per_profile=args.max_posts, delay_seconds=args.delay)
    payload["discovered_handles"] = discovered
    payload["market"] = "South Africa first, with global comparison accounts"
    payload["niche"] = "TrulyBlue / Truly Group eyewear, blue-light glasses, sunglasses, screen comfort, kids screen-time, lens care"
    written = write_instagram_competitor_outputs(payload, args.output_dir)
    print(f"competitor_feed={written['feed_path']}")
    print(f"research_output={written['analysis_path']}")

    if args.upload_drive and not args.no_upload_drive:
        upload_result = upload_outputs_to_drive([Path(written["feed_path"]), Path(written["analysis_path"])])
        print("drive_upload=" + json.dumps(upload_result, sort_keys=True))


def upload_outputs_to_drive(paths: list[Path]) -> dict[str, Any]:
    folder = _find_or_create_drive_folder(DRIVE_FOLDER_NAME)
    if not folder.get("id"):
        return {"status": "blocked", "blocker": folder.get("blocker", "Drive folder not available")}
    uploaded = []
    for path in paths:
        existing = _find_drive_file(path.name, folder["id"])
        if existing.get("id"):
            result = _composio_execute(
                "GOOGLEDRIVE_EDIT_FILE",
                {
                    "file_id": existing["id"],
                    "content": path.read_text(encoding="utf-8"),
                    "mime_type": "application/json" if path.suffix == ".json" else "text/markdown",
                },
            )
            uploaded.append({"file": path.name, "action": "updated", "successful": result.get("successful"), "id": existing["id"], "error": _short_error(result)})
        else:
            result = _composio_execute("GOOGLEDRIVE_UPLOAD_FILE", {"file_to_upload": str(path), "folder_to_upload_to": folder["id"]})
            uploaded.append({"file": path.name, "action": "uploaded", "successful": result.get("successful"), "error": _short_error(result)})
    return {"status": "complete", "folder": folder, "files": uploaded}


def _find_or_create_drive_folder(name: str) -> dict[str, Any]:
    found = _composio_execute("GOOGLEDRIVE_FIND_FOLDER", {"name_exact": name})
    folder = _first_drive_file(found)
    if folder.get("id"):
        return {"id": folder["id"], "name": folder.get("name", name), "created": False}
    created = _composio_execute("GOOGLEDRIVE_CREATE_FOLDER", {"name": name})
    folder = _first_drive_file(created)
    if folder.get("id"):
        return {"id": folder["id"], "name": folder.get("name", name), "created": True}
    return {"blocker": _short_error(created or found) or "Could not find or create Drive folder."}


def _find_drive_file(name: str, folder_id: str) -> dict[str, Any]:
    found = _composio_execute(
        "GOOGLEDRIVE_FIND_FILE",
        {
            "q": f"name = '{name}' and trashed = false",
            "folder_id": folder_id,
            "fields": "files(id,name,mimeType,modifiedTime,webViewLink)",
            "pageSize": 5,
        },
    )
    return _first_drive_file(found)


def _composio_execute(slug: str, data: dict[str, Any]) -> dict[str, Any]:
    result = subprocess.run(["composio", "execute", slug, "-d", json.dumps(data)], capture_output=True, text=True, check=False, timeout=180)
    if result.returncode != 0:
        return {"successful": False, "error": (result.stderr or result.stdout).strip()}
    try:
        payload = json.loads(result.stdout or "{}")
    except json.JSONDecodeError:
        return {"successful": False, "error": result.stdout[:1000]}
    if "successful" not in payload:
        payload["successful"] = not payload.get("error")
    return payload


def _first_drive_file(payload: dict[str, Any]) -> dict[str, Any]:
    for row in _deep_find_dicts(payload):
        if row.get("id") and row.get("name"):
            return row
    return {}


def _deep_find_dicts(value: Any) -> list[dict[str, Any]]:
    found = []
    if isinstance(value, dict):
        if value.get("id") and value.get("name"):
            found.append(value)
        for item in value.values():
            if isinstance(item, (dict, list)):
                found.extend(_deep_find_dicts(item))
    elif isinstance(value, list):
        for item in value:
            if isinstance(item, (dict, list)):
                found.extend(_deep_find_dicts(item))
    return found


def _short_error(payload: dict[str, Any]) -> str:
    return str(payload.get("error") or payload.get("message") or "")[:500]


if __name__ == "__main__":
    main()
