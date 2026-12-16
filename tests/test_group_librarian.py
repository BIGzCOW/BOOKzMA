import asyncio
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as NS
from unittest.mock import ANY, AsyncMock, Mock

import pytest
from aiogram import Bot
from aiogram.types import CallbackQuery, Chat, Message, Update, User

from BOOKzMA import keyboards, texts
from BOOKzMA.handlers import group_librarian as glh
from BOOKzMA.middlewares.membership import MembershipMiddleware
from BOOKzMA.repositories.book_catalog import CatalogHit
from BOOKzMA.services import group_librarian as svc
from BOOKzMA.services.meilisearch import MeilisearchUnavailable, SearchResult

GROUP_ID = -100123


@pytest.fixture(autouse=True)
def fresh_librarian_state():
    svc.limiter.reset()
    svc.invalidate_snapshot()
    svc.invalidate_admin_cache()
    yield
    svc.limiter.reset()
    svc.invalidate_snapshot()
    svc.invalidate_admin_cache()


def group_row(**overrides):
    row = NS(
        chat_id=GROUP_ID,
        chat_type="supergroup",
        title="گروه کتاب",
        is_forum=False,
        lifecycle_status="present",
        bot_role="administrator",
        enabled=True,
        detection_mode="command",
        topic_mode="all",
        rate_profile="standard",
        results_format="full",
        config_link_hash=None,
        config_link_expires_at=None,
    )
    for key, value in overrides.items():
        setattr(row, key, value)
    return row


def hit(message_id=52):
    return CatalogHit(
        message_id=message_id,
        file_name="بوف کور.pdf",
        caption_preview="شاهکار هدایت",
        media_type="Document",
        mime_type="application/pdf",
        file_size=2048,
    )


# ---------------------------------------------------------------------------
# Pure detector
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text,expected",
    [
        ("کسی بوف کور رو داره؟", "بوف کور"),
        ("بوف کور رو داره", "بوف کور"),
        ("کتاب بوف کور", "بوف کور"),
        ("دنبال کتاب بوف کور", "بوف کور"),
        ("کسی کتاب بوف کور رو داره؟", "بوف کور"),
        ("سلام دوستان کسی بوف کور رو داره؟", "بوف کور"),
        ("آیا کسی بوف کور رو داره؟", "بوف کور"),
        ("بوف کور رو سراغ دارید؟", "بوف کور"),
        ("کسی از کتاب بوف کور خبر داره؟", "بوف کور"),
        ("کتاب بوف کور هست؟", "بوف کور"),
        ("کتابی به اسم بوف کور", "بوف کور"),
        ("بوف کور رو میخوام", "بوف کور"),
        ("میخوام کتاب بوف کور رو بخونم", "بوف کور"),
        ("looking for The Stranger", "the stranger"),
        ("does anyone have Dune", "dune"),
        ("كتاب بوف كور", "بوف کور"),  # Arabic ي/ك normalize
        ("کتاب نیم\u200cفاصله", "نیم فاصله"),  # ZWNJ normalizes to space
    ],
)
def test_detector_matches_explicit_requests(text, expected):
    assert svc.detect_query(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        None,
        "",
        "سلام دوستان",
        "امروز هوا خوبه",
        "/search بوف کور",
        "کتاب https://example.com",
        "کسی @someone رو داره؟",
        "کتاب t.me/BOOKzMA",
        "کتاب بوف کور\nیه خط دیگه",
        "کتاب x",
        "کتاب " + "واژه " * 13,
        " ".join(["واژه"] * 13) + " رو داره",
        "کتاب " + "x" * 130,
    ],
)
def test_detector_rejects_noise(text):
    assert svc.detect_query(text) is None


def test_librarian_command_names():
    assert svc.librarian_command("/search بوف کور") == "search"
    assert svc.librarian_command("/bookzma@BOOKzMA_bot") == "bookzma"
    assert svc.librarian_command("/librarian") is None
    assert svc.librarian_command("/start") is None
    assert svc.librarian_command("search") is None


def test_membership_exemption_predicate():
    group = NS(type="supergroup")
    private = NS(type="private")
    assert svc.is_librarian_event(NS(chat=group, text="/search بوف کور"))
    assert svc.is_librarian_event(NS(chat=group, text="/bookzma"))
    assert svc.is_librarian_event(NS(chat=group, data="gl:p:1:6", text=None))
    assert svc.is_librarian_event(NS(chat=group, text="کسی بوف کور رو داره؟"))
    assert svc.is_librarian_event(NS(chat=private, data="glcfg:toggle", text=None))
    assert svc.is_librarian_event(
        NS(chat=group, text=None, new_chat_members=[NS(id=42)])
    )
    assert svc.is_librarian_event(NS(chat=group, text=None, left_chat_member=NS(id=42)))
    assert svc.is_librarian_event(NS(chat=group, text=None, pinned_message=NS(message_id=1)))
    assert not svc.is_librarian_event(
        NS(chat=private, text=None, new_chat_members=[NS(id=42)])
    )
    assert not svc.is_librarian_event(NS(chat=private, text="کسی بوف کور رو داره؟"))
    assert svc.is_librarian_event(NS(chat=group, text="سلام دوستان"))
    assert svc.is_librarian_event(NS(chat=group, text="بوف کور"))
    assert svc.is_librarian_event(NS(chat=group, text="امروز هوا خوبه"))
    assert svc.is_librarian_event(NS(chat=group, data="unrelated:callback", text=None))
    assert not svc.is_librarian_event(NS(chat=private, text="/search بوف کور"))
    assert not svc.is_librarian_event(NS(chat=private, text="بوف کور"))


def test_middleware_group_join_service_message_skips_join_gate(monkeypatch):
    async def run_test():
        membership_check = AsyncMock(
            side_effect=AssertionError("group join service messages must skip the join gate")
        )
        monkeypatch.setattr(
            "BOOKzMA.middlewares.membership.missing_channels", membership_check
        )
        answers = []

        async def fake_answer(self, text=None, **_kwargs):
            answers.append(text)

        monkeypatch.setattr(Message, "answer", fake_answer)
        middleware = MembershipMiddleware()
        handled = AsyncMock(return_value="handled")
        joiner = User(id=42, is_bot=False, first_name="Ali")
        event = Message(
            message_id=1,
            date=datetime(2026, 12, 16, tzinfo=timezone.utc),
            chat=Chat(id=GROUP_ID, type="supergroup"),
            from_user=joiner,
            new_chat_members=[joiner],
        )
        result = await middleware(
            handled,
            event,
            {"event_from_user": joiner, "bot": object(), "session": object()},
        )
        assert result == "handled"
        handled.assert_awaited_once()
        membership_check.assert_not_awaited()
        assert answers == []

    asyncio.run(run_test())


@pytest.mark.parametrize("text", ["سلام دوستان", "بوف کور", "امروز هوا خوبه"])
def test_middleware_group_plain_message_skips_join_gate(monkeypatch, text):
    async def run_test():
        membership_check = AsyncMock(
            side_effect=AssertionError("group messages must skip the join gate")
        )
        monkeypatch.setattr(
            "BOOKzMA.middlewares.membership.missing_channels", membership_check
        )
        answers = []

        async def fake_answer(self, text=None, **_kwargs):
            answers.append(text)

        monkeypatch.setattr(Message, "answer", fake_answer)
        middleware = MembershipMiddleware()
        handled = AsyncMock(return_value="handled")
        sender = User(id=42, is_bot=False, first_name="Ali")
        event = Message(
            message_id=1,
            date=datetime(2026, 12, 16, tzinfo=timezone.utc),
            chat=Chat(id=GROUP_ID, type="supergroup"),
            from_user=sender,
            text=text,
        )
        result = await middleware(
            handled,
            event,
            {"event_from_user": sender, "bot": object(), "session": object()},
        )
        assert result == "handled"
        handled.assert_awaited_once()
        membership_check.assert_not_awaited()
        assert answers == []

    asyncio.run(run_test())


# ---------------------------------------------------------------------------
# Limiter, predicates, tokens
# ---------------------------------------------------------------------------


def test_limiter_windows_dedupe_and_notify_once():
    limiter = svc.LibrarianLimiter()
    profile = svc.rate_profile("calm")  # 3 user / 10 group per minute
    for index in range(3):
        assert limiter.check_search(-1, 7, profile, f"کتاب {index}").allowed
    blocked = limiter.check_search(-1, 7, profile, "کتاب دیگر")
    assert blocked.blocked and blocked.notify
    blocked_again = limiter.check_search(-1, 7, profile, "کتاب دیگرتر")
    assert blocked_again.blocked and not blocked_again.notify
    assert limiter.check_search(-2, 7, profile, "کتاب دیگر").allowed  # other group
    duplicate = limiter.check_search(-1, 7, profile, "کتاب 0")
    assert duplicate.duplicate and not duplicate.allowed


def test_limiter_group_and_callback_buckets():
    limiter = svc.LibrarianLimiter()
    profile = svc.RateProfile(100, 2, 1, 60)
    assert limiter.check_search(-1, 1, profile, "الف").allowed
    assert limiter.check_search(-1, 2, profile, "ب").allowed
    assert limiter.check_search(-1, 3, profile, "ج").blocked
    assert limiter.check_callback(-1, 1, profile).allowed
    assert limiter.check_callback(-1, 1, profile).blocked
    assert limiter.check_callback(-1, 2, profile).allowed


def test_topic_policy_matrix_and_effective_enabled():
    assert svc.is_topic_allowed(
        is_forum=True, thread_id=5, topic_mode="all", enabled_override=None
    )
    assert svc.is_topic_allowed(
        is_forum=True, thread_id=5, topic_mode="excluding", enabled_override=None
    )
    assert not svc.is_topic_allowed(
        is_forum=True, thread_id=5, topic_mode="selected", enabled_override=None
    )
    assert svc.is_topic_allowed(
        is_forum=True, thread_id=5, topic_mode="selected", enabled_override=True
    )
    assert not svc.is_topic_allowed(
        is_forum=True, thread_id=5, topic_mode="all", enabled_override=False
    )
    assert svc.is_topic_allowed(
        is_forum=False, thread_id=None, topic_mode="selected", enabled_override=None
    )
    enabled = svc.snapshot_from_row(group_row(enabled=True))
    removed = svc.snapshot_from_row(group_row(enabled=True, lifecycle_status="removed"))
    pending = svc.snapshot_from_row(group_row(enabled=False))
    assert enabled.effectively_enabled
    assert not removed.effectively_enabled
    assert not pending.effectively_enabled


def test_config_link_token_roundtrip():
    payload, digest = svc.create_config_link_token()
    assert svc.config_link_hash(payload) == digest
    assert svc.config_link_hash("glcfg_short") is None
    assert svc.config_link_hash(None) is None
    assert len(payload.encode()) <= 64


def test_keyboards_callbacks_fit_64_bytes():
    results = keyboards.group_librarian_results_kb(
        [(52, "بوف کور.pdf")], 123456789, offset=6, has_previous=True, has_next=True
    )
    detail = keyboards.group_librarian_detail_kb("https://t.me/BOOKzMA/52", 123456789)
    config = keyboards.group_librarian_config_kb(
        enabled=True, detection_mode="command", rate_profile="calm",
        topic_mode="all", is_forum=True,
    )
    for markup in (results, detail, config):
        for row in markup.inline_keyboard:
            for button in row:
                if button.callback_data:
                    assert len(button.callback_data.encode()) <= 64
    callbacks = {
        b.callback_data for row in results.inline_keyboard for b in row if b.callback_data
    }
    assert "gl:o:123456789:52" in callbacks
    assert "gl:p:123456789:12" in callbacks


def test_status_text_escapes_title_and_warns_about_privacy():
    text = texts.group_librarian_status(
        title="<b>گروه</b>",
        enabled=True,
        lifecycle_status="present",
        detection_mode="every_message",
        topic_mode="all",
        rate_profile="standard",
        bot_role="member",
        is_forum=False,
        known_topics=0,
    )
    assert "&lt;b&gt;گروه&lt;/b&gt;" in text
    assert "<b>گروه</b>" not in text
    assert texts.GL_PRIVACY_WARNING in text


def test_admin_dashboard_librarian_section_defaults():
    stats = {
        "users": 1, "starters": 1, "onboarded": 1, "starts_7d": 0, "starts_30d": 0,
        "dau": 0, "wau": 0, "mau": 0, "readers_7d": 0, "readers_30d": 0,
        "reading_days_7d": 0, "reading_days_30d": 0, "page_sessions_7d": 0,
        "pages_7d": 0, "page_counts_set_7d": 0, "active_books": 0, "finished_books": 0,
        "archived_books": 0, "books_added_7d": 0, "books_archived_7d": 0,
        "books_restored_7d": 0, "reminders": 0, "catalog_searches_7d": 0,
        "catalog_searches_30d": 0, "catalog_result_pages_7d": 0,
        "catalog_results_shown_7d": 0, "catalog_empty_searches_7d": 0,
        "catalog_books_added_7d": 0, "catalog_inline_searches_7d": 0,
        "catalog_inline_searches_30d": 0, "catalog_inline_results_shown_7d": 0,
        "catalog_inline_empty_searches_7d": 0, "catalog_downloads_succeeded_7d": 0,
        "catalog_downloads_failed_7d": 0, "support_tickets_open": 0,
        "support_tickets_7d": 0, "support_messages_7d": 0, "support_replies_7d": 0,
        "support_blocked_users": 0, "retention_d1": 0, "retention_d7": 0,
        "retention_d30": 0, "users_with_streak": 0, "max_current_streak": 0,
        "max_record_streak": 0, "streak_alerts_7d": 0, "comeback_users": 0,
        "mesbak_members": 0, "mesbak_active_7d": 0, "mesbak_active_30d": 0,
        "mesbak_completed_days_7d": 0, "mesbak_completion_rate_7d": 0,
        "freezes_used": 0, "mesbak_freezes_used": 0, "buddy_pairs_active": 0,
        "buddy_pairs_total": 0, "mesbak_buddy_pairs": 0, "mesbak_random_pairs": 0,
        "mesbak_random_waiting": 0, "badges_total": 0, "badge_holders": 0,
        "accounts_deleted": 0, "deletions_7d": 0, "inactive_30d": 0,
        "librarian_searches_7d": 5, "librarian_groups_enabled": 2,
    }
    report = texts.admin_dashboard(stats, [], group_top=[("گروه الف", 9)])
    assert "کتابدار گروه‌ها" in report
    assert "گروه الف" in report


# ---------------------------------------------------------------------------
# Dispatcher flow tests
# ---------------------------------------------------------------------------


@pytest.fixture
def telegram(monkeypatch):
    bot = Bot("123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi")
    replies = AsyncMock()
    monkeypatch.setattr(Message, "reply", replies)
    monkeypatch.setattr(Message, "answer", AsyncMock())
    monkeypatch.setattr(Message, "edit_text", AsyncMock())
    monkeypatch.setattr(CallbackQuery, "answer", AsyncMock())
    copy_message = AsyncMock()
    monkeypatch.setattr(Bot, "copy_message", copy_message)
    monkeypatch.setattr(
        Bot, "get_chat_member", AsyncMock(return_value=NS(status="administrator"))
    )
    monkeypatch.setattr(Bot, "get_me", AsyncMock(return_value=NS(username="BOOKzMA_bot")))
    yield bot, replies, copy_message
    asyncio.run(bot.session.close())


def _session():
    return NS(commit=AsyncMock(), rollback=AsyncMock(), expire_all=Mock())


def _settings():
    return NS(channel_catalog_channel_username="BOOKzMA")


def _message(text, *, user_id=11):
    return Message(
        message_id=10,
        date=datetime(2026, 12, 15, tzinfo=timezone.utc),
        chat=Chat(id=GROUP_ID, type="supergroup", title="گروه کتاب"),
        from_user=User(id=user_id, is_bot=False, first_name="خواننده"),
        text=text,
    )


def _callback(data, *, user_id=11, message_id=10):
    return CallbackQuery(
        id="cb-1",
        from_user=User(id=user_id, is_bot=False, first_name="خواننده"),
        chat_instance="synthetic",
        data=data,
        message=_message("screen", user_id=user_id),
    )


def _patch_repo(monkeypatch, row=None):
    row = row or group_row()
    monkeypatch.setattr(glh.gl_repo, "upsert_group_on_join", AsyncMock(return_value=row))
    monkeypatch.setattr(glh.gl_repo, "get_group", AsyncMock(return_value=row))
    monkeypatch.setattr(glh.gl_repo, "list_topics", AsyncMock(return_value=[]))
    monkeypatch.setattr(glh.gl_repo, "get_topic", AsyncMock(return_value=None))
    monkeypatch.setattr(glh.gl_repo, "observe_topic", AsyncMock())
    monkeypatch.setattr(glh.gl_repo, "set_topic_override", AsyncMock())
    monkeypatch.setattr(glh.gl_repo, "record_usage", AsyncMock())
    monkeypatch.setattr(
        glh.gl_repo, "create_session",
        AsyncMock(return_value=NS(id=42, chat_id=GROUP_ID, thread_id=None,
                                  owner_user_id=11, query="بوف کور", last_offset=0)),
    )
    monkeypatch.setattr(glh.gl_repo, "set_config_link", AsyncMock())
    monkeypatch.setattr(glh.gl_repo, "record_group_admin", AsyncMock())
    monkeypatch.setattr(glh.gl_repo, "list_admin_groups", AsyncMock(return_value=[]))
    return row


def test_search_command_renders_results_without_copying(bot_dispatcher, telegram, monkeypatch):
    bot, replies, copy_message = telegram
    _patch_repo(monkeypatch)
    search = AsyncMock(return_value=([hit()], False))
    monkeypatch.setattr(glh.book_catalog, "search", search)

    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=1, message=_message("/search بوف کور")),
            session=_session(), settings=_settings(),
        )
    )
    replies.assert_awaited_once()
    copy_message.assert_not_awaited()
    markup = replies.await_args.kwargs["reply_markup"]
    callbacks = {
        b.callback_data for row in markup.inline_keyboard for b in row if b.callback_data
    }
    assert "gl:o:42:52" in callbacks
    usage = glh.gl_repo.record_usage.await_args.kwargs
    assert usage["searches"] == 1 and usage["searches_with_results"] == 1


def test_search_disabled_group_notices_without_search(bot_dispatcher, telegram, monkeypatch):
    bot, replies, _copy = telegram
    _patch_repo(monkeypatch, row=group_row(enabled=False))
    search = AsyncMock()
    monkeypatch.setattr(glh.book_catalog, "search", search)

    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=1, message=_message("/search بوف کور")),
            session=_session(), settings=_settings(),
        )
    )
    replies.assert_awaited_once_with(texts.GL_DISABLED, reply_markup=None)
    search.assert_not_awaited()


def test_search_short_query_rejected(bot_dispatcher, telegram, monkeypatch):
    bot, replies, _copy = telegram
    _patch_repo(monkeypatch)
    search = AsyncMock()
    monkeypatch.setattr(glh.book_catalog, "search", search)

    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=1, message=_message("/search x")),
            session=_session(), settings=_settings(),
        )
    )
    replies.assert_awaited_once_with(texts.CATALOG_BAD_QUERY, reply_markup=None)
    search.assert_not_awaited()


def test_search_error_records_error_and_creates_no_session(
    bot_dispatcher, telegram, monkeypatch
):
    bot, replies, _copy = telegram
    _patch_repo(monkeypatch)
    monkeypatch.setattr(
        glh.book_catalog, "search",
        AsyncMock(side_effect=MeilisearchUnavailable("down")),
    )
    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=1, message=_message("/search بوف کور")),
            session=_session(), settings=_settings(),
        )
    )
    replies.assert_awaited_once_with(texts.CATALOG_SEARCH_FAILED, reply_markup=None)
    glh.gl_repo.create_session.assert_not_awaited()
    usage = glh.gl_repo.record_usage.await_args.kwargs
    assert usage["searches"] == 1 and usage["errors"] == 1


def _valid_session_row():
    return NS(
        id=42, chat_id=GROUP_ID, thread_id=None, owner_user_id=11,
        query="بوف کور", last_offset=0,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
    )


def test_pagination_owner_only(bot_dispatcher, telegram, monkeypatch):
    bot, _replies, _copy = telegram
    _patch_repo(monkeypatch)
    monkeypatch.setattr(glh.gl_repo, "get_session", AsyncMock(return_value=_valid_session_row()))
    search = AsyncMock()
    monkeypatch.setattr(glh.book_catalog, "search", search)

    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=1, callback_query=_callback("gl:p:42:6", user_id=99)),
            session=_session(), settings=_settings(),
        )
    )
    CallbackQuery.answer.assert_awaited_once_with(texts.GL_OWNER_ONLY, show_alert=True)
    search.assert_not_awaited()


def test_open_detail_is_link_only(bot_dispatcher, telegram, monkeypatch):
    bot, _replies, copy_message = telegram
    _patch_repo(monkeypatch)
    monkeypatch.setattr(glh.gl_repo, "get_session", AsyncMock(return_value=_valid_session_row()))
    entry = NS(message_id=52, file_name="بوف کور.pdf", caption_preview="شاهکار هدایت",
               file_size=10, mime_type="application/pdf")
    monkeypatch.setattr(glh.book_catalog, "get_entry", AsyncMock(return_value=entry))
    monkeypatch.setattr(glh.gl_repo, "record_selection", AsyncMock())

    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=1, callback_query=_callback("gl:o:42:52")),
            session=_session(), settings=_settings(),
        )
    )
    copy_message.assert_not_awaited()
    markup = Message.edit_text.await_args.kwargs["reply_markup"]
    urls = [b.url for row in markup.inline_keyboard for b in row if b.url]
    assert urls == ["https://t.me/BOOKzMA/52"]
    callbacks = {
        b.callback_data for row in markup.inline_keyboard for b in row if b.callback_data
    }
    assert callbacks == {"gl:back:42"}
    glh.gl_repo.record_selection.assert_awaited_once()


def test_expired_session_alerts(bot_dispatcher, telegram, monkeypatch):
    bot, _replies, _copy = telegram
    _patch_repo(monkeypatch)
    row = _valid_session_row()
    row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    monkeypatch.setattr(glh.gl_repo, "get_session", AsyncMock(return_value=row))
    monkeypatch.setattr(glh.gl_repo, "delete_session", AsyncMock())

    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=1, callback_query=_callback("gl:p:42:6")),
            session=_session(), settings=_settings(),
        )
    )
    CallbackQuery.answer.assert_awaited_once_with(texts.GL_SESSION_EXPIRED, show_alert=True)
    glh.gl_repo.delete_session.assert_awaited_once()


def test_librarian_command_admin_gets_config_link(bot_dispatcher, telegram, monkeypatch):
    bot, replies, _copy = telegram
    _patch_repo(monkeypatch)

    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=1, message=_message("/bookzma")),
            session=_session(), settings=_settings(),
        )
    )
    markup = replies.await_args.kwargs["reply_markup"]
    urls = [b.url for row in markup.inline_keyboard for b in row if b.url]
    assert urls and urls[0].startswith("https://t.me/BOOKzMA_bot?start=glcfg_")
    glh.gl_repo.set_config_link.assert_awaited_once()


def test_all_messages_mode_replies_only_on_detector_hits(
    bot_dispatcher, telegram, monkeypatch
):
    bot, replies, _copy = telegram
    _patch_repo(monkeypatch, row=group_row(detection_mode="all_messages"))
    monkeypatch.setattr(
        glh.book_catalog, "search", AsyncMock(return_value=([hit()], False))
    )

    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=1, message=_message("کسی بوف کور رو داره؟")),
            session=_session(), settings=_settings(),
        )
    )
    replies.assert_awaited_once()
    replies.reset_mock()
    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=2, message=_message("سلام دوستان، امروز چطورید؟")),
            session=_session(), settings=_settings(),
        )
    )
    replies.assert_not_awaited()


def test_command_mode_ignores_detector_text(bot_dispatcher, telegram, monkeypatch):
    bot, replies, _copy = telegram
    _patch_repo(monkeypatch, row=group_row(detection_mode="command"))
    search = AsyncMock(return_value=([hit()], False))
    monkeypatch.setattr(glh.book_catalog, "search", search)

    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=1, message=_message("کسی بوف کور رو داره؟")),
            session=_session(), settings=_settings(),
        )
    )
    replies.assert_not_awaited()
    search.assert_not_awaited()


# ---------------------------------------------------------------------------
# Private config (direct handler calls)
# ---------------------------------------------------------------------------


def _fake_state(data=None):
    return NS(
        get_data=AsyncMock(return_value=data or {}),
        update_data=AsyncMock(),
        set_state=AsyncMock(),
        clear=AsyncMock(),
    )


def _fake_bot(admin=True):
    return NS(
        id=999,
        get_chat_member=AsyncMock(return_value=NS(status="administrator" if admin else "member")),
        get_me=AsyncMock(return_value=NS(username="BOOKzMA_bot")),
    )


def test_config_toggle_requires_admin_and_flips_enabled(monkeypatch):
    monkeypatch.setattr(Message, "edit_text", AsyncMock())
    row = group_row(enabled=False)
    monkeypatch.setattr(glh.gl_repo, "get_group", AsyncMock(return_value=row))
    monkeypatch.setattr(glh.gl_repo, "list_topics", AsyncMock(return_value=[]))
    update = AsyncMock()
    monkeypatch.setattr(glh.gl_repo, "update_settings", update)
    monkeypatch.setattr(glh.gl_repo, "record_group_admin", AsyncMock())
    callback = NS(
        data="glcfg:toggle",
        from_user=NS(id=11),
        message=_message("config"),
        answer=AsyncMock(),
    )
    state = _fake_state({"librarian_group_id": GROUP_ID})
    asyncio.run(glh.on_config_toggle(callback, state, _session(), _fake_bot()))
    assert update.await_args.args[1:] == (GROUP_ID,)
    assert update.await_args.kwargs == {"enabled": True}


def test_config_toggle_denied_for_non_admin(monkeypatch):
    monkeypatch.setattr(
        glh.gl_repo, "get_group", AsyncMock(return_value=group_row(enabled=False))
    )
    update = AsyncMock()
    monkeypatch.setattr(glh.gl_repo, "update_settings", update)
    callback = NS(
        data="glcfg:toggle", from_user=NS(id=12),
        message=_message("config"), answer=AsyncMock(),
    )
    state = _fake_state({"librarian_group_id": GROUP_ID})
    asyncio.run(glh.on_config_toggle(callback, state, _session(), _fake_bot(admin=False)))
    callback.answer.assert_awaited_once_with(texts.GL_NOT_ADMIN, show_alert=True)
    update.assert_not_awaited()


def test_config_deeplink_expired_is_rejected(monkeypatch):
    monkeypatch.setattr(glh.gl_repo, "get_group_by_config_link_hash", AsyncMock(return_value=None))
    message = Message(
        message_id=10,
        date=datetime(2026, 12, 15, tzinfo=timezone.utc),
        chat=Chat(id=11, type="private"),
        from_user=User(id=11, is_bot=False, first_name="خواننده"),
        text="/start glcfg_",
    )
    answers = AsyncMock()
    monkeypatch.setattr(Message, "answer", answers)
    state = _fake_state()
    handled = asyncio.run(
        glh.handle_config_deeplink(
            message, _session(), state, _fake_bot(), "glcfg_" + "x" * 32
        )
    )
    assert handled is True
    answers.assert_awaited_once_with(texts.GL_CONFIG_LINK_EXPIRED)
    state.set_state.assert_not_awaited()


def test_bookzma_non_admin_gets_nothing(bot_dispatcher, telegram, monkeypatch):
    bot, replies, _copy = telegram
    _patch_repo(monkeypatch)
    monkeypatch.setattr(
        Bot, "get_chat_member", AsyncMock(return_value=NS(status="member"))
    )
    svc.invalidate_admin_cache()
    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=1, message=_message("/bookzma")),
            session=_session(), settings=_settings(),
        )
    )
    replies.assert_not_awaited()


def test_search_command_extracts_natural_phrase(bot_dispatcher, telegram, monkeypatch):
    bot, replies, _copy = telegram
    _patch_repo(monkeypatch)
    search = AsyncMock(return_value=([hit()], False))
    monkeypatch.setattr(glh.book_catalog, "search", search)
    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=1, message=_message("/search کسی بوف کور رو داره؟")),
            session=_session(), settings=_settings(),
        )
    )
    assert search.await_args.args[1] == "بوف کور"
    replies.assert_awaited_once()


def _topic_message(text, *, thread_id=7, is_topic_message=True, reply_to_text=None):
    chat = Chat(id=GROUP_ID, type="supergroup", title="گروه کتاب", is_forum=True)
    reply_to_message = None
    if reply_to_text is not None:
        reply_to_message = Message(
            message_id=5,
            date=datetime(2026, 12, 15, tzinfo=timezone.utc),
            chat=chat,
            from_user=User(id=99, is_bot=False, first_name="عضو"),
            text=reply_to_text,
            message_thread_id=thread_id,
        )
    return Message(
        message_id=20,
        date=datetime(2026, 12, 15, tzinfo=timezone.utc),
        chat=chat,
        from_user=User(id=11, is_bot=False, first_name="خواننده"),
        text=text,
        message_thread_id=thread_id,
        is_topic_message=is_topic_message,
        reply_to_message=reply_to_message,
    )


def _general_message(text):
    return _topic_message(text, thread_id=None, is_topic_message=False)


def test_every_message_mode_only_in_registered_topic(bot_dispatcher, telegram, monkeypatch):
    bot, replies, _copy = telegram
    row = group_row(detection_mode="every_message", is_forum=True)
    _patch_repo(monkeypatch, row=row)
    monkeypatch.setattr(
        glh.gl_repo, "get_topic",
        AsyncMock(return_value=NS(enabled_override=None, is_closed=False)),
    )
    monkeypatch.setattr(
        glh.book_catalog, "search", AsyncMock(return_value=([hit()], False))
    )
    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=1, message=_topic_message("درود")),
            session=_session(), settings=_settings(),
        )
    )
    replies.assert_awaited_once()
    replies.reset_mock()
    monkeypatch.setattr(glh.gl_repo, "get_topic", AsyncMock(return_value=None))
    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=2, message=_topic_message("سلام")),
            session=_session(), settings=_settings(),
        )
    )
    replies.assert_not_awaited()
    replies.reset_mock()
    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=3, message=_message("درود")),
            session=_session(), settings=_settings(),
        )
    )
    replies.assert_not_awaited()


def test_toggle_button_label_is_action():
    on_kb = keyboards.group_librarian_config_kb(
        enabled=True, detection_mode="command", rate_profile="calm",
        topic_mode="all", is_forum=False,
    )
    labels = {b.callback_data: b.text for row in on_kb.inline_keyboard for b in row}
    assert labels["glcfg:toggle"] == "🔴 خاموش‌کردن کتابدار"
    off_kb = keyboards.group_librarian_config_kb(
        enabled=False, detection_mode="every_message", rate_profile="open",
        topic_mode="all", is_forum=False,
    )
    labels = {b.callback_data: b.text for row in off_kb.inline_keyboard for b in row}
    assert labels["glcfg:toggle"] == "🟢 روشن‌کردن کتابدار"
    assert "glcfg:detect:every_message" in labels
    assert labels["glcfg:detect:all_messages"] == "دستور + عبارت آماده"
    assert "glcfg:detect:ready_only" in labels


def test_more_menu_shows_librarian_only_when_requested():
    texts_off = {
        b.text for row in keyboards.more_menu_kb().keyboard for b in row if b.text
    }
    texts_on = {
        b.text
        for row in keyboards.more_menu_kb(show_librarian=True).keyboard
        for b in row if b.text
    }
    assert keyboards.LIBRARIAN_MY_GROUPS_LABEL not in texts_off
    assert keyboards.LIBRARIAN_MY_GROUPS_LABEL in texts_on


def test_every_message_query_bounds():
    assert svc.every_message_query("درود") == "درود"
    assert svc.every_message_query("x" * 81) is None
    assert svc.every_message_query("/search درود") is None
    assert svc.every_message_query("درود @someone") is None


def test_open_profile_is_bounded():
    profile = svc.rate_profile("open")
    assert profile.group_searches_per_minute <= 40
    assert profile.user_searches_per_minute <= 10


def test_welcome_sent_only_on_first_join(monkeypatch):
    bot = NS(send_message=AsyncMock())
    monkeypatch.setattr(glh.gl_repo, "get_group", AsyncMock(return_value=None))
    monkeypatch.setattr(glh.gl_repo, "upsert_group_on_join", AsyncMock())
    event = NS(
        chat=NS(id=GROUP_ID, type="supergroup", title="گروه", is_forum=False),
        new_chat_member=NS(status="member"),
    )
    asyncio.run(glh.on_my_chat_member(event, _session(), bot))
    bot.send_message.assert_awaited_once_with(GROUP_ID, texts.GL_WELCOME)


def test_safe_answer_swallows_timed_out_query():
    from aiogram.exceptions import TelegramBadRequest

    callback = NS(
        answer=AsyncMock(
            side_effect=TelegramBadRequest(method="answer", message="query is too old")
        )
    )
    asyncio.run(glh._safe_answer(callback))
    asyncio.run(glh.on_gl_unknown(callback))


def test_general_topic_follows_group_policy_like_other_topics(
    bot_dispatcher, telegram, monkeypatch
):
    bot, replies, _copy = telegram
    row = group_row(detection_mode="all_messages", is_forum=True)
    _patch_repo(monkeypatch, row=row)
    monkeypatch.setattr(glh.gl_repo, "get_topic", AsyncMock(return_value=None))
    search = AsyncMock(return_value=([hit()], False))
    monkeypatch.setattr(glh.book_catalog, "search", search)
    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=1, message=_general_message("/search بوف کور")),
            session=_session(), settings=_settings(),
        )
    )
    replies.assert_awaited_once()
    search.assert_awaited_once()
    replies.reset_mock()
    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(
                update_id=2,
                message=_general_message("کسی شازده کوچولو رو داره؟"),
            ),
            session=_session(), settings=_settings(),
        )
    )
    replies.assert_awaited_once()
    search.assert_awaited()
    assert search.await_args.args[1] == "شازده کوچولو"


def test_general_topic_can_be_disabled_by_override(
    bot_dispatcher, telegram, monkeypatch
):
    bot, replies, _copy = telegram
    row = group_row(detection_mode="all_messages", is_forum=True)
    _patch_repo(monkeypatch, row=row)
    monkeypatch.setattr(
        glh.gl_repo, "get_topic",
        AsyncMock(return_value=NS(enabled_override=False, is_closed=False)),
    )
    search = AsyncMock(return_value=([hit()], False))
    monkeypatch.setattr(glh.book_catalog, "search", search)
    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=1, message=_general_message("/search بوف کور")),
            session=_session(), settings=_settings(),
        )
    )
    replies.assert_awaited_once_with(texts.GL_TOPIC_DISABLED, reply_markup=None)
    search.assert_not_awaited()
    replies.reset_mock()
    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=2, message=_general_message("کسی بوف کور رو داره؟")),
            session=_session(), settings=_settings(),
        )
    )
    replies.assert_not_awaited()
    search.assert_not_awaited()


def test_capture_in_general_topic_activates_it(bot_dispatcher, telegram, monkeypatch):
    bot, replies, _copy = telegram
    row = group_row(is_forum=True, topic_mode="selected")
    _patch_repo(monkeypatch, row=row)
    monkeypatch.setattr(
        Bot, "get_chat_member", AsyncMock(return_value=NS(status="administrator"))
    )
    svc.invalidate_admin_cache()
    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=1, message=_general_message("/bookzma capture")),
            session=_session(), settings=_settings(),
        )
    )
    glh.gl_repo.observe_topic.assert_awaited_once_with(ANY, GROUP_ID, 1, name=None)
    glh.gl_repo.set_topic_override.assert_awaited_once_with(ANY, GROUP_ID, 1, True)
    replies.assert_awaited_once_with(texts.GL_CAPTURE_OK, reply_markup=None)


def test_every_message_in_selected_topic_needs_activation(
    bot_dispatcher, telegram, monkeypatch
):
    bot, replies, _copy = telegram
    row = group_row(
        detection_mode="every_message", is_forum=True, topic_mode="selected"
    )
    _patch_repo(monkeypatch, row=row)
    monkeypatch.setattr(
        glh.gl_repo, "get_topic",
        AsyncMock(return_value=NS(enabled_override=True, is_closed=False)),
    )
    monkeypatch.setattr(
        glh.book_catalog, "search", AsyncMock(return_value=([hit()], False))
    )
    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=1, message=_topic_message("درود")),
            session=_session(), settings=_settings(),
        )
    )
    replies.assert_awaited_once()
    replies.reset_mock()
    monkeypatch.setattr(
        glh.gl_repo, "get_topic",
        AsyncMock(return_value=NS(enabled_override=None, is_closed=False)),
    )
    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=2, message=_topic_message("سلام")),
            session=_session(), settings=_settings(),
        )
    )
    replies.assert_not_awaited()


def test_every_message_uses_whole_phrase_not_extraction(
    bot_dispatcher, telegram, monkeypatch
):
    bot, replies, _copy = telegram
    row = group_row(detection_mode="every_message", is_forum=True)
    _patch_repo(monkeypatch, row=row)
    monkeypatch.setattr(
        glh.gl_repo, "get_topic",
        AsyncMock(return_value=NS(enabled_override=None, is_closed=False)),
    )
    search = AsyncMock(return_value=([hit()], False))
    monkeypatch.setattr(glh.book_catalog, "search", search)
    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=1, message=_topic_message("کتاب ۱۹۸۴ رو دارید؟")),
            session=_session(), settings=_settings(),
        )
    )
    assert search.await_args.args[1] == "کتاب 1984 رو دارید"
    replies.assert_awaited_once()


def test_search_command_in_every_mode_uses_whole_phrase(
    bot_dispatcher, telegram, monkeypatch
):
    bot, _replies, _copy = telegram
    _patch_repo(monkeypatch, row=group_row(detection_mode="every_message"))
    search = AsyncMock(return_value=([hit()], False))
    monkeypatch.setattr(glh.book_catalog, "search", search)
    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=1, message=_message("/search کتاب ۱۹۸۴ رو دارید؟")),
            session=_session(), settings=_settings(),
        )
    )
    assert search.await_args.args[1] == "کتاب 1984 رو دارید؟"


def test_all_messages_in_forum_topic_answers_without_capture(
    bot_dispatcher, telegram, monkeypatch
):
    bot, replies, _copy = telegram
    row = group_row(detection_mode="all_messages", is_forum=True)
    _patch_repo(monkeypatch, row=row)
    monkeypatch.setattr(glh.gl_repo, "get_topic", AsyncMock(return_value=None))
    search = AsyncMock(return_value=([hit()], False))
    monkeypatch.setattr(glh.book_catalog, "search", search)
    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=1, message=_topic_message("کسی بوف کور رو داره؟")),
            session=_session(), settings=_settings(),
        )
    )
    replies.assert_awaited_once()
    search.assert_awaited_once()


def test_every_message_in_non_forum_group_searches_plain_text(
    bot_dispatcher, telegram, monkeypatch
):
    bot, replies, _copy = telegram
    _patch_repo(monkeypatch, row=group_row(detection_mode="every_message"))
    search = AsyncMock(return_value=([hit()], False))
    monkeypatch.setattr(glh.book_catalog, "search", search)
    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=1, message=_message("درود بر تو")),
            session=_session(), settings=_settings(),
        )
    )
    search.assert_awaited_once()
    assert search.await_args.args[1] == "درود بر تو"
    replies.assert_awaited_once()


def test_detector_in_selected_topic_needs_activation(
    bot_dispatcher, telegram, monkeypatch
):
    bot, replies, _copy = telegram
    row = group_row(
        detection_mode="all_messages", is_forum=True, topic_mode="selected"
    )
    _patch_repo(monkeypatch, row=row)
    monkeypatch.setattr(
        glh.gl_repo, "get_topic",
        AsyncMock(return_value=NS(enabled_override=True, is_closed=False)),
    )
    monkeypatch.setattr(
        glh.book_catalog, "search", AsyncMock(return_value=([hit()], False))
    )
    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=1, message=_topic_message("کسی بوف کور رو داره؟")),
            session=_session(), settings=_settings(),
        )
    )
    replies.assert_awaited_once()
    replies.reset_mock()
    monkeypatch.setattr(
        glh.gl_repo, "get_topic",
        AsyncMock(return_value=NS(enabled_override=None, is_closed=False)),
    )
    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=2, message=_topic_message("کسی شازده کوچولو رو داره؟")),
            session=_session(), settings=_settings(),
        )
    )
    replies.assert_not_awaited()


def test_config_topic_toggle_creates_general_row(monkeypatch):
    monkeypatch.setattr(Message, "edit_text", AsyncMock())
    row = group_row(is_forum=True)
    monkeypatch.setattr(glh.gl_repo, "get_group", AsyncMock(return_value=row))
    monkeypatch.setattr(glh.gl_repo, "list_topics", AsyncMock(return_value=[]))
    monkeypatch.setattr(glh.gl_repo, "get_topic", AsyncMock(return_value=None))
    observe = AsyncMock()
    override = AsyncMock()
    monkeypatch.setattr(glh.gl_repo, "observe_topic", observe)
    monkeypatch.setattr(glh.gl_repo, "set_topic_override", override)
    callback = NS(
        data="glcfg:topic:1",
        from_user=NS(id=11),
        message=_message("config"),
        answer=AsyncMock(),
    )
    state = _fake_state({"librarian_group_id": GROUP_ID})
    asyncio.run(glh.on_config_topic_toggle(callback, state, _session(), _fake_bot()))
    observe.assert_awaited_once_with(ANY, GROUP_ID, 1)
    override.assert_awaited_once_with(ANY, GROUP_ID, 1, True)


def test_ambient_detector_duplicate_replies_hint(bot_dispatcher, telegram, monkeypatch):
    bot, replies, _copy = telegram
    row = group_row(detection_mode="all_messages", is_forum=True)
    _patch_repo(monkeypatch, row=row)
    search = AsyncMock(return_value=([hit()], False))
    monkeypatch.setattr(glh.book_catalog, "search", search)
    phrase = "کسی بوکمارک طلایی رو داره؟"
    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=1, message=_topic_message(phrase)),
            session=_session(), settings=_settings(),
        )
    )
    replies.assert_awaited_once()
    replies.reset_mock()
    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=2, message=_topic_message(phrase)),
            session=_session(), settings=_settings(),
        )
    )
    replies.assert_awaited_once_with(texts.GL_DUPE_HINT, reply_markup=None)
    search.assert_awaited_once()


def test_ambient_detector_rate_blocked_replies_once(
    bot_dispatcher, telegram, monkeypatch
):
    bot, replies, _copy = telegram
    row = group_row(detection_mode="all_messages", is_forum=True)
    _patch_repo(monkeypatch, row=row)
    search = AsyncMock(return_value=([hit()], False))
    monkeypatch.setattr(glh.book_catalog, "search", search)
    names = ["آلفا", "بتا", "گاما", "دلتا", "اپسیلون", "زتا"]
    for index, name in enumerate(names):
        asyncio.run(
            bot_dispatcher.feed_update(
                bot,
                Update(
                    update_id=index + 1,
                    message=_topic_message(f"کسی {name} رو داره؟"),
                ),
                session=_session(), settings=_settings(),
            )
        )
        replies.assert_awaited_once()
        replies.reset_mock()
    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=99, message=_topic_message("کسی اتا رو داره؟")),
            session=_session(), settings=_settings(),
        )
    )
    replies.assert_awaited_once_with(texts.GL_RATE_LIMITED, reply_markup=None)


def test_results_text_header_shows_total_and_page():
    text = glh._results_text("بوف کور", 6, [hit()], 13)
    assert text.startswith("📊 ۱۳ نتیجه · صفحهٔ ۲ از ۳")


def test_results_text_summary_hides_caption_and_hint():
    text = glh._results_text("بوف کور", 0, [hit()], 13, page_size=3, summary=True)
    assert text.startswith("📊 ۱۳ نتیجه · صفحهٔ ۱ از ۵")
    assert "بوف کور.pdf" in text
    assert "شاهکار هدایت" not in text
    assert texts.GL_OWNER_HINT not in text


def test_results_text_full_keeps_caption_and_hint():
    text = glh._results_text("بوف کور", 0, [hit()], 13)
    assert "شاهکار هدایت" in text
    assert texts.GL_OWNER_HINT in text


def test_results_text_full_separates_items_with_dashes():
    text = glh._results_text("بوف کور", 0, [hit(52), hit(53)], 13)
    assert text.count("\n-----\n") == 1
    first_block, second_block = text.split("\n-----\n")
    assert "شاهکار هدایت" in first_block
    assert "شاهکار هدایت" in second_block


def test_results_text_summary_has_no_item_separator():
    text = glh._results_text(
        "بوف کور", 0, [hit(52), hit(53)], 13, page_size=3, summary=True
    )
    assert "-----" not in text


def test_summary_search_uses_limit_3_and_clean_list(bot_dispatcher, telegram, monkeypatch):
    bot, replies, _copy = telegram
    _patch_repo(monkeypatch, row=group_row(results_format="summary"))
    search = AsyncMock(return_value=SearchResult([hit()], True, 13))
    monkeypatch.setattr(glh.book_catalog, "search", search)
    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=1, message=_message("/search بوف کور")),
            session=_session(), settings=_settings(),
        )
    )
    replies.assert_awaited_once()
    assert search.await_args.kwargs["limit"] == 3
    text = replies.await_args.args[0]
    assert text.startswith("📊 ۱۳ نتیجه · صفحهٔ ۱ از ۵")
    assert "شاهکار هدایت" not in text
    assert texts.GL_OWNER_HINT not in text
    markup = replies.await_args.kwargs["reply_markup"]
    callbacks = {
        b.callback_data for row in markup.inline_keyboard for b in row if b.callback_data
    }
    assert "gl:p:42:3" in callbacks


def test_full_search_keeps_limit_6_and_hint(bot_dispatcher, telegram, monkeypatch):
    bot, replies, _copy = telegram
    _patch_repo(monkeypatch)
    search = AsyncMock(return_value=SearchResult([hit()], True, 13))
    monkeypatch.setattr(glh.book_catalog, "search", search)
    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=1, message=_message("/search بوف کور")),
            session=_session(), settings=_settings(),
        )
    )
    replies.assert_awaited_once()
    assert search.await_args.kwargs["limit"] == 6
    text = replies.await_args.args[0]
    assert text.startswith("📊 ۱۳ نتیجه · صفحهٔ ۱ از ۳")
    assert "شاهکار هدایت" in text
    assert texts.GL_OWNER_HINT in text


def test_config_keyboard_marks_results_format():
    summary_kb = keyboards.group_librarian_config_kb(
        enabled=True, detection_mode="command", rate_profile="calm",
        topic_mode="all", is_forum=False, results_format="summary",
    )
    labels = {b.callback_data: b.text for row in summary_kb.inline_keyboard for b in row}
    assert labels["glcfg:fmt:summary"].startswith("✅")
    assert not labels["glcfg:fmt:full"].startswith("✅")
    full_kb = keyboards.group_librarian_config_kb(
        enabled=True, detection_mode="command", rate_profile="calm",
        topic_mode="all", is_forum=False,
    )
    labels = {b.callback_data: b.text for row in full_kb.inline_keyboard for b in row}
    assert labels["glcfg:fmt:full"].startswith("✅")
    assert not labels["glcfg:fmt:summary"].startswith("✅")


def test_config_results_format_handler_sets_setting(monkeypatch):
    _patch_repo(monkeypatch, row=group_row())
    update_settings = AsyncMock()
    monkeypatch.setattr(glh.gl_repo, "update_settings", update_settings)
    monkeypatch.setattr(glh.svc, "is_group_admin", AsyncMock(return_value=True))
    monkeypatch.setattr(glh, "show", AsyncMock())
    state = NS(get_data=AsyncMock(return_value={"librarian_group_id": GROUP_ID}))
    callback = NS(
        data="glcfg:fmt:summary",
        from_user=NS(id=11),
        message=_message("screen"),
        answer=AsyncMock(),
    )
    asyncio.run(
        glh.on_config_results_format(callback, state, _session(), NS())
    )
    update_settings.assert_awaited_once_with(ANY, GROUP_ID, results_format="summary")


def test_config_results_format_handler_rejects_unknown(monkeypatch):
    _patch_repo(monkeypatch, row=group_row())
    update_settings = AsyncMock()
    monkeypatch.setattr(glh.gl_repo, "update_settings", update_settings)
    state = NS(get_data=AsyncMock(return_value={"librarian_group_id": GROUP_ID}))
    callback = NS(
        data="glcfg:fmt:bogus",
        from_user=NS(id=11),
        message=_message("screen"),
        answer=AsyncMock(),
    )
    asyncio.run(
        glh.on_config_results_format(callback, state, _session(), NS())
    )
    update_settings.assert_not_awaited()
    assert callback.answer.await_args.kwargs.get("show_alert") is True


def test_search_page_header_on_first_page(bot_dispatcher, telegram, monkeypatch):
    bot, replies, _copy = telegram
    _patch_repo(monkeypatch)
    monkeypatch.setattr(
        glh.book_catalog, "search",
        AsyncMock(return_value=SearchResult([hit()], False, 1)),
    )
    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=1, message=_message("/search بوف کور")),
            session=_session(), settings=_settings(),
        )
    )
    replies.assert_awaited_once()
    assert replies.await_args.args[0].startswith("📊 ۱ نتیجه · صفحهٔ ۱ از ۱")


def test_book_catalog_search_preserves_total_hits():
    fake_client = NS(
        search=AsyncMock(
            return_value=SearchResult([{"id": 5, "file_name": "x.pdf"}], False, 42)
        )
    )
    result = asyncio.run(
        glh.book_catalog.search(
            _session(), "بوف کور", offset=0, limit=6, meilisearch=fake_client
        )
    )
    hits, has_next = result
    assert len(hits) == 1 and has_next is False
    assert result.total_hits == 42


def test_detector_reply_in_named_topic_answers(bot_dispatcher, telegram, monkeypatch):
    bot, replies, _copy = telegram
    row = group_row(
        detection_mode="all_messages", is_forum=True, topic_mode="selected"
    )
    _patch_repo(monkeypatch, row=row)
    monkeypatch.setattr(
        glh.gl_repo, "get_topic",
        AsyncMock(return_value=NS(enabled_override=True, is_closed=False)),
    )
    search = AsyncMock(return_value=([hit()], False))
    monkeypatch.setattr(glh.book_catalog, "search", search)
    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(
                update_id=1,
                message=_topic_message(
                    "کسی بوف کور رو داره؟", reply_to_text="سلام بچه‌ها"
                ),
            ),
            session=_session(), settings=_settings(),
        )
    )
    search.assert_awaited_once()
    replies.assert_awaited_once()


def test_every_message_reply_in_named_topic_answers(
    bot_dispatcher, telegram, monkeypatch
):
    bot, replies, _copy = telegram
    row = group_row(detection_mode="every_message", is_forum=True)
    _patch_repo(monkeypatch, row=row)
    monkeypatch.setattr(
        glh.gl_repo, "get_topic",
        AsyncMock(return_value=NS(enabled_override=True, is_closed=False)),
    )
    search = AsyncMock(return_value=([hit()], False))
    monkeypatch.setattr(glh.book_catalog, "search", search)
    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(
                update_id=1,
                message=_topic_message("درود", reply_to_text="صبح بخیر"),
            ),
            session=_session(), settings=_settings(),
        )
    )
    search.assert_awaited_once()
    replies.assert_awaited_once()


# ---------------------------------------------------------------------------
# New ready-phrase detector cases (GL-03)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text,expected",
    [
        ("کتاب‌های هزار و یک spun", "هزار و یک spun"),
        ("کتاب‌های جورج", "جورج"),
        ("کتاب های داستایفسکی", "داستایفسکی"),
        ("آیا کتاب ۱۹۸۴ موجوده؟", "1984"),
        ("دنبال کتاب شازده کوچولو می‌گردم", "شازده کوچولو"),
        ("کسی نسخه‌ای از کتاب ۱۹۸۴ داره؟", "1984"),
        ("نسخه‌ای از شازده کوچولو دارید؟", "شازده کوچولو"),
        ("برای کتاب شازده کوچولو دنبال فایل می‌گردم", "شازده کوچولو"),
        ("کتاب هزار و یک spun رو می‌خوام", "هزار و یک spun"),
        ("کسی هزار و یک spun رو داره؟", "هزار و یک spun"),
    ],
)
def test_detector_new_ready_phrase_cases(text, expected):
    assert svc.detect_query(text) == expected


def test_detector_rejects_statements_and_generic():
    assert svc.detect_query("امروز کتاب خیلی خوبی خوندم.") is None
    assert svc.detect_query("کتاب x") is None
    assert svc.detect_query("کتابی") is None


# ---------------------------------------------------------------------------
# New detection mode: ready_only (GL-01)
# ---------------------------------------------------------------------------


def test_librarian_group_default_detection_mode_is_ready_only():
    from BOOKzMA.db.models import LibrarianGroup

    c = LibrarianGroup.__table__.c.detection_mode
    assert c.default.arg == "ready_only"
    assert str(c.server_default.arg) == "ready_only"


def test_search_command_disabled_in_ready_only_mode(bot_dispatcher, telegram, monkeypatch):
    bot, replies, _copy = telegram
    _patch_repo(monkeypatch, row=group_row(detection_mode="ready_only", enabled=True))
    search = AsyncMock()
    monkeypatch.setattr(glh.book_catalog, "search", search)
    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=1, message=_message("/search بوف Corwin")),
            session=_session(),
            settings=_settings(),
        )
    )
    replies.assert_awaited_once()
    expected = texts.group_librarian_help(detection_mode="ready_only", enabled=True)
    assert expected in replies.await_args.args[0]
    search.assert_not_awaited()


def test_search_empty_query_guide_in_active_mode(bot_dispatcher, telegram, monkeypatch):
    bot, replies, _copy = telegram
    _patch_repo(monkeypatch, row=group_row(detection_mode="command", enabled=True))
    search = AsyncMock()
    monkeypatch.setattr(glh.book_catalog, "search", search)
    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=1, message=_message("/search")),
            session=_session(),
            settings=_settings(),
        )
    )
    replies.assert_awaited_once()
    assert texts.GL_SEARCH_EMPTY_GUIDE in replies.await_args.args[0]
    search.assert_not_awaited()


def test_group_help_ready_only_mode(bot_dispatcher, telegram, monkeypatch):
    bot, replies, _copy = telegram
    _patch_repo(monkeypatch, row=group_row(detection_mode="ready_only", enabled=True))
    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=1, message=_message("/help")),
            session=_session(),
            settings=_settings(),
        )
    )
    replies.assert_awaited_once()
    text = replies.await_args.args[0]
    assert "/search" in text
    assert "کتاب هزار و یک شب" in text
    assert "کسی کتاب هزار و یک شب رو داره؟" in text


def test_group_help_standalone_kelmat(bot_dispatcher, telegram, monkeypatch):
    bot, replies, _copy = telegram
    _patch_repo(monkeypatch, row=group_row(detection_mode="command", enabled=True))
    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=1, message=_message("کمک")),
            session=_session(),
            settings=_settings(),
        )
    )
    replies.assert_awaited_once()
    assert "/search" in replies.await_args.args[0]


# ---------------------------------------------------------------------------
# Reply to this bot (GL-04)
# ---------------------------------------------------------------------------


def _reply_message(text, *, reply_from_user):
    return Message(
        message_id=10,
        date=datetime(2026, 12, 15, tzinfo=timezone.utc),
        chat=Chat(id=GROUP_ID, type="supergroup", title="گروه کتاب"),
        from_user=User(id=11, is_bot=False, first_name="خواننده"),
        text=text,
        reply_to_message=Message(
            message_id=5,
            date=datetime(2026, 12, 15, tzinfo=timezone.utc),
            chat=Chat(id=GROUP_ID, type="supergroup", title="گروه کتاب"),
            from_user=reply_from_user,
            text="پیشنوم",
        ),
    )


def test_reply_to_our_bot_triggers_search(bot_dispatcher, telegram, monkeypatch):
    bot, replies, _copy = telegram
    _patch_repo(monkeypatch, row=group_row(detection_mode="all_messages", enabled=True))
    search = AsyncMock(return_value=([hit()], False))
    monkeypatch.setattr(glh.book_catalog, "search", search)
    msg = _reply_message(
        "کتاب بوف Corwin",
        reply_from_user=User(id=123456, is_bot=True, first_name="Bot"),
    )
    asyncio.run(
        bot_dispatcher.feed_update(
            bot, Update(update_id=1, message=msg),
            session=_session(), settings=_settings(),
        )
    )
    search.assert_awaited_once()
    replies.assert_awaited_once()


def test_reply_to_other_bot_is_rejected(bot_dispatcher, telegram, monkeypatch):
    bot, replies, _copy = telegram
    _patch_repo(monkeypatch, row=group_row(detection_mode="all_messages", enabled=True))
    search = AsyncMock(return_value=([hit()], False))
    monkeypatch.setattr(glh.book_catalog, "search", search)
    msg = _reply_message(
        "کتاب بوف Corwin",
        reply_from_user=User(id=999, is_bot=True, first_name="ربات دیگر"),
    )
    asyncio.run(
        bot_dispatcher.feed_update(
            bot, Update(update_id=1, message=msg),
            session=_session(), settings=_settings(),
        )
    )
    search.assert_not_awaited()
    replies.assert_not_awaited()


def test_reply_to_our_bot_without_pattern_still_searches(
    bot_dispatcher, telegram, monkeypatch
):
    # Reply text "بینوایان" matches no ready-phrase pattern, so detect_query is
    # None; replying to our own bot in ready_only mode must still search with
    # the whole reply text.
    bot, replies, _copy = telegram
    _patch_repo(monkeypatch, row=group_row(detection_mode="ready_only", enabled=True))
    search = AsyncMock(return_value=([hit()], False))
    monkeypatch.setattr(glh.book_catalog, "search", search)
    msg = _reply_message(
        "بینوایان",
        reply_from_user=User(id=123456, is_bot=True, first_name="Bot"),
    )
    asyncio.run(
        bot_dispatcher.feed_update(
            bot, Update(update_id=1, message=msg),
            session=_session(), settings=_settings(),
        )
    )
    search.assert_awaited_once()
    assert search.await_args.args[1] == "بینوایان"
    replies.assert_awaited_once()


# ---------------------------------------------------------------------------
# Welcome message: new vs returning group (GL-06)
# ---------------------------------------------------------------------------


def test_welcome_new_group(monkeypatch):
    bot = NS(send_message=AsyncMock())
    monkeypatch.setattr(glh.gl_repo, "get_group", AsyncMock(return_value=None))
    monkeypatch.setattr(glh.gl_repo, "upsert_group_on_join", AsyncMock())
    event = NS(
        chat=NS(id=GROUP_ID, type="supergroup", title="گروه جدید", is_forum=False),
        new_chat_member=NS(status="member"),
    )
    asyncio.run(glh.on_my_chat_member(event, _session(), bot))
    bot.send_message.assert_awaited_once_with(GROUP_ID, texts.GL_WELCOME)


def test_welcome_returning_group_active(monkeypatch):
    bot = NS(send_message=AsyncMock())
    existing = NS(enabled=True, lifecycle_status="removed")
    monkeypatch.setattr(glh.gl_repo, "get_group", AsyncMock(return_value=existing))
    monkeypatch.setattr(glh.gl_repo, "upsert_group_on_join", AsyncMock())
    event = NS(
        chat=NS(id=GROUP_ID, type="supergroup", title="گروه", is_forum=False),
        new_chat_member=NS(status="member"),
    )
    asyncio.run(glh.on_my_chat_member(event, _session(), bot))
    bot.send_message.assert_awaited_once_with(GROUP_ID, texts.GL_WELCOME_BACK_ACTIVE)


def test_welcome_returning_group_disabled(monkeypatch):
    bot = NS(send_message=AsyncMock())
    existing = NS(enabled=False, lifecycle_status="removed")
    monkeypatch.setattr(glh.gl_repo, "get_group", AsyncMock(return_value=existing))
    monkeypatch.setattr(glh.gl_repo, "upsert_group_on_join", AsyncMock())
    event = NS(
        chat=NS(id=GROUP_ID, type="supergroup", title="گروه", is_forum=False),
        new_chat_member=NS(status="member"),
    )
    asyncio.run(glh.on_my_chat_member(event, _session(), bot))
    bot.send_message.assert_awaited_once_with(GROUP_ID, texts.GL_WELCOME_BACK_DISABLED)


# ---------------------------------------------------------------------------
# Many-results suggestion (GL-01)
# ---------------------------------------------------------------------------


def test_search_many_results_shows_suggestion(bot_dispatcher, telegram, monkeypatch):
    bot, replies, _copy = telegram
    _patch_repo(monkeypatch, row=group_row(detection_mode="command", enabled=True))
    search = AsyncMock(return_value=SearchResult([hit()], True, 3005))
    monkeypatch.setattr(glh.book_catalog, "search", search)
    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=1, message=_message("/search بوف کور")),
            session=_session(), settings=_settings(),
        )
    )
    replies.assert_awaited_once()
    text = replies.await_args.args[0]
    assert "نتایج جست‌وجوی این عبارت خیلی زیاده" in text
    markup = replies.await_args.kwargs["reply_markup"]
    callbacks = {
        b.callback_data for row in markup.inline_keyboard for b in row if b.callback_data
    }
    assert any(cb and cb.startswith("gl:all:") for cb in callbacks)
    search.assert_awaited_once()


def test_search_many_results_few_results_no_suggestion(
    bot_dispatcher, telegram, monkeypatch
):
    bot, replies, _copy = telegram
    _patch_repo(monkeypatch, row=group_row(detection_mode="command", enabled=True))
    search = AsyncMock(return_value=SearchResult([hit()], False, 3))
    monkeypatch.setattr(glh.book_catalog, "search", search)
    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=1, message=_message("/search بوف کور")),
            session=_session(), settings=_settings(),
        )
    )
    replies.assert_awaited_once()
    text = replies.await_args.args[0]
    assert "نتایج جست‌وجو این عبارت خیلی زیاده" not in text
    markup = replies.await_args.kwargs["reply_markup"]
    callbacks = {
        b.callback_data for row in markup.inline_keyboard for b in row if b.callback_data
    }
    assert not any(cb and cb.startswith("gl:all:") for cb in callbacks)


def test_gl_all_callback_shows_results(bot_dispatcher, telegram, monkeypatch):
    bot, replies, _copy = telegram
    row = group_row(detection_mode="command", enabled=True)
    _patch_repo(monkeypatch, row=row)
    monkeypatch.setattr(
        glh.gl_repo, "get_session", AsyncMock(return_value=_valid_session_row())
    )
    monkeypatch.setattr(glh.gl_repo, "touch_session_offset", AsyncMock())
    search = AsyncMock(return_value=SearchResult([hit()], True, 3005))
    monkeypatch.setattr(glh.book_catalog, "search", search)

    # First search triggers suggestion
    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=1, message=_message("/search بوف کور")),
            session=_session(), settings=_settings(),
        )
    )
    replies.assert_awaited_once()
    markup = replies.await_args.kwargs["reply_markup"]
    all_cb = [
        b.callback_data
        for row_kb in markup.inline_keyboard
        for b in row_kb
        if b.callback_data and b.callback_data.startswith("gl:all:")
    ][0]

    # Click "نمایش همه نتایج"
    replies.reset_mock()
    search.reset_mock()
    cb = CallbackQuery(
        id="cb-all",
        from_user=User(id=11, is_bot=False, first_name="خواننده"),
        chat_instance="synthetic",
        data=all_cb,
        message=_message("screen"),
    )
    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=2, callback_query=cb),
            session=_session(), settings=_settings(),
        )
    )
    search.assert_awaited_once()


# ---------------------------------------------------------------------------
# Capture with topic name
# ---------------------------------------------------------------------------


def test_capture_stores_existing_topic_name(bot_dispatcher, telegram, monkeypatch):
    bot, replies, _copy = telegram
    existing_topic = NS(thread_id=7, name="تاپیک étroit", enabled_override=None)
    row = group_row(is_forum=True, topic_mode="selected")
    _patch_repo(monkeypatch, row=row)
    monkeypatch.setattr(
        glh.gl_repo, "get_topic", AsyncMock(return_value=existing_topic)
    )
    monkeypatch.setattr(
        Bot, "get_chat_member", AsyncMock(return_value=NS(status="administrator"))
    )
    svc.invalidate_admin_cache()
    msg = Message(
        message_id=10,
        date=datetime(2026, 12, 15, tzinfo=timezone.utc),
        chat=Chat(id=GROUP_ID, type="supergroup", title="گروه کتاب", is_forum=True),
        from_user=User(id=11, is_bot=False, first_name="خواننده"),
        text="/bookzma capture",
        message_thread_id=7,
    )
    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=1, message=msg),
            session=_session(), settings=_settings(),
        )
    )
    glh.gl_repo.observe_topic.assert_awaited_once_with(
        ANY, GROUP_ID, 7, name="تاپیک étroit"
    )


# ---------------------------------------------------------------------------
# /help for all four modes
# ---------------------------------------------------------------------------


def test_group_help_command_mode(bot_dispatcher, telegram, monkeypatch):
    bot, replies, _copy = telegram
    _patch_repo(monkeypatch, row=group_row(detection_mode="command", enabled=True))
    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=1, message=_message("/help")),
            session=_session(), settings=_settings(),
        )
    )
    replies.assert_awaited_once()
    text = replies.await_args.args[0]
    assert "/search" in text
    assert "هزار و یک شب" in text


def test_group_help_all_messages_mode(bot_dispatcher, telegram, monkeypatch):
    bot, replies, _copy = telegram
    _patch_repo(monkeypatch, row=group_row(detection_mode="all_messages", enabled=True))
    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=1, message=_message("/help")),
            session=_session(), settings=_settings(),
        )
    )
    replies.assert_awaited_once()
    text = replies.await_args.args[0]
    assert "/search" in text
    assert "جملهٔ آماده" in text
    assert "کتاب هزار و یک شب" in text
    assert "کسی کتاب ۱۹۸۴ رو داره؟" in text


def test_group_help_every_message_mode(bot_dispatcher, telegram, monkeypatch):
    bot, replies, _copy = telegram
    _patch_repo(monkeypatch, row=group_row(detection_mode="every_message", enabled=True))
    asyncio.run(
        bot_dispatcher.feed_update(
            bot,
            Update(update_id=1, message=_message("/help")),
            session=_session(), settings=_settings(),
        )
    )
    replies.assert_awaited_once()
    text = replies.await_args.args[0]
    assert "هر پیام متنی کوتاه" in text
    assert "هزار و یک شب" in text
    assert "کتاب داستایفسکی" in text


# ---------------------------------------------------------------------------
# Welcome message for forum group
# ---------------------------------------------------------------------------


def test_welcome_new_forum_group(monkeypatch):
    bot = NS(send_message=AsyncMock())
    monkeypatch.setattr(glh.gl_repo, "get_group", AsyncMock(return_value=None))
    monkeypatch.setattr(glh.gl_repo, "upsert_group_on_join", AsyncMock())
    event = NS(
        chat=NS(
            id=GROUP_ID, type="supergroup", title="گروه فروم", is_forum=True
        ),
        new_chat_member=NS(status="member"),
    )
    asyncio.run(glh.on_my_chat_member(event, _session(), bot))
    bot.send_message.assert_awaited_once()
    args = bot.send_message.await_args
    assert args.args[0] == GROUP_ID
    assert texts.GL_WELCOME_FORUM_CAPTURE in args.args[1]
