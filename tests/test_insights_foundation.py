from datetime import date, timedelta

from BOOKzMA.services.images.colors import Color, Colors, gradient_colors, interpolate_color
from BOOKzMA.services.images.utils import (
    measure_text,
    shape_text,
    wrap_text,
)
from BOOKzMA.services.insights import (
    LRUCache,
    ProductionLimiter,
    cache_key,
    check_production_limit,
    get_cached_image,
    get_production_remaining,
    record_production,
    set_cached_image,
)


TODAY = date(2026, 10, 21)


def ago(n):
    return TODAY - timedelta(days=n)


class TestColors:
    def test_color_creation(self):
        c = Color(10, 20, 30)
        assert c.r == 10
        assert c.g == 20
        assert c.b == 30
        assert c.as_tuple() == (10, 20, 30)

    def test_predefined_colors(self):
        assert Colors.WHITE.as_tuple() == (255, 255, 255)
        assert Colors.BLACK.as_tuple() == (0, 0, 0)
        assert Colors.PRIMARY.as_tuple() == (30, 60, 110)

    def test_interpolate_color(self):
        c1 = Color(0, 0, 0)
        c2 = Color(100, 100, 100)
        mid = interpolate_color(c1, c2, 0.5)
        assert mid.as_tuple() == (50, 50, 50)

    def test_gradient_colors(self):
        c1 = Color(0, 0, 0)
        c2 = Color(100, 100, 100)
        grad = gradient_colors(c1, c2, 5)
        assert len(grad) == 5
        assert grad[0].as_tuple() == (0, 0, 0)
        assert grad[-1].as_tuple() == (100, 100, 100)


class TestTextUtils:
    def test_shape_text(self):
        text = "سلام"
        shaped = shape_text(text)
        assert isinstance(shaped, str)
        assert len(shaped) > 0

    def test_persian_digits_in_shape(self):
        text = "تست ۱۲۳"
        shaped = shape_text(text)
        assert "۱" in shaped or "1" in shaped

    def test_wrap_text(self):
        from PIL import Image, ImageDraw

        from BOOKzMA.services.images.utils import get_font

        img = Image.new("RGB", (100, 100))
        draw = ImageDraw.Draw(img)
        # باید از همان فونت/موتوری استفاده کنیم که کد اصلی می‌سازد؛ load_default
        # موتور BASIC دارد و با پارامتر direction/raqm ناسازگار است.
        font = get_font("regular", 16)

        lines = wrap_text(draw, "این یک متن طولانی برای تست است", font, 50)
        assert isinstance(lines, list)
        assert len(lines) >= 1

    def test_measure_text(self):
        from PIL import Image, ImageDraw

        from BOOKzMA.services.images.utils import get_font

        img = Image.new("RGB", (100, 100))
        draw = ImageDraw.Draw(img)
        font = get_font("regular", 16)

        w, h = measure_text(draw, "تست", font)
        assert w > 0
        assert h > 0


class TestInsightsCache:
    def test_cache_set_get(self):
        cache = LRUCache(max_size=10)
        cache.set("key1", b"data1", 60)
        assert cache.get("key1") == b"data1"

    def test_cache_miss(self):
        cache = LRUCache(max_size=10)
        assert cache.get("nonexistent") is None

    def test_cache_expiry(self):
        cache = LRUCache(max_size=10)
        cache.set("key1", b"data1", 0)
        import time

        time.sleep(0.01)
        assert cache.get("key1") is None

    def test_cache_lru_eviction(self):
        cache = LRUCache(max_size=3)
        cache.set("key1", b"data1", 60)
        cache.set("key2", b"data2", 60)
        cache.set("key3", b"data3", 60)
        cache.set("key4", b"data4", 60)
        assert cache.get("key1") is None
        assert cache.get("key4") == b"data4"

    def test_global_cache_functions(self):
        key = "test_global_key"
        set_cached_image(key, b"test_data", 60)
        assert get_cached_image(key) == b"test_data"
        get_cached_image("nonexistent") is None


class TestProductionLimiter:
    def test_daily_limit(self):
        limiter = ProductionLimiter(daily_limit=2, minute_limit=10)
        user_id = 123

        allowed, _ = limiter.check_limit(user_id, "weekly_card")
        assert allowed
        limiter.record_production(user_id, "weekly_card")

        allowed, _ = limiter.check_limit(user_id, "weekly_card")
        assert allowed
        limiter.record_production(user_id, "weekly_card")

        allowed, error = limiter.check_limit(user_id, "weekly_card")
        assert not allowed
        assert "سقف تولید روزانه" in error

    def test_minute_limit(self):
        limiter = ProductionLimiter(daily_limit=10, minute_limit=1, window_seconds=60)
        user_id = 456

        allowed, _ = limiter.check_limit(user_id, "weekly_card")
        assert allowed
        limiter.record_production(user_id, "weekly_card")

        allowed, error = limiter.check_limit(user_id, "weekly_card")
        assert not allowed
        assert "دقیقه" in error

    def test_different_kinds_independent(self):
        limiter = ProductionLimiter(daily_limit=1, minute_limit=10)
        user_id = 789

        allowed, _ = limiter.check_limit(user_id, "kind1")
        assert allowed
        limiter.record_production(user_id, "kind1")

        allowed, _ = limiter.check_limit(user_id, "kind2")
        assert allowed

    def test_get_remaining(self):
        limiter = ProductionLimiter(daily_limit=5, minute_limit=10)
        user_id = 999

        assert limiter.get_remaining(user_id, "weekly_card") == 5
        limiter.record_production(user_id, "weekly_card")
        assert limiter.get_remaining(user_id, "weekly_card") == 4

    def test_global_limiter_functions(self):
        user_id = 111
        check_production_limit(user_id, "test_kind")
        record_production(user_id, "test_kind")
        remaining = get_production_remaining(user_id, "test_kind")
        assert remaining >= 0


class TestCacheKey:
    def test_cache_key_format(self):
        key = cache_key(123, "weekly_card", "2026-10-19")
        assert key == "insight:123:weekly_card:2026-10-19"


class TestWeeklyCardFreshness:
    def test_weekly_card_reflects_new_reading(self):
        """Regression: a manually requested weekly card must reflect fresh data
        instead of returning a stale cached image from earlier in the same week."""
        import asyncio

        from BOOKzMA.services.insights import generate_weekly_card_image

        today = date(2026, 10, 21)  # Wednesday; both calls share the same week
        user_id = 987_654_321  # unique, avoids cache/limiter collisions with other tests

        first, err1 = asyncio.run(generate_weekly_card_image(user_id, [], [], today, "کاربر"))
        assert err1 is None
        assert first

        second, err2 = asyncio.run(generate_weekly_card_image(user_id, [today], [], today, "کاربر"))
        assert err2 is None
        assert second

        assert second != first, "weekly card did not refresh after a new reading was added"


class TestPeriodFunctions:
    def test_get_current_week_period(self):
        from BOOKzMA.services.insights import get_current_week_period

        today = date(2026, 10, 21)
        period = get_current_week_period(today)
        # 2026-10-21 is Wednesday, Saturday-start week begins 2026-10-17
        assert period == "2026-10-17"

    def test_get_current_month_period(self):
        from BOOKzMA.services.insights import get_current_month_period

        today = date(2026, 10, 21)
        period = get_current_month_period(today)
        assert period == "2026-10-01"

    def test_get_current_year_period(self):
        from BOOKzMA.services.insights import get_current_year_period

        today = date(2026, 10, 21)
        period = get_current_year_period(today)
        assert period == "2026-01-01"
