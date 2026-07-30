from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from trulyblue_os.ai_writer import fallback_post
from trulyblue_os.content_analyser import analyse_asset
from trulyblue_os.media_prep import prepare_image_assets
from trulyblue_os.quality import check_post_quality


def _write_text(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")


def make_review_pack(asset: dict[str, Any], output_root: Path | str, post_id: str | None = None) -> dict[str, Any]:
    """Turn one asset into a local review pack ready for human approval."""
    root = Path(output_root)
    post_id = post_id or datetime.now(timezone.utc).strftime("TB-%Y%m%d-%H%M%S")
    pack_dir = root / post_id
    pack_dir.mkdir(parents=True, exist_ok=True)

    decision = analyse_asset(asset)
    post = fallback_post(asset, decision)
    quality_report = check_post_quality(post, decision["content_format"])
    status = "review" if quality_report["passed"] else "failed_quality"
    media = {"status": "not_prepared", "reason": "no local source image provided"}
    source_image_path = asset.get("source_image_path")
    if asset.get("media_kind") == "image" and source_image_path:
        media = prepare_image_assets(source_image_path, pack_dir / "media", post.get("cover_text", ""))

    payload = {
        "post_id": post_id,
        "status": status,
        "asset": asset,
        "decision": decision,
        "post": post,
        "media": media,
        "quality_report": quality_report,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    _write_text(pack_dir / "post.json", json.dumps(payload, indent=2, sort_keys=True))
    _write_text(pack_dir / "caption.txt", post["caption"])
    _write_text(pack_dir / "hashtags.txt", " ".join(post["hashtags"]))
    _write_text(pack_dir / "asset_link.txt", str(asset.get("drive_url", asset.get("webViewLink", ""))))
    _write_text(pack_dir / "reasoning.txt", decision["reasoning"])
    _write_text(pack_dir / "quality_report.json", json.dumps(quality_report, indent=2, sort_keys=True))

    return payload
