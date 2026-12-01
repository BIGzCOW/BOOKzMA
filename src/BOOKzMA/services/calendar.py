from datetime import date, timedelta


WEEKDAY_LABELS = ["ش", "ی", "د", "س", "چ", "پ", "ج"]
JALALI_MONTHS = [
    "فروردین",
    "اردیبهشت",
    "خرداد",
    "تیر",
    "مرداد",
    "شهریور",
    "مهر",
    "آبان",
    "آذر",
    "دی",
    "بهمن",
    "اسفند",
]


def to_jalali(g: date) -> tuple[int, int, int]:
    """Gregorian -> Solar Hijri (algorithm checked against the Wikipedia table)."""
    gy, gm, gd = g.year, g.month, g.day
    cum = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
    gy2 = gy + 1 if gm > 2 else gy
    days = (
        355666
        + 365 * gy
        + (gy2 + 3) // 4
        - (gy2 + 99) // 100
        + (gy2 + 399) // 400
        + gd
        + cum[gm - 1]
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


def week_start_saturday(d: date) -> date:
    wd = d.weekday()  # Mon=0..Sun=6; Saturday=5
    delta = (wd - 5) % 7
    return d - timedelta(days=delta)


def jalali_year_start(y: int) -> date:
    """First day of the Jalali year ``y`` (1 Farvardin)."""
    for offset in range(15):
        candidate = date(y + 621, 3, 10) + timedelta(days=offset)
        if to_jalali(candidate) == (y, 1, 1):
            return candidate
    raise ValueError(f"no Farvardin 1 found for Jalali year {y}")


def digits(s) -> str:
    return str(s).translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))


def weekday_label_saturday_first() -> list[str]:
    return list(WEEKDAY_LABELS)
