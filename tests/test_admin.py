import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

from aiogram.exceptions import TelegramBadRequest
from aiogram.methods import EditMessageText
from aiogram.types import Chat, InlineKeyboardMarkup, Message
from aiogram.types import CallbackQuery, User
from pydantic import SecretStr

from BOOKzMA import texts
from BOOKzMA.config import Settings
from BOOKzMA.handlers.admin import (
    _campaign_id,
    _valid_broadcast_url,
    is_admin,
    on_admin_stats,
    on_freeze_gift_amount,
    on_freeze_gift_confirm,
    on_social_report_detail,
    on_social_report_action,
    on_social_reports,
)
from BOOKzMA.handlers.common import show
from BOOKzMA.middlewares.membership import MembershipMiddleware
from BOOKzMA.repositories.freeze_gifts import _grant_units


def test_admin_authorization_uses_configured_allowlist():
    settings = Settings(bot_token=SecretStr("test"), admin_telegram_ids="123,456")

    assert is_admin(123, settings)
    assert not is_admin(789, settings)


def test_freeze_gifts_only_top_up_to_the_three_unit_cap():
    assert _grant_units(2, 0) == 2
    assert _grant_units(2, 2) == 1
    assert _grant_units(2, 3) == 0


def test_campaign_callback_ids_are_strictly_parsed():
    assert _campaign_id("broadcast:start:42", "start") == 42
    assert _campaign_id("broadcast:start:-1", "start") is None
    assert _campaign_id("broadcast:start:12345678901", "start") is None
    assert _campaign_id("broadcast:start:2147483648", "start") is None
    assert _campaign_id("broadcast:start:42:extra", "start") is None
    assert _campaign_id("broadcast:cancel:42", "start") is None


def test_broadcast_button_url_requires_valid_https_without_userinfo():
    assert _valid_broadcast_url("https://example.com/lesson")
    assert not _valid_broadcast_url("http://example.com/lesson")
    assert not _valid_broadcast_url("https://user:secret@example.com/lesson")
    assert not _valid_broadcast_url("https://[broken")
    assert not _valid_broadcast_url("https://example.com:invalid")


def test_configured_admin_bypasses_membership_middleware(monkeypatch):
    async def fail_membership_check(_bot, _user_id):
        raise AssertionError("admin should bypass the membership check")

    async def run_test():
        from_user = User(id=123, is_bot=False, first_name="Admin")
        callback = CallbackQuery(
            id="callback",
            from_user=from_user,
            chat_instance="chat",
            data="admin:stats",
        )
        called = False

        async def handler(_event, _data):
            nonlocal called
            called = True
            return "handled"

        monkeypatch.setattr(
            "BOOKzMA.middlewares.membership.missing_channels", fail_membership_check
        )
        middleware = MembershipMiddleware(frozenset({123}))
        result = await middleware(
            handler,
            callback,
            {"event_from_user": from_user, "bot": object()},
        )
        assert result == "handled"
        assert called

    asyncio.run(run_test())


def test_non_admin_cannot_call_admin_stats_callback():
    async def run_test():
        answers = []

        async def answer(text, show_alert=False):
            answers.append((text, show_alert))

        callback = SimpleNamespace(
            from_user=SimpleNamespace(id=789),
            answer=answer,
        )
        settings = Settings(bot_token=SecretStr("test"), admin_telegram_ids="123")

        await on_admin_stats(callback, None, settings)

        assert answers == [("دسترسی نداری.", True)]

    asyncio.run(run_test())


def test_social_report_queue_requires_admin_and_renders_open_reports(monkeypatch):
    async def run_test():
        answers = []
        rendered = []
        repo_calls = []
        settings = Settings(bot_token=SecretStr("test"), admin_telegram_ids="123")

        async def list_reports(session, *, limit, offset):
            repo_calls.append((limit, offset))
            return []

        async def answer(text=None, show_alert=False):
            answers.append((text, show_alert))

        async def show(_event, text, markup):
            rendered.append((text, markup))

        monkeypatch.setattr("BOOKzMA.handlers.admin.social_reading.list_open_reports", list_reports)
        monkeypatch.setattr("BOOKzMA.handlers.admin.show", show)
        callback = SimpleNamespace(
            from_user=SimpleNamespace(id=123),
            data="admin:social:reports",
            answer=answer,
        )
        await on_social_reports(callback, object(), settings)
        assert repo_calls == [(8, 0)]
        assert rendered[0][0] == "⚑ صف گزارش‌های باز خالی است."

        denied = SimpleNamespace(
            from_user=SimpleNamespace(id=456),
            data="admin:social:reports",
            answer=answer,
        )
        await on_social_reports(denied, object(), settings)
        assert repo_calls == [(8, 0)]
        assert answers[-1] == ("دسترسی نداری.", True)

    asyncio.run(run_test())


def test_social_report_action_is_admin_authorized_and_records_moderator(monkeypatch):
    async def run_test():
        answers = []
        moderated = []
        commits = []
        rendered = []
        settings = Settings(bot_token=SecretStr("test"), admin_telegram_ids="123")

        async def moderate(session, report_id, reviewer_id, action):
            moderated.append((report_id, reviewer_id, action))
            return True

        async def list_reports(session, *, limit, offset):
            return []

        async def commit():
            commits.append(True)

        async def answer(text=None, show_alert=False):
            answers.append((text, show_alert))

        async def show(_event, text, markup):
            rendered.append((text, markup))

        monkeypatch.setattr("BOOKzMA.handlers.admin.social_reading.moderate_report", moderate)
        monkeypatch.setattr("BOOKzMA.handlers.admin.social_reading.list_open_reports", list_reports)
        monkeypatch.setattr("BOOKzMA.handlers.admin.show", show)
        callback = SimpleNamespace(
            from_user=SimpleNamespace(id=123),
            data="admin:social:report:action:hide_note:9:0",
            answer=answer,
        )
        await on_social_report_action(callback, SimpleNamespace(commit=commit), settings)
        assert moderated == [(9, 123, "hide_note")]
        assert commits == [True]
        assert answers == [("وضعیت گزارش به‌روزرسانی شد.", False)]
        assert rendered[0][0] == "⚑ صف گزارش‌های باز خالی است."

    asyncio.run(run_test())


def test_social_moderation_rejects_out_of_range_report_id(monkeypatch):
    async def run_test():
        answers = []
        settings = Settings(bot_token=SecretStr("test"), admin_telegram_ids="123")
        get_detail = AsyncMock()
        moderate = AsyncMock()
        monkeypatch.setattr("BOOKzMA.handlers.admin.social_reading.get_report_detail", get_detail)
        monkeypatch.setattr("BOOKzMA.handlers.admin.social_reading.moderate_report", moderate)

        async def answer(text=None, show_alert=False):
            answers.append((text, show_alert))

        detail_callback = SimpleNamespace(
            from_user=SimpleNamespace(id=123),
            data="admin:social:report:9999999999:0",
            answer=answer,
        )
        action_callback = SimpleNamespace(
            from_user=SimpleNamespace(id=123),
            data="admin:social:report:action:review:9999999999:0",
            answer=answer,
        )
        await on_social_report_action(action_callback, object(), settings)
        await on_social_report_detail(detail_callback, object(), settings)

        get_detail.assert_not_awaited()
        moderate.assert_not_awaited()
        assert answers == [(texts.INVALID_ACTION, True), (texts.INVALID_ACTION, True)]

    asyncio.run(run_test())


def test_admin_freeze_gift_previews_selected_habit_before_confirmation(monkeypatch):
    async def run_test():
        sent = []
        created = []
        settings = Settings(bot_token=SecretStr("test"), admin_telegram_ids="123")
        preview = SimpleNamespace(
            operation_id=9,
            habit="mesbak",
            requested_amount=2,
            recipients=5,
            units=6,
            capped=1,
            skipped=0,
        )

        async def create_preview(session, admin_id, habit, amount):
            created.append((admin_id, habit, amount))
            return preview

        async def answer(text, reply_markup=None):
            sent.append((text, reply_markup))

        async def get_data():
            return {"freeze_habit": "mesbak"}

        async def clear():
            return None

        async def commit():
            return None

        monkeypatch.setattr("BOOKzMA.handlers.admin.freeze_gifts.create_preview", create_preview)
        message = SimpleNamespace(
            from_user=SimpleNamespace(id=123),
            text="۲",
            answer=answer,
        )
        state = SimpleNamespace(get_data=get_data, clear=clear)
        await on_freeze_gift_amount(message, SimpleNamespace(commit=commit), state, settings)

        assert created == [(123, "mesbak", 2)]
        assert "اعلان برای کاربران ارسال نمی‌شود" in sent[0][0]
        assert sent[0][1].inline_keyboard[0][0].callback_data == "admin:freeze:confirm:9"

    asyncio.run(run_test())


def test_freeze_gift_confirmation_is_server_authorized_and_id_scoped(monkeypatch):
    async def run_test():
        calls = []
        answers = []
        settings = Settings(bot_token=SecretStr("test"), admin_telegram_ids="123")

        async def confirm(session, admin_id, operation_id, now):
            calls.append((admin_id, operation_id))
            return SimpleNamespace(
                status="completed",
                operation_id=operation_id,
                habit="reading",
                requested_amount=1,
                recipients=3,
                units=2,
                capped=1,
                skipped=0,
            )

        async def commit():
            return None

        async def answer(text=None, show_alert=False):
            answers.append((text, show_alert))

        monkeypatch.setattr("BOOKzMA.handlers.admin.freeze_gifts.confirm", confirm)
        callback = SimpleNamespace(
            from_user=SimpleNamespace(id=123),
            data="admin:freeze:confirm:7",
            answer=answer,
            message=None,
        )
        await on_freeze_gift_confirm(callback, SimpleNamespace(commit=commit), settings)
        assert calls == [(123, 7)]

        denied = SimpleNamespace(
            from_user=SimpleNamespace(id=456),
            data="admin:freeze:confirm:7",
            answer=answer,
            message=None,
        )
        await on_freeze_gift_confirm(denied, SimpleNamespace(commit=commit), settings)
        assert calls == [(123, 7)]
        assert answers[-1] == ("دسترسی نداری.", True)

    asyncio.run(run_test())


def test_show_ignores_unchanged_telegram_message(monkeypatch):
    async def reject_unchanged(self, *_args, **_kwargs):
        raise TelegramBadRequest(
            method=EditMessageText(chat_id=1, message_id=1, text="same"),
            message="Bad Request: message is not modified",
        )

    monkeypatch.setattr(Message, "edit_text", reject_unchanged)
    message = Message(
        message_id=1,
        date=datetime.now(timezone.utc),
        chat=Chat(id=1, type="private"),
        text="same",
    )
    callback = CallbackQuery(
        id="callback",
        from_user=User(id=123, is_bot=False, first_name="Admin"),
        chat_instance="chat",
        message=message,
    )
    markup = InlineKeyboardMarkup(inline_keyboard=[])

    asyncio.run(show(callback, "same", markup))
