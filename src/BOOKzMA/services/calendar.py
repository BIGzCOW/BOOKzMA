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


def _is_leap_jalali(y: int) -> bool:
    # 33-year cycle
    r = y % 33
    return r in (1, 5, 9, 13, 17, 22, 26, 30)


def to_jalali(g: date) -> tuple[int, int, int]:
    gy, gm, gd = g.year, g.month, g.day
    g_d_m = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
    leap = 1 if (gy % 4 == 0 and (gy % 100 != 0 or gy % 400 == 0)) else 0
    if gm > 2:
        day = g_d_m[gm - 1] + gd + leap
    else:
        day = g_d_m[gm - 1] + gd
    if day <= 79:
        jy = gy - 622
        if day <= 11:
            jm = 10
            jd = day + 20
        else:
            jm = 11
            jd = day - 10
    else:
        jy = gy - 621
        day -= 79
        if day <= 186:
            jm = (day - 1) // 31 + 1
            jd = (day - 1) % 31 + 1
        else:
            day -= 186
            jm = (day - 1) // 30 + 7
            jd = (day - 1) % 30 + 1
    return jy, jm, jd


def week_start_saturday(d: date) -> date:
    wd = d.weekday()  # Mon=0..Sun=6; Saturday=5
    delta = (wd - 5) % 7
    return d - timedelta(days=delta)


def jalali_year_start(y: int) -> date:
    # search gregorian around March 21
    from datetime import timedelta

    g = date(y + 621, 3, 19)
    for i in range(0, 12):
        cand = g + timedelta(days=i)
        jy, jm, jd = to_jalali(cand)
        if jy == y and jm == 1 and jd == 1:
            return cand
    return g


def digits(s) -> str:
    return str(s).translate(str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹"))


def weekday_label_saturday_first() -> list[str]:
    return list(WEEKDAY_LABELS)
