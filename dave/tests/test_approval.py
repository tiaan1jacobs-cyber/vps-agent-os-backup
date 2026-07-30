import json

import pytest

from trulyblue_os.approval import approve_pack, dry_run_publish_payload, schedule_pack


def _write_pack(tmp_path, status="review", quality_passed=True):
    pack_dir = tmp_path / "TB-001"
    pack_dir.mkdir()
    payload = {
        "post_id": "TB-001",
        "status": status,
        "asset": {"drive_url": "https://drive.google.com/file/d/asset/view", "media_kind": "image"},
        "decision": {"content_format": "feed_post"},
        "post": {"caption": "Safe caption", "hashtags": ["#TrulyBlue"], "cta": "Shop now", "hook": "Hi", "alt_text": "Alt", "cover_text": "Cover"},
        "quality_report": {"passed": quality_passed, "issues": [] if quality_passed else ["bad"]},
    }
    (pack_dir / "post.json").write_text(json.dumps(payload), encoding="utf-8")
    return pack_dir


def test_approve_pack_only_allows_review_with_passing_quality(tmp_path):
    pack_dir = _write_pack(tmp_path)

    approved = approve_pack(pack_dir, approver="Tiaan")

    assert approved["status"] == "approved"
    assert approved["approved_by"] == "Tiaan"


def test_approve_pack_rejects_failed_quality(tmp_path):
    pack_dir = _write_pack(tmp_path, status="failed_quality", quality_passed=False)

    with pytest.raises(ValueError):
        approve_pack(pack_dir, approver="Tiaan")


def test_schedule_pack_requires_approval(tmp_path):
    pack_dir = _write_pack(tmp_path)

    with pytest.raises(ValueError):
        schedule_pack(pack_dir, scheduled_for="2026-07-02T12:30:00+02:00")

    approve_pack(pack_dir, approver="Tiaan")
    scheduled = schedule_pack(pack_dir, scheduled_for="2026-07-02T12:30:00+02:00")

    assert scheduled["status"] == "scheduled"
    assert scheduled["scheduled_for"] == "2026-07-02T12:30:00+02:00"


def test_dry_run_publish_never_posts_and_requires_scheduled(tmp_path):
    pack_dir = _write_pack(tmp_path)
    approve_pack(pack_dir, approver="Tiaan")
    schedule_pack(pack_dir, scheduled_for="2026-07-02T12:30:00+02:00")

    dry_run = dry_run_publish_payload(pack_dir)

    assert dry_run["mode"] == "dry_run"
    assert dry_run["would_publish"] is True
    assert dry_run["post_id"] == "TB-001"
    assert dry_run["caption"] == "Safe caption"
    assert dry_run["media_source"] == "https://drive.google.com/file/d/asset/view"
