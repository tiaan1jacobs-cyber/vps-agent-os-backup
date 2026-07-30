from trulyblue_os.market_research import (
    RESEARCH_AGENT_PROMPT,
    analyse_market_patterns,
    collect_source_research,
    collect_market_research,
    parse_bing_results,
    parse_duckduckgo_results,
    render_market_research_markdown,
)


HTML = """
<a rel="nofollow" class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com%2Fblue-light-hooks">Blue light glasses hooks that convert</a>
<a class="result__snippet">Top brands use screen-time pain points, sleep routine messaging, and clear comfort CTAs.</a>
<a rel="nofollow" class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com%2Freel-formats">Eyewear Reel examples</a>
<a class="result__snippet">Short before and after Reels, lifestyle close ups, and quick cleaning videos perform well.</a>
"""


def test_parse_duckduckgo_results_extracts_titles_urls_and_snippets():
    results = parse_duckduckgo_results(HTML, query="blue light glasses hooks")

    assert len(results) == 2
    assert results[0]["title"] == "Blue light glasses hooks that convert"
    assert results[0]["url"] == "https://example.com/blue-light-hooks"
    assert "screen-time pain points" in results[0]["snippet"]


def test_parse_bing_results_extracts_titles_urls_and_snippets():
    html = '''
    <li class="b_algo"><h2><a href="https://example.com/reels">Eyewear Reel Strategy</a></h2>
    <p>Short Reels, lifestyle close ups, and outdoor glare hooks can help eyewear content.</p></li>
    '''

    results = parse_bing_results(html, query="eyewear reel strategy")

    assert results == [
        {
            "query": "eyewear reel strategy",
            "title": "Eyewear Reel Strategy",
            "url": "https://example.com/reels",
            "snippet": "Short Reels, lifestyle close ups, and outdoor glare hooks can help eyewear content.",
        }
    ]


def test_collect_market_research_uses_external_fetcher_not_preset_only():
    def fake_fetch(query):
        assert query == "blue light glasses hooks"
        return HTML

    items = collect_market_research(["blue light glasses hooks"], fetcher=fake_fetch, max_results_per_query=2)

    assert len(items) == 2
    assert items[0]["query"] == "blue light glasses hooks"
    assert "convert" in items[0]["title"]


def test_collect_market_research_filters_irrelevant_results_and_keeps_video_relevant_ones():
    html = '''
    <li class="b_algo"><h2><a href="https://en.wikipedia.org/wiki/Blue">Blue - Wikipedia</a></h2>
    <p>The term blue generally describes colours perceived by humans.</p></li>
    <li class="b_algo"><h2><a href="https://example.com/viral-reels">7 viral eyewear reel hooks</a></h2>
    <p>Fast first-second hooks, outdoor glare visuals, and quick cuts help short eyewear videos perform.</p></li>
    <li class="b_algo"><h2><a href="https://example.com/clip-remix">How brands turn long videos into short clips</a></h2>
    <p>Use pattern interrupts, captions on screen, and music beats to chop long clips into short reels.</p></li>
    '''

    items = collect_market_research(["blue light glasses hooks"], fetcher=lambda _query: html, max_results_per_query=5)

    assert len(items) == 2
    assert all("wikipedia" not in item["url"] for item in items)
    assert any("viral eyewear reel hooks" in item["title"].lower() for item in items)
    assert any("long videos into short clips" in item["title"].lower() for item in items)


def test_collect_market_research_drops_generic_brand_lists_even_when_query_mentions_brands():
    html = '''
    <li class="b_algo"><h2><a href="https://example.com/top-brands">Top 100 Brands</a></h2>
    <p>A carefully curated list of the world's most valuable brands.</p></li>
    <li class="b_algo"><h2><a href="https://example.com/reel-breakdown">How eyewear brands structure short reels</a></h2>
    <p>Fast intros, outdoor shots, and strong hooks help product reels perform better.</p></li>
    '''

    items = collect_market_research(["how brands turn long videos into short clips"], fetcher=lambda _query: html, max_results_per_query=5)

    assert len(items) == 1
    assert items[0]["url"] == "https://example.com/reel-breakdown"


def test_collect_market_research_drops_generic_viral_definition_and_news_results():
    html = '''
    <li class="b_algo"><h2><a href="https://example.com/dictionary">Viral Definition & Meaning</a></h2>
    <p>The meaning of viral is of, relating to, or caused by a virus.</p></li>
    <li class="b_algo"><h2><a href="https://example.com/news">Viral News Today</a></h2>
    <p>Explore the latest viral news, trending memes, and social media gossip.</p></li>
    <li class="b_algo"><h2><a href="https://example.com/health">Viral Infection: Causes, Symptoms, Tests & Treatment</a></h2>
    <p>Viral infections are illnesses from viruses and are not about product videos.</p></li>
    <li class="b_algo"><h2><a href="https://example.com/app">Screen Mirroring & Sharing - Apps on Google Play</a></h2>
    <p>Mirror your screen and share videos from your phone to TV.</p></li>
    <li class="b_algo"><h2><a href="https://example.com/imdb">Viral (2016) - IMDb</a></h2>
    <p>Directed by Henry Joost. Following the outbreak of a virus that wipes out the majority of the human population.</p></li>
    <li class="b_algo"><h2><a href="https://example.com/reel-hooks">Viral eyewear reel hooks that keep viewers watching</a></h2>
    <p>Break down first-second hooks, captions, quick cuts, and product close-ups for eyewear reels.</p></li>
    '''

    items = collect_market_research(["viral reel hook examples for product brands"], fetcher=lambda _query: html, max_results_per_query=5)

    assert len(items) == 1
    assert items[0]["url"] == "https://example.com/reel-hooks"


def test_collect_market_research_prioritizes_strategy_results_over_store_pages():
    html = '''
    <li class="b_algo"><h2><a href="https://example.com/store">Buy blue light glasses online</a></h2>
    <p>Shop affordable frames and prescription lenses for everyday screen use.</p></li>
    <li class="b_algo"><h2><a href="https://example.com/strategy">7 viral eyewear reel hooks that keep viewers watching</a></h2>
    <p>Break down hook timing, pacing, captions, and clip structure for short-form product videos.</p></li>
    <li class="b_algo"><h2><a href="https://example.com/editing">How to cut long product videos into short reels</a></h2>
    <p>Use pattern interrupts, fast edits, and music beats to make stronger reels.</p></li>
    '''

    items = collect_market_research(["eyewear viral video ideas"], fetcher=lambda _query: html, max_results_per_query=3)

    assert [item["url"] for item in items[:2]] == [
        "https://example.com/strategy",
        "https://example.com/editing",
    ]


def test_collect_source_research_extracts_text_from_known_urls():
    def fake_fetch(url):
        assert url == "https://example.com/competitor"
        return "<html><title>Competitor Blue Light Glasses</title><body><h1>Screen time comfort</h1><p>Short Reels and sleep routine messaging help blue light glasses content.</p></body></html>"

    items = collect_source_research(["https://example.com/competitor"], fetcher=fake_fetch)

    assert items == [
        {
            "query": "source_url",
            "title": "Competitor Blue Light Glasses",
            "url": "https://example.com/competitor",
            "snippet": "Screen time comfort Short Reels and sleep routine messaging help blue light glasses content.",
        }
    ]


def test_analyse_market_patterns_turns_search_snippets_into_strategy():
    items = collect_market_research(["blue light glasses hooks"], fetcher=lambda _query: HTML)

    brief = analyse_market_patterns(items)

    assert "screen_time" in brief["hook_patterns"]
    assert "before_after" in brief["format_patterns"]
    assert "comfort" in brief["cta_patterns"]
    assert brief["source_count"] == 2
    assert brief["content_recommendations"]


def test_analyse_market_patterns_returns_content_picker_guidance():
    html = '''
    <li class="b_algo"><h2><a href="https://example.com/reel-hooks">Viral eyewear reel hooks</a></h2>
    <p>Short reels, outdoor glare hooks, music-driven cuts, and caption-first pacing help eyewear videos win.</p></li>
    <li class="b_algo"><h2><a href="https://example.com/clip-cuts">Turn long clips into short clips</a></h2>
    <p>Split longer product demos into quick reels with cover text, fast intros, and comfort-led calls to action.</p></li>
    '''

    items = collect_market_research(["eyewear viral video ideas"], fetcher=lambda _query: html)
    brief = analyse_market_patterns(items)

    guidance = brief["content_picker_input"]
    assert guidance["priority_formats"]
    assert guidance["priority_angles"]
    assert guidance["editing_moves"]
    assert guidance["evidence_strength"] in {"low", "medium", "high"}


def test_analyse_market_patterns_returns_detailed_codex_style_research_brief():
    html = '''
    <li class="b_algo"><h2><a href="https://example.com/reel-hooks">Viral eyewear reel hooks</a></h2>
    <p>Short reels, outdoor glare hooks, caption-first pacing, product close ups, and comfort-led CTAs help eyewear videos win.</p></li>
    <li class="b_algo"><h2><a href="https://example.com/screen-time">Blue light glasses screen time hooks</a></h2>
    <p>Parents respond to simple screen time hooks, sleep routine framing, and visual comfort education.</p></li>
    '''

    items = collect_market_research(["eyewear viral video ideas"], fetcher=lambda _query: html)
    brief = analyse_market_patterns(items)
    detailed = brief["detailed_research_brief"]

    assert "TrulyBlue research agent" in brief["research_agent_prompt"] or "Daily Research Worker" in brief["research_agent_prompt"]
    assert RESEARCH_AGENT_PROMPT.startswith("You are the Daily Research Worker")
    assert detailed["objective"].startswith("Find current social content ideas")
    assert detailed["source_quality"]["usable_source_count"] == 2
    assert detailed["source_quality"]["useful_strategy_source_count"] >= 1
    assert detailed["content_angles"]
    assert detailed["hook_library"]
    assert detailed["format_library"]
    assert detailed["cta_library"]
    assert detailed["what_to_avoid"]
    assert detailed["handoff_to_content_picker"]["priority_formats"]


def test_render_market_research_markdown_mentions_sources_and_actions():
    items = collect_market_research(["blue light glasses hooks"], fetcher=lambda _query: HTML)
    brief = analyse_market_patterns(items)

    markdown = render_market_research_markdown(brief)

    assert markdown.startswith("# Daily Research — TrulyBlue —")
    assert "## 1. Top 10 trending IG/TikTok hooks (last 24 hours)" in markdown
    assert "## 2. Top 5 caption styles working right now" in markdown
    assert "## 3. Best posting windows today (SAST)" in markdown
    assert "## 4. Visual + aesthetic patterns trending" in markdown
    assert "## 5. Competitor moves (last 24 hours)" in markdown
    assert "## 6. Recommendations for today's content" in markdown
    assert "asset_briefing_and_inventory" in markdown
    assert "Too much screen time today?" in markdown
    assert "School tablet time adds up fast." in markdown
    assert "no trustworthy last-24-hour competitor move" in markdown or "no verified last-24-hour campaign change" in markdown


def test_analyse_market_patterns_includes_composio_social_status_in_report():
    social = {
        "instagram": {
            "connected": True,
            "status": "connected",
            "items": [
                {
                    "caption": "Late-night laptop again? Try a softer screen routine.",
                    "media_type": "VIDEO",
                    "media_product_type": "REELS",
                    "timestamp": "2026-07-07T08:00:00+0000",
                    "username": "trulyblue",
                    "like_count": 20,
                    "comments_count": 4,
                    "window": "last_24h",
                }
            ],
        },
        "twitter": {"connected": False, "status": "not_linked", "items": [], "blocker": "Link with composio link twitter."},
    }
    brief = analyse_market_patterns(
        [
            {
                "query": "composio_instagram_recent_media",
                "title": "Instagram VIDEO from trulyblue",
                "url": "https://instagram.com/p/reel",
                "snippet": "Late-night laptop again? Try a softer screen routine.",
            }
        ],
        social_research=social,
    )
    markdown = render_market_research_markdown(brief)

    assert brief["verified_last_24h_social_sources"] is True
    assert brief["social_source_status"]["instagram"]["status"] == "connected"
    assert "**Social source status:** Instagram=connected items=1; X/Twitter=not_linked items=0; mode=research_only_no_posting" in markdown
    assert "## Social source evidence from Composio" in markdown
    assert "Late-night laptop again?" in markdown
    assert "read-only Composio research" in markdown


def test_render_market_research_markdown_includes_apify_performance_handoff():
    apify = {
        "source": "apify_social_research",
        "mode": "research_only_no_posting",
        "actor": "apify~instagram-scraper",
        "token_present": True,
        "profiles_requested": ["winner_optical"],
        "hashtags_requested": [],
        "date_window_days": 30,
        "max_results_per_profile": 20,
        "monthly_cap": 5000,
        "results_used_before": 100,
        "items": [
            {
                "profile": "winner_optical",
                "post_type": "reel_or_video",
                "caption": "Bright day out? Stop squinting and shop the sunny edit.",
                "likes": 500,
                "comments": 30,
                "views": 9000,
                "timestamp": "2026-07-07T16:30:00+00:00",
                "url": "https://instagram.com/p/win",
            }
        ],
        "profile_status": [{"profile": "winner_optical", "status": "ok", "posts": 1}],
    }

    brief = analyse_market_patterns([], apify_social_research=apify)
    markdown = render_market_research_markdown(brief)

    handoff = brief["instagram_performance_handoff"]
    assert handoff["status"] == "ready"
    assert handoff["scheduler_handoff"]["recommended_windows_sast"][0]["time"] == "18:30"
    assert "## 8. Instagram performance research handoff" in markdown
    assert "@winner_optical" in markdown
    assert "18:30 SAST" in markdown
    assert "Use warm/outdoor grade" in markdown


def test_analyse_market_patterns_includes_composio_drive_status_in_report():
    drive = {
        "connected": True,
        "status": "loaded",
        "asset_briefing_loaded": True,
        "selected_file": {"name": "trulyblue_content_asset_briefing_2026-07-07.json"},
        "content_preview": '{"source_asset_summary":{"total":5}}',
    }
    brief = analyse_market_patterns([], drive_briefing=drive)
    markdown = render_market_research_markdown(brief)

    assert brief["asset_briefing_loaded"] is True
    assert "Composio Google Drive briefing loaded" in brief["drive_input_status"]
    assert "## Drive briefing evidence from Composio" in markdown
    assert "trulyblue_content_asset_briefing_2026-07-07.json" in markdown
