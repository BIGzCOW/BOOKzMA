from datetime import date, timedelta

import pytest

from BOOKzMA.services.calendar import (
    digits,
    jalali_year_start,
    to_jalali,
    week_start_saturday,
    weekday_label_saturday_first,
)
from BOOKzMA.services.images import weekly_card


class TestWeekStartSaturday:
    @pytest.mark.parametrize(
        ("day", "expected"),
        [
            (date(2026, 11, 28), date(2026, 11, 28)),  # شنبه
            (date(2026, 11, 29), date(2026, 11, 28)),  # یکشنبه
            (date(2026, 11, 30), date(2026, 11, 28)),  # دوشنبه
            (date(2026, 12, 3), date(2026, 11, 28)),  # پنجشنبه
            (date(2026, 12, 4), date(2026, 11, 28)),  # جمعه
        ],
    )
    def test_returns_the_saturday_of_the_same_week(self, day, expected):
        assert week_start_saturday(day) == expected

    def test_always_lands_on_saturday_and_never_in_the_future(self):
        day = date(2026, 1, 1)
        while day <= date(2026, 12, 31):
            start = week_start_saturday(day)
            assert start.weekday() == 5
            assert start <= day
            assert day - start < timedelta(days=7)
            day += timedelta(days=1)

    def test_input_is_not_mutated(self):
        day = date(2026, 11, 30)
        week_start_saturday(day)
        assert day == date(2026, 11, 30)


# لنگرهای جدول تقویم هجری شمسی (Wikipedia: Solar Hijri calendar).
WIKIPEDIA_ANCHORS = {
    date(2020, 3, 20): (1399, 1, 1),
    date(2021, 3, 20): (1399, 12, 30),  # 1399 کبیسه
    date(2021, 3, 21): (1400, 1, 1),
    date(2022, 3, 21): (1401, 1, 1),
    date(2023, 3, 21): (1402, 1, 1),
    date(2024, 3, 19): (1402, 12, 29),
    date(2024, 3, 20): (1403, 1, 1),
    date(2025, 3, 20): (1403, 12, 30),  # 1403 کبیسه
    date(2025, 3, 21): (1404, 1, 1),
    date(2026, 3, 20): (1404, 12, 29),
    date(2026, 3, 21): (1405, 1, 1),
    date(2026, 11, 30): (1405, 9, 9),
}


class TestToJalali:
    @pytest.mark.parametrize(("gregorian", "expected"), sorted(WIKIPEDIA_ANCHORS.items()))
    def test_wikipedia_anchors(self, gregorian, expected):
        assert to_jalali(gregorian) == expected

    def test_consecutive_days_advance_exactly_one_jalali_day(self):
        """بازهٔ طولانی: هیچ شکستی در توالی و هیچ ماه/روز خارج از محدوده."""

        def advance(jy, jm, jd, leap: bool):
            lengths = [31] * 6 + [30] * 5 + [30 if leap else 29]
            jd += 1
            if jd > lengths[jm - 1]:
                jd = 1
                jm += 1
                if jm > 12:
                    jm = 1
                    jy += 1
            return jy, jm, jd

        day = date(1900, 1, 1)
        end = date(2200, 12, 31)
        previous = to_jalali(day)
        day += timedelta(days=1)
        problems = 0
        while day <= end:
            current = to_jalali(day)
            if not (1 <= current[1] <= 12 and 1 <= current[2] <= 31):
                problems += 1
            options = {advance(*previous, True), advance(*previous, False)}
            if current not in options:
                problems += 1
            previous = current
            day += timedelta(days=1)
        assert problems == 0

    def test_shared_with_the_weekly_card_renderer(self):
        """کارت هفتگی باید از همان مبدل استفاده کند تا دو الگوریتم از هم فاصله نگیرند."""
        assert weekly_card._to_jalali is to_jalali
        assert weekly_card._to_jalali(date(2026, 11, 30)) == (1405, 9, 9)


class TestJalaliYearStart:
    @pytest.mark.parametrize(
        ("jalali_year", "expected"),
        [(1400, date(2021, 3, 21)), (1403, date(2024, 3, 20)), (1404, date(2025, 3, 21))],
    )
    def test_known_year_starts(self, jalali_year, expected):
        assert jalali_year_start(jalali_year) == expected

    @pytest.mark.parametrize("jalali_year", range(1300, 1501, 7))
    def test_round_trips_through_to_jalali(self, jalali_year):
        start = jalali_year_start(jalali_year)
        assert to_jalali(start) == (jalali_year, 1, 1)
        assert to_jalali(start - timedelta(days=1)) != (jalali_year, 1, 1)


class TestCalendarHelpers:
    def test_digits_converts_ascii_to_persian(self):
        assert digits(123) == "۱۲۳"
        assert digits("2026-11-28") == "۲۰۲۶-۱۱-۲۸"

    def test_weekday_labels_start_on_saturday(self):
        labels = weekday_label_saturday_first()
        assert labels == ["ش", "ی", "د", "س", "چ", "پ", "ج"]
        assert len(labels) == 7
