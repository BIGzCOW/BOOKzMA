import logging
from functools import lru_cache
from pathlib import Path

import arabic_reshaper
from bidi.algorithm import get_display
from PIL import ImageFont, features

from BOOKzMA.services.images.colors import Color

log = logging.getLogger(__name__)

FONTS_DIR = Path(__file__).parent / "fonts"
_FONT_FILES = {
    "regular": "Vazirmatn-Regular.ttf",
    "bold": "Vazirmatn-Bold.ttf",
    "light": "Vazirmatn-Light.ttf",
}

# اگه Pillow با libraqm ساخته شده باشه، خودش شکل‌دهی و جهت RTL رو انجام می‌ده.
# در این حالت اگه ما هم reshape+bidi بزنیم، متن دوبار برعکس می‌شه.
HAS_RAQM = features.check("raqm")

# موتور رندر رو صریح تعیین می‌کنیم تا «پرچم HAS_RAQM» و «موتور واقعی فونت» همیشه
# یکی باشن. اگه فونتی با موتور BASIC لود بشه و بهش direction/language بدیم،
# Pillow خطای KeyError می‌ده (و اگه برعکس باشه متن دوبار پردازش می‌شه).
_ENGINE = ImageFont.Layout.RAQM if HAS_RAQM else ImageFont.Layout.BASIC
_TEXT_KW = {"direction": "rtl", "language": "fa"} if HAS_RAQM else {}


@lru_cache(maxsize=64)
def get_font(kind: str, size: int):
    path = FONTS_DIR / _FONT_FILES[kind]
    try:
        return ImageFont.truetype(str(path), size, layout_engine=_ENGINE)
    except OSError as exc:
        # فونت پیش‌فرض Pillow حروف فارسی نداره؛ بهتره همین‌جا واضح خطا بده
        raise FileNotFoundError(
            f"Font file missing or unreadable: {path}. "
            "Put the Vazirmatn .ttf files in the fonts/ folder next to utils.py."
        ) from exc


def _to_color_tuple(color):
    if isinstance(color, Color):
        return color.as_tuple()
    return color


def shape_text(text: str) -> str:
    """با raqm متن همان‌طور که هست برمی‌گردد؛ بدون raqm دستی شکل می‌گیرد."""
    if HAS_RAQM:
        return text
    return get_display(arabic_reshaper.reshape(text))


def shape_multiline(text: str) -> list[str]:
    return [shape_text(line) for line in text.split("\n")]


def measure_text(draw, text: str, font) -> tuple[int, int]:
    bbox = draw.textbbox((0, 0), text, font=font, **_TEXT_KW)
    return (bbox[2] - bbox[0], bbox[3] - bbox[1])


def wrap_text(draw, text: str, font, max_width: int) -> list[str]:
    # توجه: wrap رو قبل از shape_text انجام بده
    words = text.split(" ")
    lines, current = [], ""
    for word in words:
        test = f"{current} {word}".strip()
        if measure_text(draw, shape_text(test), font)[0] <= max_width:
            current = test
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def draw_text(draw, xy, text: str, font, color, anchor: str = "la") -> None:
    draw.text(xy, text, font=font, fill=_to_color_tuple(color), anchor=anchor, **_TEXT_KW)


def draw_text_centered(draw, text, font, color, center_x, y) -> None:
    draw_text(draw, (center_x, y), text, font, color, "ma")


def draw_text_right_aligned(draw, text, font, color, right_x, y) -> None:
    draw_text(draw, (right_x, y), text, font, color, "ra")


def draw_text_left_aligned(draw, text, font, color, left_x, y) -> None:
    draw_text(draw, (left_x, y), text, font, color, "la")
