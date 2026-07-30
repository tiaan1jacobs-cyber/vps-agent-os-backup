import pytest

from trulyblue_os.ai_writer import build_prompt, parse_ai_json, fallback_post


ASSET = {
    "name": "Kids Blue Light Glasses.png",
    "path": "FBI Trulyblue/KIDS/Kids Blue Light Glasses.png",
    "media_kind": "image",
    "category": "kids_glasses",
    "drive_url": "https://drive.google.com/file/d/kid1/view",
}

DECISION = {
    "persona": "concerned_parent",
    "content_format": "feed_post",
    "content_angle": "parent_screen_time",
    "hook_type": "parent_empathy",
    "risk_level": "low",
    "reasoning": "Kids glasses asset fits parents worried about screen time.",
}


def test_build_prompt_includes_asset_decision_rules_and_json_requirement():
    prompt = build_prompt(ASSET, DECISION)

    assert "Kids Blue Light Glasses.png" in prompt
    assert "concerned_parent" in prompt
    assert "parent_screen_time" in prompt
    assert "parent_empathy" in prompt
    assert "clinically proven" in prompt
    assert "Return JSON only" in prompt
    assert '"hook"' in prompt


def test_parse_ai_json_accepts_valid_required_shape():
    raw = """
    {
      "hook": "iPad time again?",
      "caption": "Screens are part of the day now. TrulyBlue kids glasses help support everyday visual comfort.",
      "cta": "Find a pair for your little screen user.",
      "hashtags": ["#TrulyBlue", "#KidsGlasses"],
      "alt_text": "Kids blue-light glasses for everyday screen use.",
      "cover_text": "IPAD TIME?"
    }
    """

    post = parse_ai_json(raw)

    assert post["hook"] == "iPad time again?"
    assert post["hashtags"] == ["#TrulyBlue", "#KidsGlasses"]


@pytest.mark.parametrize("raw", ["not json", "{}", '{"hook":"x","hashtags":"#bad"}'])
def test_parse_ai_json_rejects_invalid_output(raw):
    with pytest.raises(ValueError):
        parse_ai_json(raw)


def test_fallback_post_returns_safe_complete_post():
    post = fallback_post(ASSET, DECISION)

    assert set(post) == {"hook", "caption", "cta", "hashtags", "alt_text", "cover_text"}
    assert post["hook"]
    assert post["cta"]
    assert isinstance(post["hashtags"], list)
    assert "clinically proven" not in " ".join(str(value) for value in post.values()).lower()
