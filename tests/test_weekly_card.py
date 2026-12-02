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

    def test_golden_weekly_card_layout_stable(self):
        """Golden test: refactors must keep the weekly card layout stable.

        خروجی PNG بین محیط‌های مختلف (نسخهٔ Pillow، وجود libraqm، فشرده‌سازی)
        بایت‌به‌بایت فرق می‌کند؛ به‌جای مقایسهٔ خام بایت، هر دو تصویر به مقیاس
        کوچک‌تر downscale می‌شوند تا نویز جزئی فونت از بین برود و فقط چیدمان
        مقایسه شود. برای بازتولید fixture: `REGENERATE_GOLDEN=1 pytest ...`
        """
        import os
        from io import BytesIO

        from PIL import Image, ImageChops

        days = [ago(0), ago(1), ago(3), ago(6)]
        frozen_days = [ago(2)]
        summary = weekly_summary(days, TODAY, frozen_days)

        image_data = generate_weekly_card(summary, "کاربر تست")

        if os.environ.get("REGENERATE_GOLDEN") == "1":
            GOLDEN_PATH.write_bytes(image_data)

        assert GOLDEN_PATH.is_file(), "golden fixture is missing"

        actual = Image.open(BytesIO(image_data)).convert("RGB")
        expected = Image.open(BytesIO(GOLDEN_PATH.read_bytes())).convert("RGB")

        assert actual.size == expected.size, "weekly card dimensions changed"

        # مقیاس ۱/۴: نویز آنتی‌الیاس/فونت محو می‌شود، جابه‌جایی چیدمان نه.
        width, height = actual.size
        scale = 4
        small_actual = actual.resize((width // scale, height // scale), Image.LANCZOS)
        small_expected = expected.resize((width // scale, height // scale), Image.LANCZOS)
        hist = ImageChops.difference(small_actual, small_expected).convert("L").histogram()
        total = small_actual.size[0] * small_actual.size[1]
        stable_ratio = sum(hist[:17]) / total
        assert stable_ratio >= 0.97, (
            f"weekly card layout diverged from golden reference "
            f"({stable_ratio:.2%} pixels stable, expected >= 97%)"
        )
