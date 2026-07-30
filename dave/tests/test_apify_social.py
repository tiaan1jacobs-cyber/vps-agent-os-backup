import json
import os
import re
from datetime import datetime
from pathlib import Path

import pytest

from trulyblue_os.apify_social import (
    APIFY_MONTHLY_RESULT_CAP,
    APIFY_TRACKING_FILE,
    DEFAULT_PROFILES_GLOBAL,
    DEFAULT_PROFILES_SOUTH_AFRICA,
    REDACTED_TOKEN,
    _load_tracking,
    apify_findings_to_market_items,
    budget_status,
    call_apify_actor,
    collect_apify_social_research,
    redact_in_text,
    redact_token,
    resolve_apify_token,
)


FAKE_TOKEN = "apify_api_TEST-REDACTED-1234567890abcdef"  # never logged; tests use a clearly-fake value


@pytest.fixture
def hermetic_home(tmp_path, monkeypatch):
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    monkeypatch.setenv("HOME", str(fake_home))
    monkeypatch.setattr("trulyblue_os.apify_social.APIFY_TRACKING_DIR", fake_home / ".dave")
    monkeypatch.setattr("trulyblue_os.apify_social.APIFY_TRACKING_FILE", fake_home / ".dave" / "apify_usage.json")
    return fake_home


@pytest.fixture
def clean_tracking(hermetic_home, monkeypatch):
    return hermetic_home / ".dave" / "apify_usage.json"


def test_redact_token_returns_redacted_placeholder():
    assert redact_token(FAKE_TOKEN) == REDACTED_TOKEN
    assert redact_token("") == ""
    assert redact_token(None) == ""


def test_redact_in_text_strips_token_substring_from_text():
    blob = f"Authorization Bearer {FAKE_TOKEN} failed at url"
    scrubbed = redact_in_text(blob, tokens=[FAKE_TOKEN])
    assert FAKE_TOKEN not in scrubbed
    assert REDACTED_TOKEN in scrubbed


def test_resolve_apify_token_returns_none_when_missing(hermetic_home, monkeypatch):
    monkeypatch.delenv("APIFY_TOKEN", raising=False)
    monkeypatch.delenv("APIFY_API_KEY", raising=False)
    # The real ~/.dave/apify_token is now blocked by the hermetic HOME
    assert resolve_apify_token() is None


def test_resolve_apify_token_returns_token_from_env(hermetic_home, monkeypatch):
    monkeypatch.setenv("APIFY_TOKEN", FAKE_TOKEN)
    assert resolve_apify_token() == FAKE_TOKEN


def test_resolve_apify_token_ignores_redacted_placeholder(hermetic_home, monkeypatch):
    monkeypatch.setenv("APIFY_TOKEN", "[REDACTED]")
    assert resolve_apify_token() is None


def test_budget_status_initial_state_is_zero(clean_tracking):
    status = budget_status()
    assert status["results_used"] == 0
    assert status["monthly_cap"] == APIFY_MONTHLY_RESULT_CAP
    assert status["cap_reached"] is False


def test_collect_apify_social_research_skips_when_token_missing(clean_tracking, monkeypatch):
    monkeypatch.delenv("APIFY_TOKEN", raising=False)
    monkeypatch.delenv("APIFY_API_KEY", raising=False)
    status = collect_apify_social_research()
    assert status["token_present"] is False
    assert "token missing" in status["blocker"].lower()


def test_collect_apify_social_research_skips_when_monthly_cap_reached(clean_tracking, monkeypatch):
    monkeypatch.setenv("APIFY_TOKEN", FAKE_TOKEN)
    # pre-fill the tracking file to simulate full month
    clean_tracking.parent.mkdir(parents=True, exist_ok=True)
    clean_tracking.write_text(
        json.dumps({"month": datetime.now().strftime("%Y-%m"),
                    "results_used": APIFY_MONTHLY_RESULT_CAP,
                    "runs": 99, "last_run_at": "2026-01-01T00:00:00+00:00"}),
        encoding="utf-8",
    )
    status = collect_apify_social_research()
    assert status["token_present"] is True
    assert "cap" in status["blocker"].lower()
    assert status["results_used_before"] == APIFY_MONTHLY_RESULT_CAP
    assert status["items"] == []


def test_collect_apify_social_research_normalizes_apify_items(clean_tracking, monkeypatch):
    monkeypatch.setenv("APIFY_TOKEN", FAKE_TOKEN)

    def fake_transport(_url, _payload, _token, _timeout):
        return [
            {
                "ownerUsername": "warbyparker",
                "caption": "POV: you found the perfect frame. #WarbyParker #Eyewear",
                "likesCount": 1234,
                "commentsCount": 56,
                "videoViewCount": 7890,
                "timestamp": "2026-07-01T12:00:00Z",
                "url": "https://www.instagram.com/p/abc123/",
                "hashtags": ["#WarbyParker", "#Eyewear"],
                "type": "Video",
            }
        ]

    status = collect_apify_social_research(transport=fake_transport)
    assert status["token_present"] is True
    assert status["items"], status
    item = status["items"][0]
    assert item["profile"] == "warbyparker"
    assert item["likes"] == 1234
    assert item["comments"] == 56
    assert item["views"] == 7890
    assert item["engagement"] == 1234 + 56
    assert "#WarbyParker" in item["hashtags"]
    by_profile = {entry["profile"]: entry for entry in status["profile_status"]}
    assert by_profile["warbyparker"]["status"] == "ok"
    assert by_profile["warbyparker"]["posts"] == 1


def test_collect_apify_social_research_handles_empty_response(clean_tracking, monkeypatch):
    monkeypatch.setenv("APIFY_TOKEN", FAKE_TOKEN)

    def fake_transport(_url, _payload, _token, _timeout):
        return []

    status = collect_apify_social_research(transport=fake_transport)
    assert status["token_present"] is True
    assert status["items"], "expected empty markers for each profile"
    for entry in status["items"]:
        assert entry.get("empty") is True
    for entry in status["profile_status"]:
        assert entry["status"] == "blocked"
        assert entry["blocker"] == "no posts returned"


def test_collect_apify_social_research_redacts_token_in_transport_errors(clean_tracking, monkeypatch):
    monkeypatch.setenv("APIFY_TOKEN", FAKE_TOKEN)

    def bad_transport(_url, _payload, _token, _timeout):
        raise RuntimeError(f"Auth failed for {FAKE_TOKEN}")

    status = collect_apify_social_research(transport=bad_transport)
    assert status["blocker"]
    assert FAKE_TOKEN not in status["blocker"]
    assert REDACTED_TOKEN in status["blocker"]


def test_apify_findings_to_market_items_skips_empty_and_blank_caption():
    status = {
        "items": [
            {"profile": "warbyparker", "caption": "Real hook from competitor", "url": "https://example.com/p/1", "engagement": 50, "hashtags": ["#a"]},
            {"profile": "execuspecs", "caption": "", "url": "https://example.com/p/2", "engagement": 0, "hashtags": []},
            {"profile": "ghost", "caption": "", "url": "", "engagement": 0, "hashtags": [], "empty": True},
        ]
    }
    items = apify_findings_to_market_items(status)
    assert len(items) == 1
    assert items[0]["title"].startswith("Apify Instagram competitor — @warbyparker")
    assert items[0]["query"] == "site:instagram.com/warbyparker Apify"


def test_call_apify_actor_redacts_token_in_errors(monkeypatch):
    def bad(_url, _payload, _token, _timeout):
        raise RuntimeError(f"network failed for {FAKE_TOKEN}")
    result = call_apify_actor(actor="apify~instagram-scraper", arguments={"a": 1}, token=FAKE_TOKEN, transport=bad)
    assert result["successful"] is False
    assert FAKE_TOKEN not in result["error"]
    assert REDACTED_TOKEN in result["error"]


def test_default_lists_are_diverse_and_sa(clean_tracking):
    # Defaults are South Africa + global
    assert "execuspecs" in DEFAULT_PROFILES_SOUTH_AFRICA
    assert "warbyparker" in DEFAULT_PROFILES_GLOBAL
    # Picker caps the per-run profile list
    assert len(DEFAULT_PROFILES_SOUTH_AFRICA) + len(DEFAULT_PROFILES_GLOBAL) >= 5
