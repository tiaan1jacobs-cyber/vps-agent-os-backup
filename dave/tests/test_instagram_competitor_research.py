from datetime import datetime, timezone

from trulyblue_os.instagram_competitor_research import (
    analyse_instagram_competitor_feed,
    build_instagram_performance_handoff,
    discover_instagram_handles_from_search_results,
    normalise_instaloader_post,
    render_instagram_competitor_analysis,
)


class FakePost:
    shortcode = "abc123"
    caption = "Too much screen time? Try blue light glasses before your late shift. #ScreenTime #Eyewear"
    likes = 120
    comments = 8
    date_utc = datetime(2026, 7, 7, 8, 30, tzinfo=timezone.utc)
    typename = "GraphVideo"
    url = "https://cdn.example/photo.jpg"
    video_url = "https://cdn.example/reel.mp4"
    is_video = True

    @property
    def caption_hashtags(self):
        return ["ScreenTime", "Eyewear"]


def test_normalise_instaloader_post_extracts_clean_research_fields():
    row = normalise_instaloader_post(FakePost(), profile="competitor_sa")

    assert row["profile"] == "competitor_sa"
    assert row["caption"].startswith("Too much screen time?")
    assert row["likes"] == 120
    assert row["comments_count"] == 8
    assert row["format"] == "reel_or_video"
    assert row["media_urls"] == ["https://cdn.example/photo.jpg", "https://cdn.example/reel.mp4"]
    assert row["hashtags"] == ["screentime", "eyewear"]


def test_analyse_instagram_competitor_feed_finds_formats_hooks_times_and_themes():
    feed = [
        {
            "profile": "local_optical",
            "format": "reel_or_video",
            "caption": "Tired eyes after laptop work? Try a 20 second reset. #ScreenTime #Productivity",
            "likes": 200,
            "comments_count": 20,
            "posted_at": "2026-07-07T18:30:00+00:00",
            "hashtags": ["screentime", "productivity"],
        },
        {
            "profile": "global_eyewear",
            "format": "carousel",
            "caption": "3 ways to style your sunglasses this weekend. #Sunglasses #Style",
            "likes": 50,
            "comments_count": 5,
            "posted_at": "2026-07-06T10:00:00+00:00",
            "hashtags": ["sunglasses", "style"],
        },
    ]

    analysis = analyse_instagram_competitor_feed(feed)
    markdown = render_instagram_competitor_analysis(analysis, feed, market="South Africa", niche="TrulyBlue eyewear")

    assert analysis["top_formats"][0]["format"] == "reel_or_video"
    assert analysis["top_posts"][0]["profile"] == "local_optical"
    assert "Tired eyes after laptop work?" in analysis["hook_patterns"][0]
    assert analysis["best_posting_hours_utc"][0]["hour_utc"] == "18:00"
    assert analysis["recurring_hashtags"][0]["hashtag"] == "screentime"
    assert "No fabricated metrics" in markdown
    assert "Instagram performance handoff" in markdown
    assert "Recommended SAST posting windows" in markdown
    assert "Worker D handoff" in markdown


def test_render_instagram_competitor_analysis_shows_profile_blockers():
    analysis = analyse_instagram_competitor_feed([])
    analysis["profile_status"] = [{"profile": "blockedbrand", "status": "blocked", "posts": 0, "blocker": "403 Forbidden"}]

    markdown = render_instagram_competitor_analysis(analysis, [], market="South Africa", niche="TrulyBlue eyewear")

    assert "## Profiles attempted and blockers" in markdown
    assert "@blockedbrand" in markdown
    assert "403 Forbidden" in markdown


def test_discover_instagram_handles_from_search_results_filters_relevant_handles():
    results = [
        {"title": "Execuspecs South Africa Instagram", "url": "https://www.instagram.com/execuspecs/", "snippet": "eyewear in South Africa"},
        {"title": "Random personal profile", "url": "https://www.instagram.com/random_person/", "snippet": "holiday photos"},
        {"title": "GUNNAR glasses", "url": "https://instagram.com/gunnars/", "snippet": "gaming eyewear blue light"},
    ]

    handles = discover_instagram_handles_from_search_results(results)

    assert "execuspecs" in handles
    assert "gunnars" in handles
    assert "random_person" not in handles


def test_build_instagram_performance_handoff_scores_and_explains_winning_posts():
    feed = [
        {
            "profile": "winner_optical",
            "format": "reel_or_video",
            "caption": "Bright day out? Stop squinting and keep the weekend clear. Shop the sunny edit.",
            "likes": 500,
            "comments_count": 30,
            "views": 9000,
            "posted_at": "2026-07-07T16:30:00+00:00",
            "hashtags": ["sunglasses", "style"],
        },
        {
            "profile": "flat_store",
            "format": "photo",
            "caption": "Buy sunglasses now.",
            "likes": 20,
            "comments_count": 0,
            "views": 0,
            "posted_at": "2026-07-07T09:00:00+00:00",
            "hashtags": ["sale"],
        },
    ]

    handoff = build_instagram_performance_handoff(feed)

    assert handoff["status"] == "ready"
    assert handoff["top_posts"][0]["profile"] == "winner_optical"
    assert handoff["top_posts"][0]["performance_score"] > handoff["top_posts"][1]["performance_score"]
    assert "question hook" in handoff["top_posts"][0]["why_it_worked"]
    assert "outdoor/glare" in handoff["top_posts"][0]["pattern_tags"]
    assert handoff["scheduler_handoff"]["recommended_windows_sast"][0]["time"] == "18:30"
    assert any("Prefer reel_or_video" in item for item in handoff["picker_handoff"])
    assert any("first-second hook" in item for item in handoff["writer_handoff"])
    assert any("warm/outdoor" in item for item in handoff["editor_handoff"])


def test_build_instagram_performance_handoff_reports_blocker_when_empty():
    handoff = build_instagram_performance_handoff([])

    assert handoff["status"] == "blocked"
    assert handoff["blocker"] == "no competitor Instagram posts available for performance scoring"
    assert handoff["top_posts"] == []
