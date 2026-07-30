import json
import subprocess
from datetime import datetime, timezone

from trulyblue_os.composio_social import collect_composio_social_research, social_findings_to_market_items


def test_collect_composio_social_research_reads_instagram_media(tmp_path):
    cli = tmp_path / "composio"
    cli.write_text("stub", encoding="utf-8")
    calls = []

    def fake_runner(command, *, capture_output, text, check, timeout=None):
        calls.append(command)
        if command[2] == "INSTAGRAM_GET_USER_INFO":
            return subprocess.CompletedProcess(command, 0, stdout=json.dumps({"successful": True, "data": {"id": "ig-account", "username": "truly_group_south_africa", "media_count": 10, "followers_count": 100}}), stderr="")
        if command[2] == "INSTAGRAM_GET_IG_MEDIA_INSIGHTS":
            return subprocess.CompletedProcess(
                command,
                0,
                stdout=json.dumps({"successful": True, "data": {"data": [{"name": "views", "values": [{"value": 321}]}, {"name": "reach", "values": [{"value": 123}]}]}}),
                stderr="",
            )
        assert command[2] == "INSTAGRAM_GET_IG_USER_MEDIA"
        return subprocess.CompletedProcess(
            command,
            0,
            stdout=json.dumps(
                {
                    "successful": True,
                    "data": {
                        "data": [
                            {
                                "id": "ig-1",
                                "caption": "Screen-heavy day? Try a softer routine.",
                                "media_type": "IMAGE",
                                "media_product_type": "FEED",
                                "permalink": "https://instagram.com/p/ig-1",
                                "timestamp": "2026-07-07T07:30:00+0000",
                                "username": "trulyblue",
                                "like_count": 12,
                                "comments_count": 2,
                            }
                        ]
                    },
                }
            ),
            stderr="",
        )

    social = collect_composio_social_research(
        composio_cli=str(cli),
        instagram_user_ids=["me"],
        runner=fake_runner,
        now=datetime(2026, 7, 7, tzinfo=timezone.utc),
    )

    assert social["instagram"]["connected"] is True
    assert social["instagram"]["items"][0]["caption"].startswith("Screen-heavy day")
    assert calls[0][:3] == [str(cli), "execute", "INSTAGRAM_GET_USER_INFO"]
    assert calls[1][:3] == [str(cli), "execute", "INSTAGRAM_GET_IG_USER_MEDIA"]
    assert social["instagram"]["items"][0]["window"] == "last_24h"
    assert social["mode"] == "research_only_no_posting"
    assert social["instagram"]["items"][0]["insights"]["views"] == 321


def test_collect_composio_social_research_runs_twitter_queries_with_valid_schema(tmp_path):
    cli = tmp_path / "composio"
    cli.write_text("stub", encoding="utf-8")
    seen_payloads = []

    def fake_runner(command, *, capture_output, text, check, timeout=None):
        seen_payloads.append(json.loads(command[-1]))
        if command[2] == "INSTAGRAM_GET_IG_USER_MEDIA":
            return subprocess.CompletedProcess(command, 0, stdout=json.dumps({"successful": True, "data": {"data": []}}), stderr="")
        return subprocess.CompletedProcess(
            command,
            0,
            stdout=json.dumps({"successful": True, "data": {"data": [{"id": "tw-1", "text": "Blue light glasses hook", "author_id": "42", "created_at": "2026-07-07T08:00:00Z"}]}}),
            stderr="",
        )

    social = collect_composio_social_research(
        composio_cli=str(cli),
        runner=fake_runner,
        twitter_queries=["blue light glasses -is:retweet"],
        now=datetime(2026, 7, 7, tzinfo=timezone.utc),
    )

    twitter_payload = seen_payloads[-1]
    assert "user_fields" not in twitter_payload
    assert twitter_payload["tweet_fields"] == ["created_at", "public_metrics", "author_id"]
    assert social["twitter"]["status"] == "connected"
    assert social["twitter"]["items"][0]["text"] == "Blue light glasses hook"


def test_collect_composio_social_research_falls_back_to_latest_instagram_media(tmp_path):
    cli = tmp_path / "composio"
    cli.write_text("stub", encoding="utf-8")
    calls = []

    def fake_runner(command, *, capture_output, text, check, timeout=None):
        calls.append(command)
        payload = json.loads(command[-1])
        if command[2] == "INSTAGRAM_GET_USER_INFO":
            return subprocess.CompletedProcess(command, 0, stdout=json.dumps({"successful": True, "data": {"id": "ig-account", "username": "truly_group_south_africa"}}), stderr="")
        if "since" in payload:
            return subprocess.CompletedProcess(command, 0, stdout=json.dumps({"successful": True, "data": {"data": []}}), stderr="")
        return subprocess.CompletedProcess(
            command,
            0,
            stdout=json.dumps({"successful": True, "data": {"data": [{"id": "old-ig", "caption": "Latest available post", "media_type": "IMAGE", "timestamp": "2026-05-08T05:22:56+0000"}]}}),
            stderr="",
        )

    social = collect_composio_social_research(composio_cli=str(cli), runner=fake_runner, now=datetime(2026, 7, 7, tzinfo=timezone.utc))

    assert len(calls) == 4
    assert calls[-1][2] == "INSTAGRAM_GET_IG_MEDIA_INSIGHTS"
    assert social["instagram"]["items"][0]["window"] == "latest_available"


def test_social_findings_to_market_items_turns_instagram_into_research_source():
    items = social_findings_to_market_items(
        {
            "instagram": {
                "items": [
                    {
                        "caption": "Late-night laptop again? Blue-light routine reel.",
                        "media_type": "VIDEO",
                        "media_product_type": "REELS",
                        "permalink": "https://instagram.com/p/reel",
                        "timestamp": "2026-07-07T08:00:00+0000",
                        "username": "trulyblue",
                        "like_count": 20,
                        "comments_count": 4,
                    }
                ]
            },
            "twitter": {"items": []},
        }
    )

    assert items == [
        {
            "query": "composio_instagram_recent_media",
            "title": "Instagram VIDEO from trulyblue",
            "url": "https://instagram.com/p/reel",
            "snippet": "Late-night laptop again? Blue-light routine reel. Posted 2026-07-07T08:00:00+0000 likes=20 comments=4",
        }
    ]


def test_collect_composio_social_research_reports_missing_cli(tmp_path):
    social = collect_composio_social_research(composio_cli=str(tmp_path / "missing"), runner=lambda *a, **k: None)

    assert social["instagram"]["status"] == "blocked"
    assert "not found" in social["instagram"]["blocker"]
