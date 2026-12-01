import asyncio
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from aiogram import Bot
from aiogram.types import CallbackQuery, Chat, InlineKeyboardMarkup, Message, Update
from aiogram.types import User as TgUser

from BOOKzMA import texts
from BOOKzMA.handlers import insights

TODAY = date(2026, 11, 30)  # دوشنبه؛ شنبهٔ همان هفته 2026-11-28 است
THIS_WEEK = date(2026, 11, 28)
LAST_WEEK = date(2026, 11, 21)
# حد پایین بازهٔ یک‌ساله: week_start(امروز) منهای ۳۶۵ روز
OLDEST_ALLOWED = date(2025, 11, 29)
TOO_OLD = date(2025, 11, 22)
FUTURE_WEEK = THIS_WEEK + timedelta(days=7)


@pytest.fixture(scope="module")
def dispatcher(bot_dispatcher):
    return bot_dispatcher


@pytest.fixture
def telegram(monkeypatch):
    bot = Bot("123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi")
    monkeypatch.setattr(Message, "answer", AsyncMock())
    monkeypatch.setattr(Message, "answer_photo", AsyncMock())
    monkeypatch.setattr(Message, "edit_text", AsyncMock())
    monkeypatch.setattr(CallbackQuery, "answer", AsyncMock())
    yield bot
    asyncio.run(bot.session.close())


@pytest.fixture
def user(monkeypatch):
    current = SimpleNamespace(
        id=777,
        timezone="Asia/Tehran",
        display_name="خواننده",
        weekly_summary_opt_out=False,
        comeback_bonus_days=0,
        comeback_base_day=None,
    )
    monkeypatch.setattr(insights, "local_today", lambda _tz: TODAY)
    monkeypatch.setattr(insights.users, "get_or_create", AsyncMock(return_value=current))
    monkeypatch.setattr(insights.readings, "get_days", AsyncMock(return_value=[]))
    monkeypatch.setattr(insights.streak_freezes, "used_days", AsyncMock(return_value=[]))
    monkeypatch.setattr(insights.streak_freezes, "balance", AsyncMock(return_value=0))
    return current


@pytest.fixture
def card(monkeypatch):
    generate = AsyncMock(return_value=(b"png-bytes", None))
    monkeypatch.setattr(insights, "generate_weekly_card_image", generate)
    return generate


def callback(payload):
    tg_user = TgUser(id=777, is_bot=False, first_name="Reader")
    message = Message(
        message_id=101,
        date=datetime(2026, 11, 30, tzinfo=timezone.utc),
        chat=Chat(id=777, type="private"),
        from_user=tg_user,
        text="screen",
    )
    return CallbackQuery(
        id="test-callback",
        from_user=tg_user,
        chat_instance="synthetic-chat",
        data=payload,
        message=message,
    )


def feed(dispatcher, bot, payload):
    async def run():
        session = SimpleNamespace(commit=AsyncMock(), rollback=AsyncMock())
        await dispatcher.feed_update(
            bot,
            Update(update_id=1, callback_query=callback(payload)),
            session=session,
        )
        return session

    return asyncio.run(run())


class TestParseWeekStart:
    @pytest.mark.parametrize(
        "raw",
        [THIS_WEEK.isoformat(), LAST_WEEK.isoformat(), OLDEST_ALLOWED.isoformat()],
    )
    def test_accepts_saturdays_within_the_lookback_window(self, raw):
        assert insights._parse_week_start(raw, TODAY) == date.fromisoformat(raw)

    @pytest.mark.parametrize(
        "raw",
        [
            "not-a-date",
            "",
            TODAY.isoformat(),  # دوشنبه است، شنبه نیست
            FUTURE_WEEK.isoformat(),
            TOO_OLD.isoformat(),
            "2026-13-01",
        ],
    )
    def test_rejects_invalid_weeks(self, raw):
        assert insights._parse_week_start(raw, TODAY) is None

    def test_lookback_boundary_is_inclusive(self):
        assert OLDEST_ALLOWED.weekday() == 5 and TOO_OLD.weekday() == 5
        assert insights._parse_week_start(OLDEST_ALLOWED.isoformat(), TODAY) == OLDEST_ALLOWED
        assert insights._parse_week_start(TOO_OLD.isoformat(), TODAY) is None


class TestRouting:
    def test_exact_handlers_are_registered_before_the_weekly_fallback(self):
        """insights:weekly:toggle نباید به دست‌کاری تاریخ بخورد."""
        names = [handler.callback.__name__ for handler in insights.router.callback_query.handlers]
        assert names.index("on_insights_weekly") < names.index("on_insights_weekly_manual")
        assert names.index("on_insights_weekly_toggle") < names.index("on_insights_weekly_manual")


class TestInsightsCallbacks:
    def test_menu_shows_the_insights_screen(self, dispatcher, telegram, user):
        feed(dispatcher, telegram, "insights")
        Message.edit_text.assert_awaited()
        assert "بینش مطالعه" in Message.edit_text.await_args.args[0]

    def test_weekly_card_is_rendered_for_a_valid_past_week(
        self, dispatcher, telegram, user, card
    ):
        feed(dispatcher, telegram, f"insights:weekly:{LAST_WEEK.isoformat()}")
        card.assert_awaited_once()
        assert card.await_args.args[3] == LAST_WEEK + timedelta(days=6)
        Message.answer_photo.assert_awaited_once()
        photo_kwargs = Message.answer_photo.await_args.kwargs
        assert photo_kwargs["caption"] == texts.insights_weekly_caption()
        assert isinstance(photo_kwargs["reply_markup"], InlineKeyboardMarkup)

    def test_current_week_is_clamped_to_today(self, dispatcher, telegram, user, card):
        feed(dispatcher, telegram, f"insights:weekly:{THIS_WEEK.isoformat()}")
        # امروز (دوشنبه) از پایان هفتهٔ درخواستی جلوتر است، پس همین امروز مبناست.
        assert card.await_args.args[3] == TODAY

    @pytest.mark.parametrize(
        "payload",
        [
            "insights:weekly:not-a-date",
            "insights:weekly:",
            f"insights:weekly:{FUTURE_WEEK.isoformat()}",
            f"insights:weekly:{TOO_OLD.isoformat()}",
            f"insights:weekly:{TODAY.isoformat()}",
        ],
    )
    def test_invalid_week_shows_an_alert_without_building_a_card(
        self, dispatcher, telegram, user, card, payload
    ):
        feed(dispatcher, telegram, payload)
        card.assert_not_awaited()
        Message.answer_photo.assert_not_awaited()
        CallbackQuery.answer.assert_awaited()
        assert CallbackQuery.answer.await_args.args[0] == texts.insights_invalid_week()
        assert CallbackQuery.answer.await_args.kwargs.get("show_alert") is True

    def test_generator_failure_falls_back_to_text(
        self, dispatcher, telegram, user, monkeypatch
    ):
        monkeypatch.setattr(
            insights,
            "generate_weekly_card_image",
            AsyncMock(return_value=(None, "خطا در تولید تصویر")),
        )
        feed(dispatcher, telegram, f"insights:weekly:{LAST_WEEK.isoformat()}")
        Message.answer_photo.assert_not_awaited()
        assert CallbackQuery.answer.await_args.kwargs["show_alert"] is True
        Message.edit_text.assert_awaited()
        assert Message.edit_text.await_args.args[0] == texts.insights_fallback_weekly()

    def test_toggle_flips_the_opt_out_flag_and_commits(
        self, dispatcher, telegram, user, card
    ):
        used = feed(dispatcher, telegram, "insights:weekly:toggle")
        card.assert_not_awaited()
        assert user.weekly_summary_opt_out is True
        used.commit.assert_awaited()
        CallbackQuery.answer.assert_awaited_with(texts.weekly_summary_opt_out_confirm(True))
        Message.edit_text.assert_awaited()
        keyboard = Message.edit_text.await_args.kwargs["reply_markup"]
        assert keyboard.inline_keyboard[0][0].callback_data == "insights:weekly"

    def test_unavailable_insights_are_hidden_but_old_callbacks_remain_safe(
        self, dispatcher, telegram, user
    ):
        feed(dispatcher, telegram, "insights")
        menu = Message.edit_text.await_args.kwargs["reply_markup"]
        callbacks = {
            button.callback_data
            for row in menu.inline_keyboard
            for button in row
            if button.callback_data
        }
        assert "insights:heatmap" not in callbacks
        assert "insights:wrapped" not in callbacks

        Message.edit_text.reset_mock()
        feed(dispatcher, telegram, "insights:heatmap")
        assert CallbackQuery.answer.await_args.args[0] == texts.insights_heatmap_coming_soon()

        CallbackQuery.answer.reset_mock()
        feed(dispatcher, telegram, "insights:wrapped")
        assert CallbackQuery.answer.await_args.args[0] == texts.insights_wrapped_coming_soon()
