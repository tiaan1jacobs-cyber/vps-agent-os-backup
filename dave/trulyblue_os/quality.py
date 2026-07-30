from __future__ import annotations

from typing import Any

BANNED_TERMS = [
    "scientifically proven",
    "clinically proven",
    "clinically tested",
    "doctor recommended",
    "fda approved",
    "cures",
    "cure",
    "treats",
    "treat",
    "guaranteed",
]

GENERIC_COPY_PATTERNS = [
    "tap to see",
    "click below",
    "this product is being used for",
    "fits your workday",
    "keeps the strain out of the routine",
    "was made for days like this",
]

MAX_CAPTION_LENGTH = {
    "reel": 150,
    "feed_post": 300,
    "story": 180,
}
def _text_values(post: dict[str, Any]) -> str:
    parts: list[str] = []
    copy_fields = ("hook", "caption", "cta", "alt_text", "cover_text", "hashtags")
    for key in copy_fields:
        value = post.get(key, "")
        if isinstance(value, list):
            parts.extend(str(item) for item in value)
        else:
            parts.append(str(value))
    return " ".join(parts).lower()


def check_post_quality(post: dict[str, Any], content_format: str) -> dict[str, Any]:
    """Check one generated post before it can enter review."""
    issues: list[str] = []
    all_text = _text_values(post)

    for term in BANNED_TERMS:
        if term in all_text:
            issues.append(f"banned term: {term}")

    caption = str(post.get("caption", "")).strip()
    max_len = MAX_CAPTION_LENGTH.get(content_format, 300)
    if len(caption) > max_len:
        label = "reel" if content_format == "reel" else "caption"
        issues.append(f"caption too long for {label}")
    if "http://" in caption.lower() or "https://" in caption.lower():
        issues.append("caption must not contain urls")
    if any(pattern in all_text for pattern in GENERIC_COPY_PATTERNS):
        issues.append("generic or internal test-card language; rewrite for Instagram")
    if caption.lower().startswith(("snip ", "full.", "screenshot", "card ")):
        issues.append("caption starts with an internal filename rather than a human hook")

    if not str(post.get("cta", "")).strip():
        issues.append("missing cta")
    if not str(post.get("alt_text", "")).strip():
        issues.append("missing alt_text")
    if content_format == "reel" and not str(post.get("cover_text", "")).strip():
        issues.append("missing cover_text")

    hashtags = post.get("hashtags", [])
    if not isinstance(hashtags, list) or not hashtags:
        issues.append("missing hashtags")
    elif not all(isinstance(tag, str) and tag.startswith("#") for tag in hashtags):
        issues.append("hashtags must start with #")
    elif len(hashtags) > 12:
        issues.append("too many hashtags")

    return {
        "passed": not issues,
        "issues": issues,
    }
