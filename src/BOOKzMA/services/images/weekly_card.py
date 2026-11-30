import asyncio
import math
from datetime import date, datetime
from zoneinfo import ZoneInfo
from io import BytesIO

from PIL import Image, ImageDraw, ImageFilter

from BOOKzMA.services.images.colors import WEEKLY_CARD as C
from BOOKzMA.services.images.colors import Color, interpolate_color
from BOOKzMA.services.images.utils import (
    draw_text,
    get_font,
    measure_text,
    shape_text,
)

# ---------- ابعاد (مربع، مناسب اینستاگرام/تلگرام) ----------
W = H = 1080
MARGIN = 64
SS = 2  # رندر ۲ برابر و کوچک‌کردن => لبه‌های کاملاً نرم

MONTHS = [
    "فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور",
    "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند",
]
WEEKDAY_LABELS = ["د", "س", "چ", "پ", "ج", "ش", "ی"]  # date.weekday(): دوشنبه=۰

RING_FROM = Color(52, 211, 153)   # mint
RING_TO = Color(56, 189, 248)     # sky


def p(v: float) -> int:
    return int(round(v * SS))


def _today(summary: dict) -> date:
    """امروز واقعی (به وقت تهران). با summary["today"] می‌شه دستی تعیینش کرد."""
    t = summary.get("today")
    if isinstance(t, datetime):
        return t.date()
    if isinstance(t, date):
        return t
    try:
        return datetime.now(ZoneInfo("Asia/Tehran")).date()
    except Exception:  # tzdata نصب نیست
        return date.today()


def _digits(text) -> str:
    return str(text).translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))


def _to_jalali(d: date) -> tuple[int, int, int]:
    gy, gm, gd = d.year, d.month, d.day
    cum = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
    gy2 = gy + 1 if gm > 2 else gy
    days = (
        355666 + 365 * gy + (gy2 + 3) // 4 - (gy2 + 99) // 100
        + (gy2 + 399) // 400 + gd + cum[gm - 1]
    )
    jy = -1595 + 33 * (days // 12053)
    days %= 12053
    jy += 4 * (days // 1461)
    days %= 1461
    if days > 365:
        jy += (days - 1) // 365
        days = (days - 1) % 365
    if days < 186:
        jm, jd = 1 + days // 31, 1 + days % 31
    else:
        jm, jd = 7 + (days - 186) // 30, 1 + (days - 186) % 30
    return jy, jm, jd


def _format_date_range(start: date, end: date) -> str:
    _, sm, sd = _to_jalali(start)
    _, em, ed = _to_jalali(end)
    if sm == em:
        return f"{_digits(sd)} تا {_digits(ed)} {MONTHS[sm - 1]}"
    return f"{_digits(sd)} {MONTHS[sm - 1]} تا {_digits(ed)} {MONTHS[em - 1]}"


# ---------- پس‌زمینه ----------

def _glow(img, cx, cy, r, rgb, alpha):
    layer = Image.new("RGBA", img.size, (*rgb, 0))
    ImageDraw.Draw(layer).ellipse(
        (p(cx - r), p(cy - r), p(cx + r), p(cy + r)), fill=(*rgb, alpha)
    )
    layer = layer.filter(ImageFilter.GaussianBlur(p(r * 0.5)))
    img.paste(layer.convert("RGB"), (0, 0), layer.getchannel("A"))


def _background() -> Image.Image:
    size = (p(W), p(H))
    mask = Image.linear_gradient("L").resize(size, Image.BILINEAR)
    img = Image.composite(
        Image.new("RGB", size, C["bg_bottom"].as_tuple()),
        Image.new("RGB", size, C["bg_top"].as_tuple()),
        mask,
    )
    _glow(img, 900, 90, 380, C["glow_1"].as_tuple(), 120)
    _glow(img, 110, 560, 300, C["glow_2"].as_tuple(), 55)
    _glow(img, 520, 1120, 360, C["glow_3"].as_tuple(), 55)
    return img


def _shadows(img, boxes, radius=32):
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for x0, y0, x1, y1 in boxes:
        d.rounded_rectangle(
            (p(x0 + 6), p(y0 + 16), p(x1 - 6), p(y1 + 16)),
            radius=p(radius), fill=(0, 0, 0, 120),
        )
    layer = layer.filter(ImageFilter.GaussianBlur(p(24)))
    img.paste(layer.convert("RGB"), (0, 0), layer.getchannel("A"))


def _glass(draw, box, radius=32):
    x0, y0, x1, y1 = box
    draw.rounded_rectangle(
        (p(x0), p(y0), p(x1), p(y1)), radius=p(radius),
        fill=(255, 255, 255, 18), outline=(255, 255, 255, 40), width=p(2),
    )
    # خط نور ظریف لبهٔ بالا
    draw.line(
        (p(x0 + radius), p(y0 + 1), p(x1 - radius), p(y0 + 1)),
        fill=(255, 255, 255, 60), width=p(2),
    )


# ---------- المان‌های بصری ----------

def _ring(draw, cx, cy, r, thick, frac, c0, c1):
    bbox = (p(cx - r), p(cy - r), p(cx + r), p(cy + r))
    draw.arc(bbox, 0, 360, fill=(255, 255, 255, 26), width=p(thick))
    if frac <= 0:
        return
    sweep = 360 * min(frac, 1.0)
    steps = max(int(sweep / 3), 1)
    for k in range(steps):
        a0 = -90 + sweep * k / steps
        a1 = min(-90 + sweep * (k + 1) / steps + 1.5, -90 + sweep)
        col = interpolate_color(c0, c1, (k + 0.5) / steps).as_tuple()
        draw.arc(bbox, a0, a1, fill=col, width=p(thick))
    rc, t = r - thick / 2, thick / 2
    for ang, col in ((-90, c0), (-90 + sweep, c1)):
        x = cx + rc * math.cos(math.radians(ang))
        y = cy + rc * math.sin(math.radians(ang))
        draw.ellipse((p(x - t), p(y - t), p(x + t), p(y + t)), fill=col.as_tuple())


def _check(draw, cx, cy, color, width=6):
    pts = [(p(cx - 14), p(cy + 1)), (p(cx - 4), p(cy + 12)), (p(cx + 15), p(cy - 11))]
    draw.line(pts, fill=color, width=p(width), joint="curve")


def _snowflake(draw, cx, cy, color, size=16, width=4):
    for ang in (0, 60, 120):
        dx, dy = size * math.cos(math.radians(ang)), size * math.sin(math.radians(ang))
        draw.line((p(cx - dx), p(cy - dy), p(cx + dx), p(cy + dy)), fill=color, width=p(width))


def _flame(draw, cx, cy, color, s=1.0):
    draw.polygon(
        [(p(cx), p(cy - 19 * s)), (p(cx + 11 * s), p(cy + 3 * s)), (p(cx - 11 * s), p(cy + 3 * s))],
        fill=color,
    )
    draw.ellipse((p(cx - 12 * s), p(cy - 6 * s), p(cx + 12 * s), p(cy + 18 * s)), fill=color)
    draw.ellipse(
        (p(cx - 5 * s), p(cy + 5 * s), p(cx + 5 * s), p(cy + 16 * s)), fill=(255, 255, 255, 110)
    )


def _icon_badge(draw, cx, cy, color: Color, glyph):
    r = 28
    draw.ellipse((p(cx - r), p(cy - r), p(cx + r), p(cy + r)), fill=color.with_alpha(42))
    glyph(draw, cx, cy, color.as_tuple())


# ---------- کارت اصلی ----------

def generate_weekly_card(summary: dict, user_name: str = "") -> bytes:
    img = _background()

    inner_l, inner_r = MARGIN, W - MARGIN  # ۶۴ تا ۱۰۱۶
    ring_card = (516, 200, inner_r, 600)
    stat_x0, stat_x1 = inner_l, 496
    stat_boxes = [(stat_x0, 200, stat_x1, 390), (stat_x0, 410, stat_x1, 600)]
    cal_card = (inner_l, 630, inner_r, 985)

    _shadows(img, [ring_card, *stat_boxes, cal_card])
    draw = ImageDraw.Draw(img, "RGBA")

    primary = C["text_primary"].as_tuple()
    secondary = C["text_secondary"].as_tuple()
    dim = (*secondary, 110)
    f_title = get_font("bold", p(54))
    f_sub = get_font("regular", p(28))
    f_label = get_font("regular", p(26))
    f_small = get_font("regular", p(24))
    f_h2 = get_font("bold", p(32))
    f_big = get_font("bold", p(112))
    f_stat = get_font("bold", p(56))

    # --- هدر (راست) + برند (چپ) ---
    draw_text(draw, (p(inner_r), p(56)), shape_text("خلاصهٔ هفتگی مطالعه"), f_title, primary, "ra")
    draw_text(
        draw, (p(inner_r), p(136)),
        shape_text(_format_date_range(summary["start"], summary["end"])),
        f_sub, secondary, "ra",
    )
    draw.rounded_rectangle(
        (p(inner_l), p(66), p(inner_l + 196), p(118)), radius=p(26),
        fill=(255, 255, 255, 22), outline=(255, 255, 255, 46), width=p(2),
    )
    draw_text(draw, (p(inner_l + 98), p(92)), "BOOKzMA", get_font("bold", p(25)), primary, "mm")

    days = summary["days"]
    today = _today(summary)
    n = max(len(days), 1)
    days_read = summary["days_read"]

    # --- کارت حلقهٔ پیشرفت ---
    _glass(draw, ring_card, 36)
    rcx = (ring_card[0] + ring_card[2]) / 2
    draw_text(draw, (p(rcx), p(246)), shape_text("روزهای مطالعه"), f_label, secondary, "mm")
    rcy = 415
    _ring(draw, rcx, rcy, 120, 22, days_read / n, RING_FROM, RING_TO)
    draw_text(draw, (p(rcx), p(rcy - 14)), shape_text(_digits(days_read)), f_big, primary, "mm")
    draw_text(
        draw,
        (p(rcx), p(rcy + 58)),
        shape_text(f"از {_digits(n)} روز"),
        f_small,
        secondary,
        "mm",
    )

    # --- کارت‌های آمار ---
    stats = [
        ("استریک فعلی", f"{_digits(summary['streak'])} روز", C["streak_fire"], _flame),
        ("فریز مصرفی", f"{_digits(summary.get('freezes_used', 0))} بار", C["freeze"], _snowflake),
    ]
    for box, (label, value, color, glyph) in zip(stat_boxes, stats):
        x0, y0, x1, y1 = box
        _glass(draw, box, 32)
        _icon_badge(draw, x1 - 28 - 28, y0 + 28 + 28, color, glyph)
        draw_text(
            draw,
            (p(x1 - 28 - 56 - 16), p(y0 + 56)),
            shape_text(label),
            f_label,
            secondary,
            "rm",
        )
        draw_text(
            draw,
            (p(x1 - 28), p(y0 + 140)),
            shape_text(value),
            f_stat,
            color.as_tuple(),
            "rm",
        )

    # --- تقویم هفته ---
    _glass(draw, cal_card, 36)
    cx0, cy0, cx1, _ = cal_card
    pad = 40
    draw_text(draw, (p(cx1 - pad), p(cy0 + 54)), shape_text("تقویم هفته"), f_h2, primary, "rm")

    # راهنما (لجند) سمت چپ هدر کارت
    lx = cx0 + pad + 290
    for text, color in (("مطالعه", C["success"]), ("فریز", C["freeze"])):
        w, _ = measure_text(draw, shape_text(text), f_small)
        draw.ellipse((p(lx - 16), p(cy0 + 54 - 8), p(lx), p(cy0 + 54 + 8)), fill=color.as_tuple())
        draw_text(draw, (p(lx - 28), p(cy0 + 54)), shape_text(text), f_small, secondary, "rm")
        lx -= 28 + w + 30

    cell_w = (cx1 - cx0 - 2 * pad) / n
    circle_r = 38
    circle_cy = cy0 + 205

    for i, info in enumerate(days):
        d: date = info["date"]
        ccx = (cx1 - pad) - cell_w * (i + 0.5)  # راست‌به‌چپ
        is_today = d == today
        is_future = d > today

        draw_text(
            draw, (p(ccx), p(cy0 + 125)), shape_text(WEEKDAY_LABELS[d.weekday()]),
            f_small, primary if is_today else (secondary if not is_future else dim), "mm",
        )

        box = (
            p(ccx - circle_r),
            p(circle_cy - circle_r),
            p(ccx + circle_r),
            p(circle_cy + circle_r),
        )
        if info["read"]:
            draw.ellipse(box, fill=C["success"].as_tuple())
            _check(draw, ccx, circle_cy, C["text_on_primary"].as_tuple())
        elif info["frozen"]:
            draw.ellipse(box, fill=C["freeze"].as_tuple())
            _snowflake(draw, ccx, circle_cy, C["text_on_primary"].as_tuple())
        elif is_future:  # روزهای آینده: کم‌رنگ‌تر از روزهای گذشته‌ی بدون مطالعه
            draw.ellipse(box, fill=(255, 255, 255, 8), outline=(255, 255, 255, 22), width=p(2))
        else:
            draw.ellipse(box, fill=(255, 255, 255, 20), outline=(255, 255, 255, 38), width=p(2))

        if is_today:
            r2 = circle_r + 10
            draw.ellipse(
                (p(ccx - r2), p(circle_cy - r2), p(ccx + r2), p(circle_cy + r2)),
                outline=C["accent"].as_tuple(), width=p(3),
            )

        draw_text(
            draw, (p(ccx), p(circle_cy + circle_r + 40)),
            shape_text(_digits(_to_jalali(d)[2])), f_small,
            primary if is_today else (secondary if not is_future else dim), "mm",
        )

    # --- فوتر ---
    # هر بخش جدا و راست‌به‌چپ چیده می‌شه؛ اگه اسم و برند لاتین توی یک رشته باشن،
    # bidi اون‌ها رو یک تکه حساب می‌کنه و ترتیبشون به‌هم می‌ریزه.
    if user_name:
        parts = ["تولید شده برای", user_name, "·", "BOOKzMA"]
    else:
        parts = ["خلاصه مطالعه هفتگی", "·", "BOOKzMA"]
    gap = p(12)
    shaped = [shape_text(t) for t in parts]
    widths = [measure_text(draw, t, f_small)[0] for t in shaped]
    x = p(W / 2) + (sum(widths) + gap * (len(parts) - 1)) // 2
    for t, w in zip(shaped, widths):
        draw_text(draw, (x, p(1032)), t, f_small, secondary, "rm")
        x -= w + gap

    img = img.resize((W, H), Image.LANCZOS)
    buf = BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


async def generate_weekly_card_async(summary: dict, user_name: str = "") -> bytes:
    return await asyncio.to_thread(generate_weekly_card, summary, user_name)