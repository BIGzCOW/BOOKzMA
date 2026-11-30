from dataclasses import dataclass


@dataclass(frozen=True)
class Color:
    r: int
    g: int
    b: int

    def as_tuple(self) -> tuple[int, int, int]:
        return (self.r, self.g, self.b)

    def with_alpha(self, a: int) -> tuple[int, int, int, int]:
        return (self.r, self.g, self.b, a)


class Colors:
    # --- پالت قدیمی (برای کارت‌های دیگه که ممکنه ازش استفاده کنن) ---
    WHITE = Color(255, 255, 255)
    BLACK = Color(0, 0, 0)

    PRIMARY = Color(30, 60, 110)
    PRIMARY_LIGHT = Color(60, 100, 160)
    PRIMARY_DARK = Color(15, 35, 70)

    ACCENT = Color(255, 180, 0)
    ACCENT_LIGHT = Color(255, 205, 80)

    SUCCESS = Color(40, 160, 80)
    ERROR = Color(220, 50, 50)

    BACKGROUND = Color(248, 249, 252)
    CARD_BACKGROUND = Color(255, 255, 255)

    TEXT_PRIMARY = Color(25, 30, 40)
    TEXT_SECONDARY = Color(90, 95, 110)
    TEXT_ON_PRIMARY = Color(255, 255, 255)
    TEXT_ON_ACCENT = Color(25, 30, 40)

    BORDER = Color(220, 225, 235)
    DIVIDER = Color(230, 235, 245)

    GRADIENT_START = Color(30, 60, 110)
    GRADIENT_END = Color(15, 35, 70)

    FREEZE = Color(100, 180, 255)
    STREAK_FIRE = Color(255, 120, 40)

    # --- پالت جدید (تم تیره مدرن) ---
    NIGHT_TOP = Color(15, 12, 41)
    NIGHT_BOTTOM = Color(36, 18, 72)
    GLOW_VIOLET = Color(124, 77, 255)
    GLOW_CYAN = Color(0, 200, 255)
    GLOW_PINK = Color(255, 80, 140)
    MINT = Color(52, 211, 153)
    AMBER = Color(251, 191, 36)
    ICE = Color(125, 211, 252)
    FIRE = Color(255, 138, 60)
    SNOW = Color(245, 243, 255)
    MUTED = Color(167, 160, 200)


WEEKLY_CARD = {
    "bg_top": Colors.NIGHT_TOP,
    "bg_bottom": Colors.NIGHT_BOTTOM,
    "glow_1": Colors.GLOW_VIOLET,
    "glow_2": Colors.GLOW_CYAN,
    "glow_3": Colors.GLOW_PINK,
    "text_primary": Colors.SNOW,
    "text_secondary": Colors.MUTED,
    "text_on_primary": Colors.NIGHT_TOP,
    "success": Colors.MINT,
    "accent": Colors.AMBER,
    "freeze": Colors.ICE,
    "streak_fire": Colors.FIRE,
}


def interpolate_color(c1: Color, c2: Color, t: float) -> Color:
    return Color(
        int(c1.r + (c2.r - c1.r) * t),
        int(c1.g + (c2.g - c1.g) * t),
        int(c1.b + (c2.b - c1.b) * t),
    )


def gradient_colors(start: Color, end: Color, steps: int) -> list[Color]:
    if steps <= 1:
        return [start]
    return [interpolate_color(start, end, i / (steps - 1)) for i in range(steps)]
