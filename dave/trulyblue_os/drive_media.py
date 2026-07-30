from __future__ import annotations

import io
from pathlib import Path
from typing import Any, Callable

from googleapiclient.http import MediaIoBaseDownload

from trulyblue_os.drive_scan import load_drive_service

EXTENSIONS_BY_MIME = {
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "image/gif": ".gif",
    "video/mp4": ".mp4",
    "video/quicktime": ".mov",
}

Downloader = Callable[[str, Path], Path]


def extension_for_mime(mime_type: str | None, fallback: str = ".bin") -> str:
    return EXTENSIONS_BY_MIME.get((mime_type or "").lower(), fallback)


def media_cache_path(asset: dict[str, Any], cache_dir: Path | str) -> Path:
    drive_id = asset.get("id")
    if not drive_id:
        raise ValueError("asset is missing Drive id")
    return Path(cache_dir) / f"{drive_id}{extension_for_mime(asset.get('mime_type'))}"


def download_drive_file(file_id: str, output_path: Path | str) -> Path:
    """Download a binary Drive file to a local path without modifying Drive."""
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    service = load_drive_service()
    request = service.files().get_media(fileId=file_id, supportsAllDrives=True)
    buffer = io.BytesIO()
    downloader = MediaIoBaseDownload(buffer, request)
    done = False
    while not done:
        _, done = downloader.next_chunk()
    output.write_bytes(buffer.getvalue())
    return output


def attach_local_media(
    asset: dict[str, Any],
    cache_dir: Path | str,
    *,
    downloader: Downloader | None = None,
) -> dict[str, Any]:
    """Download local media for image assets and return an enriched asset copy."""
    enriched = dict(asset)
    if enriched.get("media_kind") != "image":
        return enriched

    destination = media_cache_path(enriched, cache_dir)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if not destination.exists():
        (downloader or download_drive_file)(enriched["id"], destination)
    enriched["source_image_path"] = str(destination)
    return enriched
