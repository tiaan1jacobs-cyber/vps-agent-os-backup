"""Tests for the Dave analytics collector.

The collector closes the self-learning loop:
  Composio Instagram media + insights  ->  analytics.json  ->  learning worker

This is the bridge between 'Dave posted something' and 'Dave learns from how it performed'.
"""
from __future__ import annotations

import json
from pathlib import Path

from trulyblue_os.dave_analytics_collector import (
    collect_analytics_to_file,
    normalise_instagram_to_analytics,
)


# -- Fixtures -----------------------------------------------------------------

COMPOSIO_RESPONSE = {
    "mode": "research_only_no_posting",
    "instagram": {
        "connected": True,
        "status": "connected",
        "items": [
            {
                "id": "ig-001",
                "source_account": "me",
                "username": "trulyblue",
                "caption": "POV: you stopped squinting the day you got MidSide. #TrulyBlue #Eyewear",
                "media_type": "IMAGE",
                "media_product_type": "FEED",
                "permalink": "https://instagram.com/p/abc123",
                "timestamp": "2026-07-08T18:30:00+00:00",
                "like_count": 42,
                "comments_count": 7,
                "window": "last_24h",
                "insights": {
                    "reach": 1200,
                    "saved": 15,
                    "shares": 3,
                    "total_interactions": 52,
                },
            },
            {
                "id": "ig-002",
                "source_account": "me",
                "username": "trulyblue",
                "caption": "Golden hour looks better through Nebula. From morning drives to golden hour. #TrulyBlue",
                "media_type": "VIDEO",
                "media_product_type": "REELS",
                "permalink": "https://instagram.com/p/def456",
                "timestamp": "2026-07-09T12:15:00+00:00",
                "like_count": 88,
                "comments_count": 12,
                "insights": {
                    "reach": 3500,
                    "saved": 44,
                    "shares": 9,
                    "total_interactions": 109,
                },
            },
        ],
    },
    "twitter": {"connected": False, "status": "not_linked", "items": []},
    "checked_at": "2026-07-10T00:00:00+00:00",
}


COMPOSIO_BLOCKED = {
    "mode": "research_only_no_posting",
    "instagram": {"connected": False, "status": "blocked", "items": [], "blocker": "No connected Instagram account found."},
    "twitter": {"connected": False, "status": "not_linked", "items": []},
    "checked_at": "2026-07-10T00:00:00+00:00",
}


# -- Tests: normalisation -----------------------------------------------------

def test_normalise_instagram_to_analytics_extracts_engagement_and_schema_fields():
    items = COMPOSIO_RESPONSE["instagram"]["items"]
    analytics = normalise_instagram_to_analytics(items)

    assert len(analytics) == 2

    first = analytics[0]
    # Learning worker expects these fields:
    assert first["post_id"] == "ig-001"
    assert first["posted_at"] == "2026-07-08T18:30:00+00:00"
    assert first["engagement_rate"] > 0
    assert first["saves"] == 15
    assert first["post_type"] == "feed_post"  # IMAGE/FEED -> feed_post
    assert first["permalink"] == "https://instagram.com/p/abc123"
    assert first["source"] == "composio_instagram"
    # Angle/hook inferred from caption text
    assert first["content_angle"] != ""
    assert first["hook_family"] != ""

    # Second item is a reel
    assert analytics[1]["post_type"] == "reel"
    assert analytics[1]["engagement_rate"] > 0


def test_normalise_engagement_rate_uses_reach_as_denominator():
    items = COMPOSIO_RESPONSE["instagram"]["items"]
    analytics = normalise_instagram_to_analytics(items)

    first = analytics[0]
    # engagement_rate = (likes + comments + saves + shares) / max(1, reach)
    expected = (42 + 7 + 15 + 3) / 1200
    assert abs(first["engagement_rate"] - expected) < 0.001


def test_normalise_handles_missing_insights_gracefully():
    items = [
        {
            "id": "ig-003",
            "caption": "Simple post",
            "media_type": "IMAGE",
            "media_product_type": "FEED",
            "timestamp": "2026-07-09T10:00:00+00:00",
            "like_count": 10,
            "comments_count": 2,
            "permalink": "",
            "insights": {},
        }
    ]
    analytics = normalise_instagram_to_analytics(items)
    assert len(analytics) == 1
    # No reach -> denominator is 1, so rate = raw interactions
    assert analytics[0]["engagement_rate"] == 12
    assert analytics[0]["saves"] == 0


# -- Tests: file writing ------------------------------------------------------

def test_collect_analytics_to_file_writes_json_and_markdown(tmp_path):
    output_dir = tmp_path / "reports" / "analytics" / "latest"
    result = collect_analytics_to_file(
        social=COMPOSIO_RESPONSE,
        output_dir=output_dir,
    )

    assert result["status"] == "complete"
    assert result["analytics_count"] == 2
    assert result["source"] == "composio_instagram"

    json_path = output_dir / "analytics.json"
    assert json_path.exists()
    analytics = json.loads(json_path.read_text(encoding="utf-8"))
    assert len(analytics) == 2
    assert analytics[0]["post_id"] == "ig-001"

    md_path = output_dir / "analytics.md"
    assert md_path.exists()
    assert "Analytics" in md_path.read_text(encoding="utf-8")


def test_collect_analytics_reports_blocker_honestly_when_not_connected(tmp_path):
    output_dir = tmp_path / "reports" / "analytics" / "latest"
    result = collect_analytics_to_file(
        social=COMPOSIO_BLOCKED,
        output_dir=output_dir,
    )

    assert result["status"] == "blocked"
    assert result["analytics_count"] == 0
    assert "Instagram" in result["blocker"] or "instagram" in result["blocker"].lower()
    # Should still write an empty analytics file so learning worker gets [] gracefully
    json_path = output_dir / "analytics.json"
    assert json_path.exists()
    assert json.loads(json_path.read_text(encoding="utf-8")) == []


# -- Tests: angle/hook inference from caption --------------------------------

def test_angle_inferred_from_caption_keywords():
    items = [
        {
            "id": "ig-glare",
            "caption": "Glare ruins the view. Not anymore. #TrulyBlue #GlareFree",
            "media_type": "IMAGE",
            "media_product_type": "FEED",
            "timestamp": "2026-07-09T10:00:00+00:00",
            "like_count": 5,
            "comments_count": 1,
            "insights": {},
        }
    ]
    analytics = normalise_instagram_to_analytics(items)
    assert analytics[0]["content_angle"] == "outdoor_glare"


def test_hook_inferred_from_caption_style():
    items = [
        {
            "id": "ig-pov",
            "caption": "POV: you stopped squinting.",
            "media_type": "IMAGE",
            "media_product_type": "FEED",
            "timestamp": "2026-07-09T10:00:00+00:00",
            "like_count": 5,
            "comments_count": 1,
            "insights": {},
        }
    ]
    analytics = normalise_instagram_to_analytics(items)
    assert analytics[0]["hook_family"] == "pov"
