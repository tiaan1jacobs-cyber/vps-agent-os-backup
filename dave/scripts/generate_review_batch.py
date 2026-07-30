from __future__ import annotations

import argparse
import json
from pathlib import Path

from trulyblue_os.assets import classify_asset
from trulyblue_os.drive_media import attach_local_media
from trulyblue_os.generator import make_review_pack


def _load_manifest(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate review-ready TrulyBlue post packs from a Drive manifest.")
    parser.add_argument("--manifest", default="data/drive_cache/fbi_trulyblue_manifest.json")
    parser.add_argument("--output", default="posts/review")
    parser.add_argument("--limit", type=int, default=3)
    parser.add_argument("--download-media", action="store_true", help="Download image files from Drive before preparing media.")
    parser.add_argument("--media-cache", default="data/media_cache", help="Local folder for downloaded Drive media copies.")
    args = parser.parse_args()

    manifest = _load_manifest(Path(args.manifest))
    output = Path(args.output)
    made = []
    for item in manifest:
        mime = item.get("mimeType", "")
        if not (mime.startswith("image/") or mime.startswith("video/")):
            continue
        asset = classify_asset(item)
        if args.download_media:
            asset = attach_local_media(asset, Path(args.media_cache))
        pack_id = f"TB-TRIAL-{len(made) + 1:03d}"
        made.append(make_review_pack(asset, output, post_id=pack_id))
        if len(made) >= args.limit:
            break

    print(json.dumps({"created": len(made), "post_ids": [pack["post_id"] for pack in made]}, indent=2))


if __name__ == "__main__":
    main()
