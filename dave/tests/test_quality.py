from trulyblue_os.quality import check_post_quality


SAFE_POST = {
    "hook": "Screen time again?",
    "caption": "Screens are part of the day now. TrulyBlue kids glasses help support everyday visual comfort.",
    "cta": "Find a pair for your little screen user.",
    "hashtags": ["#TrulyBlue", "#KidsGlasses"],
    "alt_text": "Kids blue-light glasses for everyday screen use.",
    "cover_text": "SCREEN TIME?",
}


def test_safe_post_passes_quality_gate():
    report = check_post_quality(SAFE_POST, content_format="feed_post")

    assert report["passed"] is True
    assert report["issues"] == []


def test_banned_claim_fails_quality_gate():
    post = dict(SAFE_POST, caption="Clinically proven to cure tired eyes.")

    report = check_post_quality(post, content_format="feed_post")

    assert report["passed"] is False
    assert "banned term: clinically proven" in report["issues"]
    assert "banned term: cure" in report["issues"]


def test_missing_cta_alt_text_and_bad_hashtags_fail_quality_gate():
    post = dict(SAFE_POST, cta="", alt_text="", hashtags=["TrulyBlue"])

    report = check_post_quality(post, content_format="feed_post")

    assert report["passed"] is False
    assert "missing cta" in report["issues"]
    assert "missing alt_text" in report["issues"]
    assert "hashtags must start with #" in report["issues"]


def test_reel_caption_has_tighter_length_limit():
    post = dict(SAFE_POST, caption="x" * 151)

    report = check_post_quality(post, content_format="reel")

    assert report["passed"] is False
    assert "caption too long for reel" in report["issues"]
