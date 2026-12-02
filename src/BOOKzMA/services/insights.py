import logging
import time
from collections import OrderedDict
from dataclasses import dataclass
from datetime import date

from BOOKzMA.services.calendar import week_start_saturday
from BOOKzMA.services.images import generate_weekly_card_async
from BOOKzMA.services.streak import weekly_summary as streak_weekly_summary

log = logging.getLogger(__name__)


@dataclass
class CacheEntry:
    data: bytes
    expires_at: float


class LRUCache:
    def __init__(self, max_size: int = 500):
        self._cache: OrderedDict[str, CacheEntry] = OrderedDict()
        self.max_size = max_size

    def get(self, key: str) -> bytes | None:
        entry = self._cache.get(key)
        if entry is None:
            return None
        if time.time() > entry.expires_at:
            del self._cache[key]
            return None
        self._cache.move_to_end(key)
        return entry.data

    def set(self, key: str, data: bytes, ttl_seconds: int) -> None:
        if key in self._cache:
            self._cache.move_to_end(key)
        elif len(self._cache) >= self.max_size:
            self._cache.popitem(last=False)
        self._cache[key] = CacheEntry(data=data, expires_at=time.time() + ttl_seconds)

    def clear_expired(self) -> None:
        now = time.time()
        expired_keys = [k for k, v in self._cache.items() if now > v.expires_at]
        for k in expired_keys:
            del self._cache[k]


class ProductionLimiter:
    def __init__(
        self,
        daily_limit: int = 10,
        minute_limit: int = 2,
        window_seconds: int = 60,
    ):
        self.daily_limit = daily_limit
        self.minute_limit = minute_limit
        self.window_seconds = window_seconds
        self._daily_counts: dict[tuple[int, str], int] = {}
        self._minute_counts: dict[tuple[int, str, int], int] = {}
        self._last_daily_reset = date.today()

    def _reset_daily_if_needed(self) -> None:
        today = date.today()
        if today != self._last_daily_reset:
            self._daily_counts.clear()
            self._last_daily_reset = today

    def check_limit(self, user_id: int, kind: str) -> tuple[bool, str | None]:
        self._reset_daily_if_needed()

        daily_key = (user_id, kind)
        daily_count = self._daily_counts.get(daily_key, 0)
        if daily_count >= self.daily_limit:
            return False, f"سقف تولید روزانه ({self.daily_limit}) تکمیل شده"

        minute_window = int(time.time() // self.window_seconds)
        minute_key = (user_id, kind, minute_window)
        minute_count = self._minute_counts.get(minute_key, 0)
        if minute_count >= self.minute_limit:
            return False, "بیشتر از حد مجاز در دقیقه درخواست داده‌اید"

        return True, None

    def record_production(self, user_id: int, kind: str) -> None:
        self._reset_daily_if_needed()

        daily_key = (user_id, kind)
        self._daily_counts[daily_key] = self._daily_counts.get(daily_key, 0) + 1

        minute_window = int(time.time() // self.window_seconds)
        minute_key = (user_id, kind, minute_window)
        self._minute_counts[minute_key] = self._minute_counts.get(minute_key, 0) + 1

    def get_remaining(self, user_id: int, kind: str) -> int:
        self._reset_daily_if_needed()
        daily_key = (user_id, kind)
        return max(0, self.daily_limit - self._daily_counts.get(daily_key, 0))


_image_cache = LRUCache(max_size=500)
_production_limiter = ProductionLimiter(
    daily_limit=10,
    minute_limit=2,
    window_seconds=60,
)


def cache_key(user_id: int, kind: str, period: str) -> str:
    return f"insight:{user_id}:{kind}:{period}"


def get_cached_image(key: str) -> bytes | None:
    _image_cache.clear_expired()
    return _image_cache.get(key)


def set_cached_image(key: str, data: bytes, ttl_seconds: int = 3600) -> None:
    _image_cache.set(key, data, ttl_seconds)


def check_production_limit(user_id: int, kind: str) -> tuple[bool, str | None]:
    return _production_limiter.check_limit(user_id, kind)


def record_production(user_id: int, kind: str) -> None:
    _production_limiter.record_production(user_id, kind)


def get_production_remaining(user_id: int, kind: str) -> int:
    return _production_limiter.get_remaining(user_id, kind)


async def generate_with_limits(
    user_id: int,
    kind: str,
    period: str,
    generator_func,
    *args,
    ttl_seconds: int = 3600,
    **kwargs,
) -> tuple[bytes | None, str | None]:
    key = cache_key(user_id, kind, period)

    cached = get_cached_image(key)
    if cached is not None:
        return cached, None

    allowed, error = check_production_limit(user_id, kind)
    if not allowed:
        return None, error

    try:
        data = await generator_func(*args, **kwargs)
    except Exception:
        log.exception("insight image generation failed: user=%s kind=%s", user_id, kind)
        return None, "خطا در تولید تصویر؛ لطفاً دوباره تلاش کن"

    set_cached_image(key, data, ttl_seconds)
    record_production(user_id, kind)
    return data, None


def get_current_week_period(today: date) -> str:
    start_of_week = week_start_saturday(today)
    return start_of_week.isoformat()


def get_current_month_period(today: date) -> str:
    return today.replace(day=1).isoformat()


def get_current_year_period(today: date) -> str:
    return today.replace(month=1, day=1).isoformat()


async def generate_weekly_card_image(
    user_id: int,
    days: list[date],
    frozen_days: list[date],
    today: date,
    user_name: str = "",
) -> tuple[bytes | None, str | None]:
    summary = streak_weekly_summary(days, today, frozen_days)
    summary["freezes_used"] = len(
        [d for d in frozen_days if d >= summary["start"] and d <= summary["end"]]
    )

    # Manual "insights" cards are requested on demand and must always reflect the
    # latest data, so they bypass the image cache entirely. Caching by
    # (user, week) alone would serve a stale card until the TTL expired or the
    # process restarted. The production limiter still guards abuse.
    allowed, error = check_production_limit(user_id, "weekly_card")
    if not allowed:
        return None, error

    try:
        data = await generate_weekly_card_async(summary, user_name)
    except Exception:
        log.exception("weekly card generation failed: user=%s", user_id)
        return None, "خطا در تولید تصویر؛ لطفاً دوباره تلاش کن"

    record_production(user_id, "weekly_card")
    return data, None
