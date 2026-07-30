from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

INSTAGRAM_SIZES = {
    "feed_4x5": (1080, 1350),
    "story_9x16": (1080, 1920),
    "square_1x1": (1080, 1080),
    "cover_9x16": (1080, 1920),
}


def _load_pillow():
    """Load Pillow even when Hermes' Python path leaks an incompatible PIL."""
    try:
        from PIL import Image, ImageDraw, ImageFont
        return Image, ImageDraw, ImageFont
    except ImportError:
        for name in list(sys.modules):
            if name == "PIL" or name.startswith("PIL."):
                del sys.modules[name]
        sys.path[:] = [path for path in sys.path if "hermes-agent/venv" not in path]
        from PIL import Image, ImageDraw, ImageFont
        return Image, ImageDraw, ImageFont


def _cover_crop(image: Any, target_size: tuple[int, int]) -> Any:
    width, height = image.size
    target_width, target_height = target_size
    source_ratio = width / height
    target_ratio = target_width / target_height

    if source_ratio > target_ratio:
        new_width = int(height * target_ratio)
        left = (width - new_width) // 2
        image = image.crop((left, 0, left + new_width, height))
    else:
        new_height = int(width / target_ratio)
        top = (height - new_height) // 2
        image = image.crop((0, top, width, top + new_height))
    return image.resize(target_size)


def _draw_cover_text(image: Any, text: str) -> Any:
    if not text:
        return image
    Image, ImageDraw, ImageFont = _load_pillow()
    draw = ImageDraw.Draw(image, "RGBA")
    width, height = image.size
    font_size = max(48, width // 11)
    try:
        font = ImageFont.truetype("Arial Bold.ttf", font_size)
    except OSError:
        font = ImageFont.load_default()
    banner_height = height // 5
    draw.rectangle((0, height - banner_height, width, height), fill=(0, 44, 92, 210))
    box = draw.textbbox((0, 0), text, font=font)
    text_width = box[2] - box[0]
    text_height = box[3] - box[1]
    draw.text(
        ((width - text_width) / 2, height - banner_height / 2 - text_height / 2),
        text,
        fill=(255, 255, 255, 255),
        font=font,
    )
    return image


def prepare_image_assets(source_path: Path | str, output_dir: Path | str, cover_text: str = "") -> dict[str, Any]:
    """Create Instagram-ready image copies for a review pack."""
    source = Path(source_path)
    output = Path(output_dir)
    if not source.exists():
        return {"status": "missing_source", "reason": f"source image not found: {source}"}

    Image, _, _ = _load_pillow()
    output.mkdir(parents=True, exist_ok=True)
    with Image.open(source) as original:
        original = original.convert("RGB")
        results: dict[str, Any] = {"status": "prepared"}
        for name, size in INSTAGRAM_SIZES.items():
            prepared = _cover_crop(original, size)
            if name == "cover_9x16":
                prepared = _draw_cover_text(prepared, cover_text)
            path = output / f"{name}.jpg"
            prepared.save(path, format="JPEG", quality=92)
            results[name] = str(path)
    return results


def get_image_size(path: Path | str) -> tuple[int, int]:
    Image, _, _ = _load_pillow()
    with Image.open(path) as image:
        return image.size


def write_test_image(path: Path | str, size: tuple[int, int], color: tuple[int, int, int]) -> None:
    Image, _, _ = _load_pillow()
    image = Image.new("RGB", size, color)
    image.save(path, format="JPEG")
