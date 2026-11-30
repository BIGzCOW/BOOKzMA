from datetime import date, timedelta
from pathlib import Path

from BOOKzMA.services.images.weekly_card import generate_weekly_card
from BOOKzMA.services.streak import weekly_summary


TODAY = date(2026, 10, 21)
GOLDEN_PATH = Path(__file__).parent / "fixtures" / "weekly_card_golden.png"


def ago(n):
    return TODAY - timedelta(days=n)


class TestWeeklyCard:
    def test_generate_weekly_card_basic(self):
        days = [ago(0), ago(1), ago(3), ago(6)]
        frozen_days = [ago(2)]
        summary = weekly_summary(days, TODAY, frozen_days)

        image_data = generate_weekly_card(summary, "کاربر تست")

        assert isinstance(image_data, bytes)
        assert len(image_data) > 0
        assert image_data[:8] == b"\x89PNG\r\n\x1a\n"

    def test_generate_weekly_card_empty(self):
        days = []
        frozen_days = []
        summary = weekly_summary(days, TODAY, frozen_days)

        image_data = generate_weekly_card(summary)

        assert isinstance(image_data, bytes)
        assert len(image_data) > 0
        assert image_data[:8] == b"\x89PNG\r\n\x1a\n"

    def test_generate_weekly_card_all_days(self):
        days = [ago(i) for i in range(7)]
        frozen_days = []
        summary = weekly_summary(days, TODAY, frozen_days)

        image_data = generate_weekly_card(summary, "کاربر تست")

        assert isinstance(image_data, bytes)
        assert len(image_data) > 0

    def test_generate_weekly_card_with_freezes(self):
        days = [ago(0), ago(2), ago(4)]
        frozen_days = [ago(1), ago(3)]
        summary = weekly_summary(days, TODAY, frozen_days)

        image_data = generate_weekly_card(summary)

        assert isinstance(image_data, bytes)
        assert len(image_data) > 0

    def test_weekly_card_summary_structure(self):
        days = [ago(0), ago(1), ago(3)]
        frozen_days = [ago(2)]
        summary = weekly_summary(days, TODAY, frozen_days)

        assert "start" in summary
        assert "end" in summary
        assert "days_read" in summary
        assert "streak" in summary
        assert "days" in summary
        assert len(summary["days"]) == 7

        for day_info in summary["days"]:
            assert "date" in day_info
            assert "read" in day_info
            assert "frozen" in day_info

    def test_weekly_card_png_signature(self):
        days = [ago(0)]
        frozen_days = []
        summary = weekly_summary(days, TODAY, frozen_days)

        image_data = generate_weekly_card(summary)

        assert image_data[:4] == b"\x89PNG"
        assert b"IHDR" in image_data[:25]

    def test_golden_weekly_card_bytes_identical(self):
        """Golden test: kit refactor must keep weekly card bytes identical."""
        days = [ago(0), ago(1), ago(3), ago(6)]
        frozen_days = [ago(2)]
        summary = weekly_summary(days, TODAY, frozen_days)

        image_data = generate_weekly_card(summary, "کاربر تست")
        golden = GOLDEN_PATH.read_bytes()

        assert image_data == golden, "Weekly card bytes diverged from golden reference"