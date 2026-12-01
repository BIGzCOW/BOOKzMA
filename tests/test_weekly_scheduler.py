import asyncio
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock
from zoneinfo import ZoneInfo

import pytest
from aiogram.exceptions import (
    TelegramAPIError,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramRetryAfter,
)
from aiogram.methods import SendMessage

from BOOKzMA.repositories import analytics
from BOOKzMA.services import scheduler

FROZEN = datetime(2026, 11, 27, 19, 0, tzinfo=timezone.utc)  # جمعهٔ UTC، شنبهٔ ۰۹:۰۰ UTC+14
LOCAL_TEHRAN = datetime(2026, 11, 28, 10, 0, tzinfo=ZoneInfo("Asia/Tehran"))
LAST_WEEK = date(2026, 11, 21)


class FrozenDateTime:
    def now(self, tz=None):
        return FROZEN if tz is None else FROZEN.astimezone(tz)


class FakeResult:
    def __init__(self, rows):
        self._rows = list(rows)

    def all(self):
        return list(self._rows)

    def first(self):
        return self._rows[0] if self._rows else None


class FakeSession:
    def __init__(self, users=(), deliveries=()):
        self.users = list(users)
        self.deliveries = list(deliveries)
        self.commits = 0
        self.rollbacks = 0

    async def execute(self, _stmt):
        return FakeResult(self.users)

    async def scalars(self, _stmt):
        return list(self.deliveries)

    async def commit(self):
        self.commits += 1

    async def rollback(self):
        self.rollbacks += 1


class FakeSessionPool:
    def __init__(self, session):
        self.session = session
        self.opened = 0

    def __call__(self):
        self.opened += 1
        session = self.session

        class _Ctx:
            async def __aenter__(self):
                return session

            async def __aexit__(self, *_args):
                return None

        return _Ctx()


class FakeBot:
    def __init__(self, error=None, fail_for=None):
        self.sent = []
        self.error = error
        self.fail_for = fail_for

    async def send_message(self, chat_id, text, reply_markup=None):
        if self.error is not None and (self.fail_for is None or chat_id == self.fail_for):
            raise self.error
        self.sent.append((chat_id, text, reply_markup))
        return SimpleNamespace(message_id=1)


def delivery(status="pending", attempts=0, next_attempt_at=None):
    return SimpleNamespace(
        status=status, attempts=attempts, next_attempt_at=next_attempt_at
    )


def _run(coro):
    return asyncio.run(coro)


class TestWeeklyPromptWindow:
    @pytest.mark.parametrize(
        ("moment", "inside"),
        [
            (datetime(2026, 11, 27, 18, 59, tzinfo=timezone.utc), False),  # قبل از پنجره
            (datetime(2026, 11, 27, 19, 0, tzinfo=timezone.utc), True),  # شروع جمعهٔ UTC
            (datetime(2026, 11, 28, 3, 0, tzinfo=timezone.utc), True),
            (datetime(2026, 11, 29, 2, 59, tzinfo=timezone.utc), True),
            (datetime(2026, 11, 29, 3, 0, tzinfo=timezone.utc), False),  # پایان
            (datetime(2026, 11, 28, 12, 0, tzinfo=timezone.utc), True),
        ],
    )
    def test_utc_window_boundaries(self, moment, inside):
        assert scheduler.in_weekly_prompt_window_utc(moment) is inside

    def test_window_does_not_open_on_a_normal_weekday(self):
        assert scheduler.in_weekly_prompt_window_utc(
            datetime(2026, 11, 25, 12, 0, tzinfo=timezone.utc)
        ) is False


class TestWeeklyPromptWeekStart:
    @pytest.mark.parametrize(
        ("moment", "expected"),
        [
            (datetime(2026, 11, 27, 19, 0, tzinfo=timezone.utc), date(2026, 11, 28)),
            (datetime(2026, 11, 27, 23, 30, tzinfo=timezone.utc), date(2026, 11, 28)),
            (datetime(2026, 11, 28, 0, 30, tzinfo=timezone.utc), date(2026, 11, 28)),
            (datetime(2026, 11, 28, 5, 30, tzinfo=timezone.utc), date(2026, 11, 28)),
            (datetime(2026, 11, 29, 2, 0, tzinfo=timezone.utc), date(2026, 11, 28)),
        ],
    )
    def test_every_instant_of_the_window_maps_to_the_local_saturday(self, moment, expected):
        assert scheduler.in_weekly_prompt_window_utc(moment)
        assert scheduler.weekly_prompt_week_start(moment) == expected

    @pytest.mark.parametrize(
        "tz_name",
        [
            "UTC",
            "Asia/Tehran",
            "Australia/Sydney",
            "Pacific/Auckland",
            "Pacific/Kiritimati",  # UTC+14
            "Pacific/Niue",  # UTC-11
            "America/Los_Angeles",
        ],
    )
    def test_matches_the_real_local_saturday_for_every_offset(self, tz_name):
        local = datetime(2026, 11, 28, 9, 0, tzinfo=ZoneInfo(tz_name))
        utc = local.astimezone(timezone.utc)
        assert scheduler.in_weekly_prompt_window_utc(utc)
        assert scheduler.weekly_prompt_week_start(utc) == local.date()
        assert scheduler.weekly_prompt_week_start(utc) - timedelta(days=7) == LAST_WEEK

    def test_friday_utc_used_to_resolve_one_week_early(self):
        """رگرسیون: جمعهٔ UTC نباید «شنبهٔ هفتهٔ پیشِ تاریخ UTC» حساب شود."""
        friday = datetime(2026, 11, 27, 19, 0, tzinfo=timezone.utc)
        assert scheduler.weekly_prompt_week_start(friday) - timedelta(days=7) == LAST_WEEK


class TestProcessUserWeeklyPrompt:
    def _call(self, monkeypatch, *, bot, session=None, delivery_obj=None, now=FROZEN):
        calls = {"prompted": [], "failed": [], "attempts": [], "created": [], "kpi": []}
        session = session or FakeSession()

        async def get_or_create(_session, user_id, week_start):
            calls["created"].append((user_id, week_start))
            return "created", delivery_obj or delivery()

        async def mark_prompted(_session, user_id, week_start, prompted_at):
            calls["prompted"].append((user_id, week_start, prompted_at))

        async def mark_failed(_session, user_id, week_start, error):
            calls["failed"].append((user_id, week_start, error))

        async def increment(_session, user_id, week_start, next_attempt_at=None):
            calls["attempts"].append((user_id, week_start, next_attempt_at))

        async def kpi(_session, day, kind, **kwargs):
            calls["kpi"].append((day, kind, kwargs))

        monkeypatch.setattr(scheduler, "local_now", lambda _tz: LOCAL_TEHRAN)
        monkeypatch.setattr(
            scheduler.weekly_deliveries, "get_or_create_delivery", get_or_create
        )
        monkeypatch.setattr(scheduler.weekly_deliveries, "mark_delivery_prompted", mark_prompted)
        monkeypatch.setattr(scheduler.weekly_deliveries, "mark_delivery_failed", mark_failed)
        monkeypatch.setattr(scheduler.weekly_deliveries, "increment_attempts", increment)
        monkeypatch.setattr(analytics, "upsert_insight_usage", kpi)

        _run(
            scheduler._process_user_weekly_prompt(
                bot, session, 777, "Asia/Tehran", LAST_WEEK, delivery_obj, now
            )
        )
        return calls, session

    def test_sends_prompt_and_records_delivery_and_kpi(self, monkeypatch):
        bot = FakeBot()
        calls, _ = self._call(monkeypatch, bot=bot)

        assert len(bot.sent) == 1
        chat_id, text, reply_markup = bot.sent[0]
        assert chat_id == 777
        assert "خلاصه هفتگی" in text
        payload = reply_markup.inline_keyboard[0][0].callback_data
        assert payload == f"insights:weekly:{LAST_WEEK.isoformat()}"
        assert calls["prompted"] == [(777, LAST_WEEK, FROZEN)]
        assert calls["kpi"] == [(FROZEN.date(), "weekly", {"prompts_sent": 1})]
        assert calls["failed"] == [] and calls["attempts"] == []

    @pytest.mark.parametrize(
        ("local_moment", "reason"),
        [
            (LOCAL_TEHRAN.replace(hour=8), "before window"),
            (LOCAL_TEHRAN.replace(hour=16), "after window"),
            (datetime(2026, 11, 27, 10, 0, tzinfo=ZoneInfo("Asia/Tehran")), "friday"),
            (datetime(2026, 11, 29, 10, 0, tzinfo=ZoneInfo("Asia/Tehran")), "sunday"),
        ],
    )
    def test_skips_when_the_user_is_outside_the_local_window(
        self, monkeypatch, local_moment, reason
    ):
        bot = FakeBot()
        monkeypatch.setattr(scheduler, "local_now", lambda _tz: local_moment)
        monkeypatch.setattr(
            scheduler.weekly_deliveries,
            "get_or_create_delivery",
            AsyncMock(side_effect=AssertionError(f"should not query ({reason})")),
        )
        _run(
            scheduler._process_user_weekly_prompt(
                bot, FakeSession(), 777, "Asia/Tehran", LAST_WEEK, None, FROZEN
            )
        )
        assert bot.sent == []

    @pytest.mark.parametrize("status", ["prompted", "sent", "failed"])
    def test_skips_when_the_delivery_is_already_settled(self, monkeypatch, status):
        bot = FakeBot()
        calls, _ = self._call(monkeypatch, bot=bot, delivery_obj=delivery(status=status))
        assert bot.sent == []
        assert calls["prompted"] == [] and calls["failed"] == []

    def test_respects_next_attempt_backoff(self, monkeypatch):
        bot = FakeBot()
        calls, _ = self._call(
            monkeypatch, bot=bot, delivery_obj=delivery(next_attempt_at=FROZEN + timedelta(hours=1))
        )
        assert bot.sent == []
        assert calls["failed"] == [] and calls["attempts"] == []

    def test_marks_failed_after_max_attempts(self, monkeypatch):
        bot = FakeBot()
        calls, _ = self._call(monkeypatch, bot=bot, delivery_obj=delivery(attempts=3))
        assert bot.sent == []
        assert calls["failed"] == [(777, LAST_WEEK, "max_attempts")]

    @pytest.mark.parametrize(
        ("error", "expected_call"),
        [
            (TelegramForbiddenError(SendMessage(chat_id=777, text=""), "blocked"), "failed"),
            (TelegramAPIError(SendMessage(chat_id=777, text=""), "boom"), "failed"),
            (TelegramNetworkError(SendMessage(chat_id=777, text=""), "net"), "attempts"),
        ],
    )
    def test_telegram_errors_are_recorded(self, monkeypatch, error, expected_call):
        bot = FakeBot(error=error)
        calls, _ = self._call(monkeypatch, bot=bot)
        assert bot.sent == []
        if expected_call == "failed":
            expected = (
                "user_blocked"
                if isinstance(error, TelegramForbiddenError)
                else "api_error"
            )
            assert calls["failed"] == [(777, LAST_WEEK, expected)]
        else:
            assert calls["attempts"] == [(777, LAST_WEEK, None)]

    def test_retry_after_sets_the_next_attempt_time(self, monkeypatch):
        error = TelegramRetryAfter(SendMessage(chat_id=777, text=""), "rate", 42)
        bot = FakeBot(error=error)
        calls, _ = self._call(monkeypatch, bot=bot)
        assert calls["attempts"] == [(777, LAST_WEEK, FROZEN + timedelta(seconds=42))]

    def test_blocked_user_does_not_record_a_kpi(self, monkeypatch):
        bot = FakeBot(error=TelegramForbiddenError(SendMessage(chat_id=777, text=""), "blocked"))
        calls, _ = self._call(monkeypatch, bot=bot)
        assert calls["kpi"] == []


class TestSendWeeklyPrompts:
    def _run(self, monkeypatch, *, users, deliveries=(), error_tz=None):
        session = FakeSession(users=users, deliveries=deliveries)
        pool = FakeSessionPool(session)
        bot = FakeBot()
        monkeypatch.setattr(scheduler, "datetime", FrozenDateTime())

        def local_now(tz_name):
            if error_tz is not None and tz_name == error_tz:
                raise ValueError("unknown time zone")
            # هر دو کاربر داخل پنجرهٔ شنبهٔ محلی‌شان فرض می‌شوند؛ ریاضیِ
            # منطقه‌زمانی در TestWeeklyPromptWeekStart جداگانه پوشش داده شده.
            return LOCAL_TEHRAN

        monkeypatch.setattr(scheduler, "local_now", local_now)
        monkeypatch.setattr(
            scheduler.weekly_deliveries,
            "get_or_create_delivery",
            AsyncMock(return_value=("created", delivery())),
        )
        monkeypatch.setattr(
            scheduler.weekly_deliveries,
            "mark_delivery_prompted",
            AsyncMock(return_value=True),
        )
        monkeypatch.setattr(analytics, "upsert_insight_usage", AsyncMock())
        _run(scheduler._send_weekly_prompts(bot, pool))
        return bot, session, pool

    def test_outside_the_window_touches_no_database_at_all(self, monkeypatch):
        session = FakeSession()
        pool = FakeSessionPool(session)
        outside = datetime(2026, 11, 25, 12, 0, tzinfo=timezone.utc)
        monkeypatch.setattr(
            scheduler, "datetime", SimpleNamespace(now=lambda _tz=None: outside)
        )
        _run(scheduler._send_weekly_prompts(FakeBot(), pool))
        assert pool.opened == 0
        assert session.commits == 0

    def test_commits_once_per_user_and_uses_last_weeks_start(self, monkeypatch):
        bot, session, _ = self._run(
            monkeypatch,
            users=[(777, "Asia/Tehran"), (888, "Asia/Tehran")],
        )
        assert session.commits == 2
        assert session.rollbacks == 0
        assert [sent[0] for sent in bot.sent] == [777, 888]
        assert bot.sent[0][2].inline_keyboard[0][0].callback_data == (
            f"insights:weekly:{LAST_WEEK.isoformat()}"
        )

    def test_one_failing_user_does_not_break_the_rest(self, monkeypatch):
        bot, session, _ = self._run(
            monkeypatch,
            users=[(777, "Good/Zone"), (888, "Asia/Tehran")],
            error_tz="Good/Zone",
        )
        assert session.rollbacks == 1
        assert session.commits == 1
        assert [sent[0] for sent in bot.sent] == [888]
