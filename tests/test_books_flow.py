import asyncio
from datetime import date, datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import (
    CallbackQuery,
    Chat,
    InlineQuery,
    InlineQueryResultArticle,
    Message,
    ReplyParameters,
    Update,
    User,
)

from BOOKzMA import keyboards, texts
from BOOKzMA.config import Settings
from BOOKzMA.handlers import books, catalog, common, profile, social_reading
from BOOKzMA.handlers.account import DeleteAccount
from BOOKzMA.handlers.admin import NewBroadcast
from BOOKzMA.handlers.mesbak import SetReminderTime
from BOOKzMA.handlers.reminders import AddTime
from BOOKzMA.repositories.books import BookProgress, PageLogResult
from BOOKzMA.repositories.book_catalog import CatalogHit
from BOOKzMA.services.reading_registration import ReadingRegistration
from BOOKzMA.services import scheduler


@pytest.fixture(scope="module")
def dispatcher(bot_dispatcher):
    return bot_dispatcher


@pytest.fixture
def telegram(monkeypatch):
    bot = Bot("123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi")
    replies = AsyncMock()
    monkeypatch.setattr(Message, "answer", replies)
    monkeypatch.setattr(Message, "edit_text", AsyncMock())
    monkeypatch.setattr(CallbackQuery, "answer", AsyncMock())
    yield bot, replies
    asyncio.run(bot.session.close())


def message(text, *, message_id=101, group=False):
    return Message(
        message_id=message_id,
        date=datetime(2026, 10, 29, tzinfo=timezone.utc),
        chat=Chat(id=-100123 if group else 777, type="supergroup" if group else "private"),
        from_user=User(id=777, is_bot=False, first_name="Reader"),
        text=text,
    )


def callback(payload, *, group=False):
    return CallbackQuery(
        id="test-callback",
        from_user=message("").from_user,
        chat_instance="synthetic-chat",
        data=payload,
        message=message("screen", group=group),
    )


def session():
    return SimpleNamespace(commit=AsyncMock(), rollback=AsyncMock())


@pytest.mark.parametrize("group", [False, True])
def test_home_shows_started_books_only_in_private_chat(monkeypatch, group):
    user = SimpleNamespace(
        id=777,
        timezone="Asia/Tehran",
        comeback_bonus_days=0,
        comeback_base_day=None,
    )
    monkeypatch.setattr(common.users, "get_or_create", AsyncMock(return_value=user))
    monkeypatch.setattr(common.mesbak_repo, "get_profile", AsyncMock(return_value=None))
    monkeypatch.setattr(common.readings, "get_days", AsyncMock(return_value=set()))
    monkeypatch.setattr(common.streak_freezes, "used_days", AsyncMock(return_value=set()))
    monkeypatch.setattr(common.streak_freezes, "balance", AsyncMock(return_value=0))
    monkeypatch.setattr(common, "local_today", lambda _timezone: date(2026, 10, 29))
    monkeypatch.setattr(common, "displayed_streak", lambda *_args: 0)
    monkeypatch.setattr(common, "longest_streak", lambda *_args: 0)
    monkeypatch.setattr(common, "week_strip", lambda *_args: "□□□□□□□")
    started_books = AsyncMock(return_value=[BookProgress(book(), 12)])
    monkeypatch.setattr(common.books_repo, "started_books", started_books)
    render = AsyncMock()
    monkeypatch.setattr(common, "show", render)
    database = session()

    async def run():
        event = message("home", group=group)
        await common.render_home(event, database, event.from_user)

    asyncio.run(run())
    rendered_text, markup = render.await_args.args[1:]
    if group:
        started_books.assert_not_awaited()
        assert "Synthetic book" not in rendered_text
    else:
        started_books.assert_awaited_once_with(database, 777)
        assert "Synthetic book" in rendered_text
        callbacks = {
            button.callback_data
            for row in markup.inline_keyboard
            for button in row
            if button.callback_data
        }
        assert "book:log:1" in callbacks


def test_social_book_notes_open_note_creation_choice(dispatcher, telegram, monkeypatch):
    bot, _replies = telegram
    progress = SimpleNamespace(book=SimpleNamespace(title="کتاب آزمایشی"), pages_read=20)
    privacy = SimpleNamespace(discoverable=True, show_progress="none")
    monkeypatch.setattr(
        social_reading.books_repo, "get_progress", AsyncMock(return_value=progress)
    )
    monkeypatch.setattr(
        social_reading.social_repo, "get_or_create_privacy", AsyncMock(return_value=privacy)
    )
    rendered = AsyncMock()
    monkeypatch.setattr(social_reading, "show", rendered)
    database = session()

    async def run():
        state = dispatcher.fsm.get_context(bot=bot, chat_id=777, user_id=777)
        await state.clear()
        await dispatcher.feed_update(
            bot,
            Update(update_id=1, callback_query=callback("social:note:choose:12")),
            session=database,
        )
        database.commit.assert_awaited_once()
        markup = rendered.await_args.args[2]
        payloads = [button.callback_data for row in markup.inline_keyboard for button in row]
        assert "social:note:private:12" in payloads
        assert "social:note:readers:12" in payloads

    asyncio.run(run())


def test_social_reader_profile_shows_only_consented_fields(dispatcher, telegram, monkeypatch):
    bot, _replies = telegram
    target_id = 4_600_000_000_000_000_000
    progress = SimpleNamespace(book=SimpleNamespace(title="Shared <Book>"), pages_read=80)
    reader_match = SimpleNamespace(
        user=SimpleNamespace(id=target_id, display_name="Reader"),
        pages_read=45,
        today=True,
        week_active=True,
        show_progress="none",
        show_activity="none",
    )
    profile = SimpleNamespace(
        match=reader_match,
        current_books=("Current <Title>",),
        finished_books=("Finished & Title",),
    )
    monkeypatch.setattr(
        social_reading.books_repo, "get_progress", AsyncMock(return_value=progress)
    )
    monkeypatch.setattr(
        social_reading.users,
        "get_or_create",
        AsyncMock(return_value=SimpleNamespace(timezone="Asia/Tehran")),
    )
    profile_query = AsyncMock(return_value=profile)
    monkeypatch.setattr(social_reading.social_repo, "reader_profile_for_book", profile_query)
    rendered = AsyncMock()
    monkeypatch.setattr(social_reading, "show", rendered)

    async def run():
        await dispatcher.feed_update(
            bot,
            Update(
                update_id=4,
                callback_query=callback(f"social:reader:{target_id}:12"),
            ),
            session=session(),
        )
        profile_query.assert_awaited_once()
        card = rendered.await_args.args[1]
        assert "Shared &lt;Book&gt;" in card
        assert "Current &lt;Title&gt;" in card
        assert "Finished &amp; Title" in card
        assert "۴۵ صفحه" not in card
        assert "امروز" not in card
        markup = rendered.await_args.args[2]
        payloads = [button.callback_data for row in markup.inline_keyboard for button in row]
        assert "social:notes:12" in payloads
        assert f"social:block:{target_id}" in payloads
        assert f"social:report:profile:{target_id}:12" in payloads

    asyncio.run(run())


def test_social_report_cancel_returns_to_book_notes(dispatcher, telegram, monkeypatch):
    bot, _replies = telegram
    render_notes = AsyncMock(return_value=True)
    monkeypatch.setattr(social_reading, "_render_notes", render_notes)

    async def run():
        state = dispatcher.fsm.get_context(bot=bot, chat_id=777, user_id=777)
        await state.clear()
        await dispatcher.feed_update(
            bot,
            Update(
                update_id=2,
                callback_query=callback("social:report:cancel:note:45:12"),
            ),
            session=session(),
        )
        render_notes.assert_awaited_once()
        assert render_notes.await_args.args[1] is not None
        assert render_notes.await_args.args[2:] == (12, 0)

    asyncio.run(run())


def test_social_note_submission_saves_persian_page_and_clears_form(
    dispatcher, telegram, monkeypatch
):
    bot, replies = telegram
    saved = AsyncMock(return_value=SimpleNamespace(id=44))
    monkeypatch.setattr(social_reading.social_repo, "create_reading_note", saved)
    database = session()

    async def run():
        state = dispatcher.fsm.get_context(bot=bot, chat_id=777, user_id=777)
        await state.clear()
        await state.set_state(social_reading.SocialReadingNote.waiting_for_text)
        await state.update_data(book_id=12, visibility="readers")
        await dispatcher.feed_update(
            bot,
            Update(update_id=3, message=message("۱۴۲ | برداشت من از این بخش")),
            session=database,
        )
        saved.assert_awaited_once_with(
            database, 777, 12, "برداشت من از این بخش", 142, "readers"
        )
        database.commit.assert_awaited_once()
        assert await state.get_state() is None
        assert replies.await_args.args[0] == texts.SOCIAL_NOTE_SAVED

    asyncio.run(run())

def book(book_id=1):
    return SimpleNamespace(
        id=book_id,
        title="Synthetic book",
        author=None,
        note=None,
        total_pages=100,
        status="reading",
    )


@pytest.mark.parametrize(
    "payload",
    [
        "books",
        "books:p:0",
        "book:add",
        "book:author_skip",
        "book:open:1",
        "book:log:1",
        "book:archive:1",
        "book:archive_go:1",
        "book:restore:1",
    ],
)
def test_group_book_callbacks_are_rejected_before_database_access(
    dispatcher, telegram, monkeypatch, payload
):
    bot, _ = telegram
    database_access = AsyncMock(side_effect=AssertionError("private data was queried"))
    for name in ("get_progress", "archive", "active_count", "visible_count"):
        monkeypatch.setattr(books.books_repo, name, database_access)
    monkeypatch.setattr(books.users, "get_or_create", database_access)

    async def run():
        await dispatcher.feed_update(
            bot,
            Update(update_id=1, callback_query=callback(payload, group=True)),
            session=session(),
        )
        CallbackQuery.answer.assert_awaited_once_with(texts.BOOK_PRIVATE_ONLY, show_alert=True)
        database_access.assert_not_awaited()

    asyncio.run(run())


@pytest.mark.parametrize(
    "label",
    [
        f"📚 {texts.LIBRARY}",
        "📚 کتابخانه من",
        "📚 کتابخانهٔ من",
        "📚 کتابهای من",
    ],
)
def test_group_library_menu_does_not_publish_the_shelf(dispatcher, telegram, monkeypatch, label):
    bot, replies = telegram
    query = AsyncMock(side_effect=AssertionError("private data was queried"))
    monkeypatch.setattr(books.users, "get_or_create", query)

    async def run():
        await dispatcher.feed_update(
            bot,
            Update(update_id=1, message=message(label, group=True)),
            session=session(),
        )
        replies.assert_awaited_once_with(texts.BOOK_PRIVATE_ONLY)
        query.assert_not_awaited()

    asyncio.run(run())


def test_group_catalog_search_menu_explains_private_chat(dispatcher, telegram, monkeypatch):
    bot, replies = telegram
    search = AsyncMock(side_effect=AssertionError("group input must not search the catalog"))
    monkeypatch.setattr(catalog.book_catalog, "search", search)

    async def run():
        await dispatcher.feed_update(
            bot,
            Update(update_id=1, message=message("🔎 پیدا کردن کتاب", group=True)),
            session=session(),
        )

    asyncio.run(run())

    replies.assert_awaited_once_with(texts.BOOK_PRIVATE_ONLY)
    search.assert_not_awaited()


def test_social_progress_toggle_updates_the_visible_state(dispatcher, telegram, monkeypatch):
    bot, _replies = telegram
    privacy = SimpleNamespace(
        discoverable=False,
        show_progress="none",
        show_activity="none",
        show_current_books="none",
        show_finished_books="none",
    )
    monkeypatch.setattr(
        social_reading.social_repo, "get_or_create_privacy", AsyncMock(return_value=privacy)
    )

    async def set_visibility(_session, _user_id, value):
        privacy.show_progress = value
        return privacy

    monkeypatch.setattr(social_reading.social_repo, "set_progress_visibility", set_visibility)
    render = AsyncMock()
    monkeypatch.setattr(social_reading, "show", render)
    database = session()

    async def run():
        await dispatcher.feed_update(
            bot,
            Update(update_id=1, callback_query=callback("social:progress:toggle")),
            session=database,
        )

    asyncio.run(run())

    assert privacy.show_progress == "approximate"
    database.commit.assert_awaited_once()
    CallbackQuery.answer.assert_awaited_once_with("پیشرفت تقریبی فعال شد.")
    markup = render.await_args.args[2]
    assert markup.inline_keyboard[1][0].text == "پیشرفت: تقریبی"


def test_library_callback_without_a_chat_cannot_access_books(dispatcher, telegram):
    bot, _ = telegram

    async def run():
        inline = callback("book:open:1").model_copy(update={"message": None})
        await dispatcher.feed_update(bot, Update(update_id=1, callback_query=inline))
        CallbackQuery.answer.assert_awaited_once_with(texts.BOOK_PRIVATE_ONLY, show_alert=True)

    asyncio.run(run())


@pytest.mark.parametrize(
    "payload,expected_page,archived",
    [("books:archive", 0, True), ("books:archive:p:3", 3, True)],
)
def test_archived_books_shelf_and_pagination_use_archive_query(
    dispatcher, telegram, monkeypatch, payload, expected_page, archived
):
    bot, _replies = telegram
    render = AsyncMock()
    monkeypatch.setattr(books, "render_shelf", render)

    async def run():
        await dispatcher.feed_update(
            bot,
            Update(update_id=1, callback_query=callback(payload)),
            session=session(),
        )
        render.assert_awaited_once_with(
            render.await_args.args[0],
            render.await_args.args[1],
            777,
            expected_page,
            archived=archived,
        )

    asyncio.run(run())


@pytest.mark.parametrize(
    ("archived", "page", "expected_callback"),
    [
        (False, 0, "books:p:1"),
        (False, 1, "books:p:0"),
        (True, 0, "books:archive:p:1"),
        (True, 1, "books:archive:p:0"),
    ],
)
def test_shelf_paginates_nine_books_and_shows_page_number(
    monkeypatch, archived, page, expected_callback
):
    items = [
        SimpleNamespace(book=SimpleNamespace(id=index, title=f"Book {index}", status="reading"))
        for index in range(page * 8, min(page * 8 + 8, 9))
    ]
    list_visible = AsyncMock(return_value=items)
    show = AsyncMock()
    monkeypatch.setattr(books.books_repo, "list_visible", list_visible)
    monkeypatch.setattr(
        books.books_repo,
        "shelf_summary",
        AsyncMock(
            return_value=SimpleNamespace(
                total_count=9,
                archived_count=9 if archived else 0,
                reading_count=0,
                finished_count=0,
                planned_count=0,
                unstarted_count=9,
                reading_titles=(),
            )
        ),
    )
    monkeypatch.setattr(books, "show", show)

    async def run():
        await books.render_shelf(message("books"), session(), 777, page, archived=archived)

    asyncio.run(run())

    assert list_visible.await_args.kwargs == {
        "offset": page * 8,
        "limit": 8,
        "archived": archived,
    }
    rendered_text, markup = show.await_args.args[1:]
    current_page = "۲" if page else "۱"
    assert f"صفحه {current_page} از ۲" in rendered_text
    callbacks = {
        button.callback_data
        for row in markup.inline_keyboard
        for button in row
        if button.callback_data
    }
    assert expected_callback in callbacks


def test_archiving_book_does_not_record_reading_or_streak(dispatcher, telegram, monkeypatch):
    bot, _replies = telegram
    archive = AsyncMock(return_value=True)
    render = AsyncMock()
    register = AsyncMock()
    monkeypatch.setattr(books.books_repo, "archive", archive)
    monkeypatch.setattr(books, "render_shelf", render)
    monkeypatch.setattr(books, "register_reading", register)
    database = session()

    async def run():
        await dispatcher.feed_update(
            bot,
            Update(update_id=1, callback_query=callback("book:archive_go:1")),
            session=database,
        )
        archive.assert_awaited_once_with(database, 777, 1)
        database.commit.assert_awaited_once()
        register.assert_not_awaited()

    asyncio.run(run())


def test_restore_archived_book_updates_status_and_renders_book(dispatcher, telegram, monkeypatch):
    bot, _replies = telegram
    database = session()
    restore = AsyncMock(return_value=True)
    render = AsyncMock(return_value=True)
    monkeypatch.setattr(books.books_repo, "restore", restore)
    monkeypatch.setattr(books, "render_book", render)

    async def run():
        await dispatcher.feed_update(
            bot,
            Update(update_id=1, callback_query=callback("book:restore:42")),
            session=database,
        )
        restore.assert_awaited_once_with(database, 777, 42)
        database.commit.assert_awaited_once()
        CallbackQuery.answer.assert_awaited_once_with(texts.BOOK_RESTORED)
        render.assert_awaited_once()

    asyncio.run(run())


@pytest.mark.parametrize(
    "form_state",
    [
        AddTime.waiting,
        SetReminderTime.waiting,
        DeleteAccount.waiting_word,
        DeleteAccount.waiting_confirm,
        NewBroadcast.waiting_for_content,
    ],
)
def test_library_menu_can_leave_other_input_forms(dispatcher, telegram, monkeypatch, form_state):
    bot, _ = telegram
    monkeypatch.setattr(
        books.users, "get_or_create", AsyncMock(return_value=SimpleNamespace(id=777))
    )
    shelf = AsyncMock()
    monkeypatch.setattr(books, "render_shelf", shelf)

    async def run():
        state = dispatcher.fsm.get_context(bot=bot, chat_id=777, user_id=777)
        await state.set_state(form_state)
        await state.set_data({"old_input": "discard me"})
        await dispatcher.feed_update(
            bot, Update(update_id=1, message=message("📚 کتابخانهٔ من")), session=session()
        )
        shelf.assert_awaited_once()
        assert await state.get_state() is None
        assert await state.get_data() == {}

    asyncio.run(run())


@pytest.mark.parametrize(
    "text,expected",
    [
        ("👤 پروفایل", "on_profile"),
        ("/profile", "on_profile"),
        ("⏰ یادآورها", "on_menu_reminders"),
        ("/reminders", "cmd_reminders"),
        ("🌍 منطقه زمانی", "on_menu_timezone"),
        ("/timezone", "cmd_timezone"),
        ("🤝 رفیق مطالعه", "on_menu_buddy"),
        ("💚 حمایت از پروژه", "on_support"),
    ],
)
def test_navigation_is_not_consumed_by_the_book_form(dispatcher, telegram, text, expected):
    bot, _ = telegram

    async def run():
        state = dispatcher.fsm.get_context(bot=bot, chat_id=777, user_id=777)
        for form_state in (*books.AddBook.__all_states__, *books.LogPages.__all_states__):
            await state.set_state(form_state)
            await state.set_data({"book_title": "Old title", "book_id": 1})
            handler = await dispatcher.feed_update(
                bot, Update(update_id=1, message=message(text)), capture_only=True
            )
            assert handler == expected
            assert await state.get_state() is None
            assert await state.get_data() == {}

    asyncio.run(run())


@pytest.mark.parametrize(
    "update_builder,expected_reply",
    [
        pytest.param(
            lambda: Update(update_id=1, message=message("💚 حمایت از پروژه")),
            "answer",
            id="menu-text",
        ),
        pytest.param(
            lambda: Update(update_id=2, callback_query=callback("support")),
            "edit_text",
            id="callback",
        ),
    ],
)
def test_support_screen_renders(dispatcher, telegram, update_builder, expected_reply):
    """بدنهٔ واقعی هندلر اجرا می‌شود؛ نه فقط مسیریابی (catch: texts.support())."""
    bot, replies = telegram
    settings = Settings(bot_token="123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi")

    async def run():
        await dispatcher.feed_update(bot, update_builder(), settings=settings)

    asyncio.run(run())
    if expected_reply == "answer":
        replies.assert_awaited_once()
    else:
        Message.edit_text.assert_awaited_once()


def test_unknown_command_is_not_saved_as_a_book_title(dispatcher, telegram):
    bot, _ = telegram

    async def run():
        state = dispatcher.fsm.get_context(bot=bot, chat_id=777, user_id=777)
        await state.clear()
        await state.set_state(books.AddBook.waiting_for_title)
        await dispatcher.feed_update(
            bot, Update(update_id=1, message=message("/unknown")), capture_only=True
        )
        assert await state.get_data() == {}

    asyncio.run(run())


@pytest.mark.parametrize(
    "payload", ["book:open:2", "books:p:0", "book:archive:1", "weekly", "tz", "read"]
)
def test_leaving_page_entry_discards_the_old_book(dispatcher, telegram, payload):
    bot, _ = telegram

    async def run():
        state = dispatcher.fsm.get_context(bot=bot, chat_id=777, user_id=777)
        await state.set_state(books.LogPages.waiting_for_pages)
        await state.set_data({"book_id": 1})
        await dispatcher.feed_update(
            bot, Update(update_id=1, callback_query=callback(payload)), capture_only=True
        )
        assert await state.get_state() is None
        assert await state.get_data() == {}

    asyncio.run(run())


def test_opening_another_book_prevents_logging_to_the_old_one(dispatcher, telegram, monkeypatch):
    bot, _ = telegram
    query = AsyncMock(return_value=BookProgress(book(2), 0))
    log = AsyncMock(side_effect=AssertionError("the previous book received a page count"))
    monkeypatch.setattr(books.books_repo, "get_progress", query)
    monkeypatch.setattr(books.books_repo, "log_pages", log)
    monkeypatch.setattr(
        books.users,
        "get_or_create",
        AsyncMock(return_value=SimpleNamespace(id=777, timezone="Asia/Tehran")),
    )

    async def run():
        state = dispatcher.fsm.get_context(bot=bot, chat_id=777, user_id=777)
        await state.set_state(books.LogPages.waiting_for_pages)
        await state.set_data({"book_id": 1})
        await dispatcher.feed_update(
            bot, Update(update_id=1, callback_query=callback("book:open:2")), session=session()
        )
        await dispatcher.feed_update(
            bot, Update(update_id=2, message=message("10")), session=session()
        )
        log.assert_not_awaited()

    asyncio.run(run())


def test_concurrent_and_replayed_final_messages_create_one_book(dispatcher, telegram, monkeypatch):
    bot, replies = telegram
    added = AsyncMock(return_value=("ok", book()))

    async def get_user(*args):
        await asyncio.sleep(0)
        return SimpleNamespace(id=777)

    monkeypatch.setattr(books.users, "get_or_create", get_user)
    monkeypatch.setattr(books.books_repo, "add", added)

    async def run():
        state = dispatcher.fsm.get_context(bot=bot, chat_id=777, user_id=777)
        await state.set_state(books.AddBook.waiting_for_total_pages)
        await state.set_data({"book_title": "Synthetic book", "book_author": None})
        update = Update(update_id=10, message=message("100", message_id=301))
        await asyncio.gather(
            *(dispatcher.feed_update(bot, update, session=session()) for _ in range(2))
        )
        await dispatcher.feed_update(bot, update, session=session())
        added.assert_awaited_once()
        replies.assert_awaited_once()
        assert await state.get_state() is None

    asyncio.run(run())


@pytest.mark.parametrize("author", [None, "  A & B  "])
def test_complete_add_book_flow_with_optional_author(dispatcher, telegram, monkeypatch, author):
    bot, replies = telegram
    monkeypatch.setattr(
        books.users, "get_or_create", AsyncMock(return_value=SimpleNamespace(id=777))
    )
    monkeypatch.setattr(books.books_repo, "active_count", AsyncMock(return_value=0))
    created = book()
    created.title = "A < B"
    add = AsyncMock(return_value=("ok", created))
    monkeypatch.setattr(books.books_repo, "add", add)
    register = AsyncMock()
    monkeypatch.setattr(books, "register_reading", register)
    db = session()

    async def send(event):
        if isinstance(event, CallbackQuery):
            update = Update(update_id=1, callback_query=event)
        else:
            update = Update(update_id=1, message=event)
        await dispatcher.feed_update(bot, update, session=db)

    async def run():
        state = dispatcher.fsm.get_context(bot=bot, chat_id=777, user_id=777)
        await state.clear()
        await send(callback("book:add"))
        await send(message("  A   < B  "))
        assert (await state.get_data())["book_title"] == "A < B"
        await send(callback("book:author_skip") if author is None else message(author))
        assert await state.get_state() == books.AddBook.waiting_for_total_pages.state
        await send(message("0"))
        assert await state.get_state() == books.AddBook.waiting_for_total_pages.state
        add.assert_not_awaited()
        await send(message("۱۰۰"))
        add.assert_awaited_once_with(db, 777, "A < B", None if author is None else "A & B", 100)
        assert "A &lt; B" in replies.call_args.args[0]
        register.assert_not_awaited()
        assert await state.get_state() is None
        assert await state.get_data() == {}

    asyncio.run(run())


def test_over_remaining_pages_keeps_the_form_without_registering_reading(
    dispatcher, telegram, monkeypatch
):
    bot, replies = telegram
    monkeypatch.setattr(
        books.users,
        "get_or_create",
        AsyncMock(return_value=SimpleNamespace(id=777, timezone="Asia/Tehran")),
    )
    monkeypatch.setattr(
        books.books_repo,
        "log_pages",
        AsyncMock(return_value=PageLogResult("over", BookProgress(book(), 90))),
    )
    register = AsyncMock()
    monkeypatch.setattr(books, "register_reading", register)
    db = session()

    async def run():
        state = dispatcher.fsm.get_context(bot=bot, chat_id=777, user_id=777)
        await state.set_state(books.LogPages.waiting_for_pages)
        await state.set_data({"book_id": 1})
        await dispatcher.feed_update(bot, Update(update_id=1, message=message("11")), session=db)
        register.assert_not_awaited()
        db.commit.assert_not_awaited()
        db.rollback.assert_awaited_once()
        assert await state.get_state() == books.LogPages.waiting_for_pages.state
        assert await state.get_data() == {"book_id": 1}
        replies.assert_awaited_once_with(texts.book_pages_over(10))

    asyncio.run(run())


def test_failed_database_commit_keeps_the_form_retryable(dispatcher, telegram, monkeypatch):
    bot, replies = telegram
    monkeypatch.setattr(
        books.users, "get_or_create", AsyncMock(return_value=SimpleNamespace(id=777))
    )
    monkeypatch.setattr(books.books_repo, "add", AsyncMock(return_value=("ok", book())))

    async def run():
        state = dispatcher.fsm.get_context(bot=bot, chat_id=777, user_id=777)
        await state.set_state(books.AddBook.waiting_for_total_pages)
        await state.set_data({"book_title": "Synthetic book", "book_author": None})
        db = session()
        db.commit.side_effect = RuntimeError("synthetic transaction failure")
        with pytest.raises(RuntimeError, match="synthetic transaction failure"):
            await dispatcher.feed_update(
                bot, Update(update_id=1, message=message("100")), session=db
            )
        assert await state.get_state() == books.AddBook.waiting_for_total_pages.state
        replies.assert_not_awaited()

    asyncio.run(run())


def test_multiple_page_sessions_keep_progress_and_register_one_reading_day(
    dispatcher, telegram, monkeypatch
):
    bot, replies = telegram
    item = book()
    monkeypatch.setattr(
        books.users,
        "get_or_create",
        AsyncMock(return_value=SimpleNamespace(id=777, timezone="Asia/Tehran")),
    )
    monkeypatch.setattr(
        books.books_repo, "get_progress", AsyncMock(return_value=BookProgress(item, 0))
    )
    monkeypatch.setattr(
        books.books_repo,
        "log_pages",
        AsyncMock(
            side_effect=[
                PageLogResult("ok", BookProgress(item, 10)),
                PageLogResult("ok", BookProgress(item, 25)),
            ]
        ),
    )
    register = AsyncMock(
        side_effect=[
            ReadingRegistration(True, 1, None, 0, None, ()),
            ReadingRegistration(False, 1, None, 0, None, ()),
        ]
    )
    monkeypatch.setattr(books, "register_reading", register)
    nudge = AsyncMock()
    monkeypatch.setattr(books, "offer_buddy_nudge", nudge)

    async def no_cleanup(*_args, **_kwargs):
        return None

    monkeypatch.setattr(books, "request_cleanup", no_cleanup)

    async def run():
        state = dispatcher.fsm.get_context(bot=bot, chat_id=777, user_id=777)
        await state.clear()
        for number, pages in enumerate((10, 15), start=1):
            await dispatcher.feed_update(
                bot,
                Update(update_id=number, callback_query=callback("book:log:1")),
                session=session(),
            )
            await dispatcher.feed_update(
                bot,
                Update(update_id=number + 10, message=message(str(pages), message_id=number)),
                session=session(),
            )
        assert register.await_count == 2
        nudge.assert_awaited_once()
        assert "۲۵ از ۱۰۰" in replies.call_args.args[0]
        assert texts.BOOK_STREAK_ALREADY_RECORDED in replies.call_args.args[0]
        assert await state.get_state() is None

    asyncio.run(run())


def test_book_note_edit_saves_trimmed_text_for_the_current_owner(dispatcher, telegram, monkeypatch):
    bot, _replies = telegram
    item = book()
    database = session()
    update_note = AsyncMock(return_value=True)
    render_note = AsyncMock(return_value=True)
    monkeypatch.setattr(
        books.books_repo, "get_progress", AsyncMock(return_value=BookProgress(item, 0))
    )
    monkeypatch.setattr(books.books_repo, "set_note", update_note)
    monkeypatch.setattr(books, "render_book_note", render_note)

    async def run():
        state = dispatcher.fsm.get_context(bot=bot, chat_id=777, user_id=777)
        await state.clear()
        await dispatcher.feed_update(
            bot,
            Update(update_id=1, callback_query=callback("book:note:edit:1")),
            session=database,
        )
        assert await state.get_state() == books.EditBookNote.waiting_for_note.state
        await dispatcher.feed_update(
            bot,
            Update(update_id=2, message=message("  my <b>note</b>  ")),
            session=database,
        )

        update_note.assert_awaited_once_with(database, 777, 1, "my <b>note</b>")
        render_note.assert_awaited_once()
        assert render_note.await_args.args[1:] == (database, 777, 1)
        assert await state.get_state() is None

    asyncio.run(run())


def test_invalid_note_keeps_form_open_and_cancel_clears_it(dispatcher, telegram, monkeypatch):
    bot, _replies = telegram
    database = session()
    update_note = AsyncMock(return_value=True)
    monkeypatch.setattr(
        books.books_repo,
        "get_progress",
        AsyncMock(return_value=BookProgress(book(), 0)),
    )
    monkeypatch.setattr(books.books_repo, "set_note", update_note)
    monkeypatch.setattr(books, "render_book_note", AsyncMock())

    async def run():
        state = dispatcher.fsm.get_context(bot=bot, chat_id=777, user_id=777)
        await state.clear()
        await dispatcher.feed_update(
            bot,
            Update(update_id=1, callback_query=callback("book:note:edit:1")),
            session=database,
        )
        await dispatcher.feed_update(
            bot,
            Update(update_id=2, message=message("   ")),
            session=database,
        )
        await dispatcher.feed_update(
            bot,
            Update(update_id=3, message=message("x" * 3501)),
            session=database,
        )
        assert await state.get_state() == books.EditBookNote.waiting_for_note.state
        update_note.assert_not_awaited()

        await dispatcher.feed_update(
            bot,
            Update(update_id=4, callback_query=callback("book:note:1")),
            session=database,
        )
        assert await state.get_state() is None

    asyncio.run(run())


def test_catalog_search_is_private_and_paginates_results(dispatcher, telegram, monkeypatch):
    bot, replies = telegram
    database = session()
    search = AsyncMock(
        return_value=(
            [
                CatalogHit(
                    201,
                    "برونرپوست@EppiccNURSE.pdf",
                    "A <useful> caption & detail",
                    "Document",
                    "application/pdf",
                    100,
                )
            ],
            True,
        )
    )
    monkeypatch.setattr(catalog.book_catalog, "search", search)
    record_usage = AsyncMock()
    monkeypatch.setattr(catalog.analytics, "record_catalog_usage", record_usage)
    settings = Settings(
        bot_token="123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi",
        channel_catalog_db_path="/catalog/channel_data.db",
    )
    catalog_search = object()

    async def run():
        state = dispatcher.fsm.get_context(bot=bot, chat_id=777, user_id=777)
        await state.clear()
        await dispatcher.feed_update(
            bot,
            Update(update_id=1, callback_query=callback("catalog:search")),
            session=database,
            settings=settings,
            catalog_search=catalog_search,
        )
        await dispatcher.feed_update(
            bot,
            Update(update_id=2, message=message("  مرگ فروشنده @BOOKzMA  ")),
            session=database,
            settings=settings,
            catalog_search=catalog_search,
        )
        search.assert_awaited_once_with(
            database,
            "مرگ فروشنده",
            offset=0,
            limit=6,
            meilisearch=catalog_search,
        )
        assert "نتیجه‌های ۱ تا ۱" in replies.call_args.args[0]
        assert "A &lt;useful&gt; caption &amp; detail" in replies.call_args.args[0]
        assert "فرمت: pdf" in replies.call_args.args[0]
        markup = replies.call_args.kwargs["reply_markup"]
        assert "@EppiccNURSE" not in str(markup)
        assert markup.inline_keyboard[0][0].text.startswith("📚 ۱.")
        assert await state.get_state() is None
        record_usage.assert_awaited_once_with(database, result_pages=1, results_shown=1, searches=1)

    asyncio.run(run())


def test_catalog_inline_query_in_group_returns_post_link(dispatcher, telegram, monkeypatch):
    bot, _replies = telegram
    query = InlineQuery(
        id="inline-1",
        from_user=message("").from_user,
        query="کتاب",
        offset="",
    )
    answer = AsyncMock()
    monkeypatch.setattr(InlineQuery, "answer", answer)
    inline_hits = [
        CatalogHit(
            201 + index,
            "برونرپوست@EppiccNURSE.pdf" if index == 0 else f"Book_{index}.pdf",
            "caption",
            "Document",
            "application/pdf",
            100,
        )
        for index in range(20)
    ]
    search = AsyncMock(return_value=(inline_hits, True))
    monkeypatch.setattr(
        catalog.book_catalog,
        "search",
        search,
    )
    record_usage = AsyncMock()
    monkeypatch.setattr(catalog.analytics, "record_catalog_usage", record_usage)
    settings = Settings(bot_token="123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi")
    settings.channel_catalog_db_path = "/catalog/channel_data.db"
    catalog_search = object()
    database = session()

    async def run():
        await dispatcher.feed_update(
            bot,
            Update(update_id=1, inline_query=query),
            session=database,
            settings=settings,
            catalog_search=catalog_search,
        )
        answer.assert_awaited_once()
        results = answer.call_args.args[0]
        assert len(results) == 20
        assert all(isinstance(result, InlineQueryResultArticle) for result in results)
        search.assert_awaited_once_with(
            database,
            "کتاب",
            offset=0,
            limit=20,
            meilisearch=catalog_search,
        )
        result = results[0]
        assert isinstance(result, InlineQueryResultArticle)
        assert result.title == "برونرپوست"
        assert "https://t.me/BOOKzMA/201" in result.input_message_content.message_text
        assert len(answer.call_args.kwargs["next_offset"].encode()) <= 64
        record_usage.assert_awaited_once_with(
            database, result_pages=1, inline_results_shown=20, inline_searches=1
        )

    asyncio.run(run())


def test_catalog_search_is_disabled_without_meilisearch(dispatcher, telegram, monkeypatch):
    bot, _replies = telegram
    search = AsyncMock(side_effect=AssertionError("catalog query must be disabled"))
    monkeypatch.setattr(catalog.book_catalog, "search", search)
    settings = Settings(bot_token="123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi")

    async def run():
        settings.channel_catalog_db_path = None
        await dispatcher.feed_update(
            bot,
            Update(update_id=1, callback_query=callback("catalog:search")),
            session=session(),
            settings=settings,
        )
        CallbackQuery.answer.assert_awaited_once_with(texts.CATALOG_NOT_CONFIGURED, show_alert=True)
        search.assert_not_awaited()

    asyncio.run(run())


def test_catalog_router_has_no_channel_post_ingestion_handler():
    assert not catalog.router.observers["channel_post"].handlers


def test_catalog_result_uses_human_size_and_format_label():
    result = texts.catalog_result(
        "1984..جورج اورول.pdf",
        "📚۱۹۸۴ ✍️جورج اورول #۱۹۸۴ #جورج_اورول",
        4_913_989,
        "application/pdf",
    )
    assert "فرمت: pdf" in result
    assert "مگابایت" in result
    assert "application/pdf" not in result
    assert "6" in result or "۴.۷" in result


def test_catalog_download_falls_back_to_channel_link_when_copy_fails(
    dispatcher, telegram, monkeypatch
):
    bot, _replies = telegram
    monkeypatch.setattr(
        catalog.book_catalog,
        "get_entry",
        AsyncMock(
            return_value=SimpleNamespace(
                message_id=201,
                file_name="1984.pdf",
                caption_preview="caption",
                file_size=4_913_989,
                mime_type="application/pdf",
                bot_file_id=None,
            )
        ),
    )
    fail = AsyncMock(
        side_effect=TelegramBadRequest(
            method=None,
            message="BadRequest: message cannot be copied",
        )
    )
    monkeypatch.setattr(bot, "copy_message", fail)
    record_usage = AsyncMock()
    monkeypatch.setattr(catalog.analytics, "record_catalog_usage", record_usage)
    settings = Settings(bot_token="123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi")
    settings.channel_catalog_channel_username = "BOOKzMA"
    database = session()

    async def run():
        await dispatcher.feed_update(
            bot,
            Update(update_id=1, callback_query=callback("catalog:download:201")),
            session=database,
            settings=settings,
        )
        fail.assert_awaited_once()
        CallbackQuery.answer.assert_awaited_with(texts.CATALOG_FILE_FAILED, show_alert=True)
        record_usage.assert_awaited_once_with(database, downloads_failed=1)

    asyncio.run(run())


def test_catalog_download_uses_cached_file_id_if_copy_fails(dispatcher, telegram, monkeypatch):
    bot, _replies = telegram
    monkeypatch.setattr(
        catalog.book_catalog,
        "get_entry",
        AsyncMock(
            return_value=SimpleNamespace(
                message_id=201,
                file_name="@Blue_library درود.pdf",
                caption_preview="caption",
                file_size=1024,
                mime_type="application/pdf",
                bot_file_id="cached-document-id",
            )
        ),
    )
    monkeypatch.setattr(
        bot,
        "copy_message",
        AsyncMock(side_effect=TelegramBadRequest(method=None, message="copy unavailable")),
    )
    send_document = AsyncMock()
    monkeypatch.setattr(bot, "send_document", send_document)
    record_usage = AsyncMock()
    monkeypatch.setattr(catalog.analytics, "record_catalog_usage", record_usage)
    settings = Settings(bot_token="123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi")
    settings.channel_catalog_channel_username = "BOOKzMA"
    database = session()

    async def run():
        await dispatcher.feed_update(
            bot,
            Update(update_id=1, callback_query=callback("catalog:download:201")),
            session=database,
            settings=settings,
        )
        send_document.assert_awaited_once()
        assert send_document.await_args.kwargs["chat_id"] == 777
        assert send_document.await_args.kwargs["document"] == "cached-document-id"
        assert "@Blue_library" not in send_document.await_args.kwargs["caption"]
        record_usage.assert_awaited_once_with(database, downloads_succeeded=1)

    asyncio.run(run())


def test_support_ticket_reaches_admin_and_admin_reply_reaches_user(
    dispatcher, telegram, monkeypatch
):
    bot, _replies = telegram
    admin_id = 999
    ticket_id = 900
    copied = AsyncMock(return_value=SimpleNamespace(message_id=556))
    sent = AsyncMock(return_value=SimpleNamespace(message_id=555))
    edit_reply_markup = AsyncMock()
    monkeypatch.setattr(bot, "copy_message", copied)
    monkeypatch.setattr(bot, "send_message", sent)
    monkeypatch.setattr(bot, "edit_message_reply_markup", edit_reply_markup)
    monkeypatch.setattr(
        profile.users,
        "get_or_create",
        AsyncMock(return_value=SimpleNamespace(id=777)),
    )
    monkeypatch.setattr(profile.support_repo, "is_blocked", AsyncMock(return_value=False))
    monkeypatch.setattr(
        profile.support_repo,
        "create_ticket",
        AsyncMock(return_value=SimpleNamespace(id=ticket_id, category="bug")),
    )
    monkeypatch.setattr(
        profile.support_repo,
        "get_ticket",
        AsyncMock(
            return_value=SimpleNamespace(
                id=ticket_id, user_id=777, status="open", category="bug"
            )
        ),
    )
    record_message = AsyncMock()
    monkeypatch.setattr(profile.support_repo, "record_message", record_message)
    settings = Settings(
        bot_token="123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi",
        admin_telegram_ids=str(admin_id),
    )

    async def run():
        await dispatcher.feed_update(
            bot,
            Update(update_id=1, callback_query=callback("support:ticket")),
            session=session(),
            settings=settings,
        )
        await dispatcher.feed_update(
            bot,
            Update(update_id=2, callback_query=callback("support:category:bug")),
            session=session(),
            settings=settings,
        )
        opened_prompt = Message.edit_text.await_args.args[0]
        assert "تیکت جدید #۹۰۰" in opened_prompt
        assert "گزارش باگ" in opened_prompt
        await dispatcher.feed_update(
            bot,
            Update(update_id=3, message=message("مشکل در دریافت کتاب")),
            session=session(),
            settings=settings,
        )
        user_state = dispatcher.fsm.get_context(bot=bot, chat_id=777, user_id=777)
        assert await user_state.get_state() is None
        edit_reply_markup.assert_awaited_once_with(
            chat_id=777, message_id=101, reply_markup=None
        )
        sent.assert_awaited_once()
        ticket = sent.await_args_list[0]
        assert ticket.kwargs["chat_id"] == admin_id
        assert ticket.kwargs["reply_markup"].inline_keyboard[0][0].callback_data == (
            "support:reply:900:101"
        )
        copied.assert_awaited_once_with(
            chat_id=admin_id,
            from_chat_id=777,
            message_id=101,
            reply_to_message_id=555,
        )

        admin_user = User(id=admin_id, is_bot=False, first_name="Admin")
        admin_chat = Chat(id=admin_id, type="private")
        admin_screen = message("screen").model_copy(
            update={"chat": admin_chat, "from_user": admin_user}
        )
        admin_message = Message(
            message_id=201,
            date=datetime(2026, 11, 3, tzinfo=timezone.utc),
            chat=admin_chat,
            from_user=admin_user,
            text="پاسخ آماده است",
        )
        admin_callback = callback("support:reply:900:101").model_copy(
            update={"from_user": admin_user, "message": admin_screen}
        )
        await dispatcher.feed_update(
            bot,
            Update(update_id=4, callback_query=admin_callback),
            session=session(),
            settings=settings,
        )
        admin_state = dispatcher.fsm.get_context(bot=bot, chat_id=admin_id, user_id=admin_id)
        assert await admin_state.get_state() == profile.SupportReply.waiting_for_message.state
        admin_reply = admin_message.model_copy(update={"message_id": 202, "text": "مشکل برطرف شد."})
        await dispatcher.feed_update(
            bot,
            Update(update_id=5, message=admin_reply),
            session=session(),
            settings=settings,
        )
        assert await admin_state.get_state() is None
        assert edit_reply_markup.await_count == 2
        assert edit_reply_markup.await_args.kwargs == {
            "chat_id": admin_id,
            "message_id": 101,
            "reply_markup": None,
        }
        assert copied.await_count == 2
        assert copied.await_args.kwargs == {
            "chat_id": 777,
            "from_chat_id": admin_id,
            "message_id": 202,
            "reply_parameters": ReplyParameters(
                message_id=101, allow_sending_without_reply=True
            ),
            "reply_markup": keyboards.support_user_reply_kb(ticket_id),
        }
        assert record_message.await_count == 2
        assert record_message.await_args_list[1].args[1:] == (
            ticket_id,
            admin_id,
            "admin_reply",
        )
        assert record_message.await_args_list[0].kwargs["source_message_id"] == 101
        assert record_message.await_args_list[1].kwargs["source_message_id"] == 202
        user_reply_callback = callback("support:continue:900")
        await dispatcher.feed_update(
            bot,
            Update(update_id=6, callback_query=user_reply_callback),
            session=session(),
            settings=settings,
        )
        await dispatcher.feed_update(
            bot,
            Update(
                update_id=7,
                message=message("هنوز مشکل دارم", message_id=303),
            ),
            session=session(),
            settings=settings,
        )
        assert copied.await_count == 3
        assert copied.await_args.kwargs["message_id"] == 303
        assert sent.await_count == 2
        assert copied.await_args.kwargs["reply_to_message_id"] == 555
        follow_up = sent.await_args_list[1]
        assert "تیکت #۹۰۰" in follow_up.kwargs["text"]
        assert "گزارش باگ" in follow_up.kwargs["text"]
        assert record_message.await_count == 3

    asyncio.run(run())


def test_support_menu_clears_an_unfinished_message_state(dispatcher, telegram):
    bot, _replies = telegram
    user_state = dispatcher.fsm.get_context(bot=bot, chat_id=777, user_id=777)

    async def run():
        await user_state.set_data({"support_ticket_id": 900})
        await user_state.set_state(profile.SupportTicket.waiting_for_message)
        await dispatcher.feed_update(
            bot,
            Update(update_id=1, message=message("💬 پشتیبانی")),
            settings=Settings(bot_token="123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi"),
        )

        assert await user_state.get_state() is None

    asyncio.run(run())


def test_support_ticket_is_private_only(dispatcher, telegram):
    bot, _replies = telegram

    async def run():
        await dispatcher.feed_update(
            bot,
            Update(update_id=1, callback_query=callback("support:ticket", group=True)),
        )
        CallbackQuery.answer.assert_awaited_once_with(texts.BOOK_PRIVATE_ONLY, show_alert=True)

    asyncio.run(run())


def test_admin_ticket_filter_pagination_and_detail_preserve_context(
    dispatcher, telegram, monkeypatch
):
    bot, _replies = telegram
    ticket = SimpleNamespace(id=8, user_id=777, status="closed", category="idea")
    monkeypatch.setattr(
        profile.support_repo,
        "ticket_status_counts",
        AsyncMock(return_value={"open": 1, "resolved": 2, "closed": 9}),
    )
    list_tickets = AsyncMock(return_value=[ticket])
    monkeypatch.setattr(profile.support_repo, "list_tickets", list_tickets)
    monkeypatch.setattr(profile.support_repo, "get_ticket", AsyncMock(return_value=ticket))
    monkeypatch.setattr(profile.support_repo, "is_blocked", AsyncMock(return_value=False))
    admin = User(id=999, is_bot=False, first_name="Admin")
    user = SimpleNamespace(id=777, display_name="<Reader>", username="reader")
    database = session()
    database.get = AsyncMock(return_value=user)
    settings = Settings(
        bot_token="123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi",
        admin_telegram_ids="999",
    )

    async def run():
        queue_callback = callback("support:admin:tickets:closed:1").model_copy(
            update={"from_user": admin}
        )
        await dispatcher.feed_update(
            bot,
            Update(update_id=1, callback_query=queue_callback),
            session=database,
            settings=settings,
        )
        assert list_tickets.await_args.args[1] == "closed"
        assert list_tickets.await_args.kwargs == {"offset": 8, "limit": 8}

        detail_callback = callback("support:admin:ticket:8:closed:1").model_copy(
            update={"from_user": admin}
        )
        await dispatcher.feed_update(
            bot,
            Update(update_id=2, callback_query=detail_callback),
            session=database,
            settings=settings,
        )
        queue_rendered = Message.edit_text.await_args_list[0]
        assert "صف تیکت‌های بسته" in queue_rendered.args[0]
        rendered = Message.edit_text.await_args
        assert "تیکت #۸" in rendered.args[0]
        assert "&lt;Reader&gt;" in rendered.args[0]
        assert "@reader" in rendered.args[0]
        assert rendered.kwargs["reply_markup"].inline_keyboard[-1][0].callback_data == (
            "support:admin:tickets:closed:1"
        )

    asyncio.run(run())


def test_admin_ticket_history_replays_original_messages_with_reply_action(
    dispatcher, telegram, monkeypatch
):
    bot, _replies = telegram
    copied = AsyncMock()
    headers = AsyncMock(
        side_effect=[SimpleNamespace(message_id=501), SimpleNamespace(message_id=502)]
    )
    monkeypatch.setattr(bot, "copy_message", copied)
    monkeypatch.setattr(bot, "send_message", headers)
    ticket = SimpleNamespace(id=8, user_id=777, status="open", category="bug")
    monkeypatch.setattr(profile.support_repo, "get_ticket", AsyncMock(return_value=ticket))
    events = [
        SimpleNamespace(kind="user_message", actor_id=777, source_message_id=301),
        SimpleNamespace(kind="admin_reply", actor_id=999, source_message_id=202),
    ]
    monkeypatch.setattr(
        profile.support_repo,
        "list_ticket_messages",
        AsyncMock(return_value=(events, 2)),
    )
    settings = Settings(
        bot_token="123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi",
        admin_telegram_ids="999",
    )
    admin = User(id=999, is_bot=False, first_name="Admin")

    async def run():
        history_callback = callback("support:admin:history:8:open:0:0").model_copy(
            update={"from_user": admin}
        )
        await dispatcher.feed_update(
            bot,
            Update(update_id=1, callback_query=history_callback),
            session=session(),
            settings=settings,
        )

        assert "تاریخچهٔ تیکت #۸" in Message.edit_text.await_args.args[0]
        assert "پیام‌های ۱ تا ۲ از ۲" in Message.edit_text.await_args.args[0]
        assert headers.await_count == 2
        assert "پیام کاربر" in headers.await_args_list[0].kwargs["text"]
        assert "پاسخ پشتیبانی" in headers.await_args_list[1].kwargs["text"]
        assert copied.await_count == 2
        assert copied.await_args_list[0].kwargs == {
            "chat_id": 999,
            "from_chat_id": 777,
            "message_id": 301,
            "reply_to_message_id": 501,
            "reply_markup": keyboards.support_history_message_kb(8, 301),
        }
        assert copied.await_args_list[1].kwargs == {
            "chat_id": 999,
            "from_chat_id": 999,
            "message_id": 202,
            "reply_to_message_id": 502,
            "reply_markup": None,
        }

    asyncio.run(run())


def test_support_block_requires_admin_and_blocks_ticket_creation(dispatcher, telegram, monkeypatch):
    bot, _replies = telegram
    toggle = AsyncMock(return_value=True)
    edit_markup = AsyncMock()
    monkeypatch.setattr(Message, "edit_reply_markup", edit_markup)
    monkeypatch.setattr(profile.support_repo, "toggle_block", toggle)
    monkeypatch.setattr(
        profile.support_repo,
        "get_ticket",
        AsyncMock(return_value=SimpleNamespace(id=900, user_id=777, status="open")),
    )
    settings = Settings(
        bot_token="123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi",
        admin_telegram_ids="999",
    )

    async def run():
        unauthorized = callback("support:block:900")
        await dispatcher.feed_update(
            bot,
            Update(update_id=1, callback_query=unauthorized),
            session=session(),
            settings=settings,
        )
        CallbackQuery.answer.assert_awaited_once_with(
            texts.SUPPORT_REPLY_UNAUTHORIZED, show_alert=True
        )
        toggle.assert_not_awaited()

        admin_id = 999
        admin_user = User(id=admin_id, is_bot=False, first_name="Admin")
        admin_chat = Chat(id=admin_id, type="private")
        admin_message = message("ticket").model_copy(update={"chat": admin_chat})
        admin_callback = callback("support:block:900").model_copy(
            update={"from_user": admin_user, "message": admin_message}
        )
        admin_session = session()
        await dispatcher.feed_update(
            bot,
            Update(update_id=2, callback_query=admin_callback),
            session=admin_session,
            settings=settings,
        )
        toggle.assert_awaited_once_with(admin_session, 777, admin_id)
        edit_markup.assert_awaited_once_with(
            reply_markup=keyboards.support_ticket_detail_kb(900, "open", 777, True)
        )

        monkeypatch.setattr(profile.support_repo, "is_blocked", AsyncMock(return_value=True))
        monkeypatch.setattr(
            profile.users,
            "get_or_create",
            AsyncMock(return_value=SimpleNamespace(id=777)),
        )
        blocked_callback = callback("support:ticket")
        await dispatcher.feed_update(
            bot,
            Update(update_id=3, callback_query=blocked_callback),
            session=session(),
            settings=settings,
        )
        CallbackQuery.answer.assert_awaited_with(texts.SUPPORT_USER_BLOCKED, show_alert=True)
        assert (
            await dispatcher.fsm.get_context(bot=bot, chat_id=777, user_id=777).get_state() is None
        )

    asyncio.run(run())


def test_block_action_keeps_closed_ticket_controls(dispatcher, telegram, monkeypatch):
    bot, _replies = telegram
    monkeypatch.setattr(profile.support_repo, "toggle_block", AsyncMock(return_value=True))
    monkeypatch.setattr(
        profile.support_repo,
        "get_ticket",
        AsyncMock(
            return_value=SimpleNamespace(id=900, user_id=777, status="closed")
        ),
    )
    edit_markup = AsyncMock()
    monkeypatch.setattr(Message, "edit_reply_markup", edit_markup)
    settings = Settings(
        bot_token="123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi",
        admin_telegram_ids="999",
    )
    admin = User(id=999, is_bot=False, first_name="Admin")

    async def run():
        admin_callback = callback("support:block:900").model_copy(
            update={"from_user": admin}
        )
        await dispatcher.feed_update(
            bot,
            Update(update_id=1, callback_query=admin_callback),
            session=session(),
            settings=settings,
        )

        edit_markup.assert_awaited_once_with(
            reply_markup=keyboards.support_ticket_detail_kb(900, "closed", 777, True)
        )

    asyncio.run(run())


def test_support_close_ticket_requires_admin_and_closes(dispatcher, telegram, monkeypatch):
    bot, _replies = telegram
    ticket_id = 900
    closed = AsyncMock(return_value=SimpleNamespace(id=ticket_id, status="closed"))
    edit_markup = AsyncMock()
    send_message = AsyncMock()
    monkeypatch.setattr(Message, "edit_reply_markup", edit_markup)
    monkeypatch.setattr(bot, "send_message", send_message)
    monkeypatch.setattr(
        profile.support_repo,
        "get_ticket",
        AsyncMock(
            return_value=SimpleNamespace(
                id=ticket_id, user_id=777, status="open", category="bug"
            )
        ),
    )
    monkeypatch.setattr(profile.support_repo, "close_ticket", closed)
    monkeypatch.setattr(profile.support_repo, "is_blocked", AsyncMock(return_value=False))
    monkeypatch.setattr(
        profile.support_repo, "first_user_message_id", AsyncMock(return_value=101)
    )
    settings = Settings(
        bot_token="123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi",
        admin_telegram_ids="999",
    )

    async def run():
        unauthorized = callback("support:close:900")
        admin_session = session()
        await dispatcher.feed_update(
            bot,
            Update(update_id=1, callback_query=unauthorized),
            session=admin_session,
            settings=settings,
        )
        CallbackQuery.answer.assert_awaited_with(texts.SUPPORT_REPLY_UNAUTHORIZED, show_alert=True)
        closed.assert_not_awaited()

        admin_user = User(id=999, is_bot=False, first_name="Admin")
        admin_chat = Chat(id=999, type="private")
        admin_screen = message("ticket").model_copy(update={"chat": admin_chat})
        admin_callback = callback("support:close:900").model_copy(
            update={"from_user": admin_user, "message": admin_screen}
        )
        await dispatcher.feed_update(
            bot,
            Update(update_id=2, callback_query=admin_callback),
            session=admin_session,
            settings=settings,
        )
        closed.assert_not_awaited()
        edit_markup.assert_awaited_once_with(
            reply_markup=keyboards.support_close_confirm_kb(ticket_id)
        )

        confirm_callback = callback("support:close_confirm:900").model_copy(
            update={"from_user": admin_user, "message": admin_screen}
        )
        await dispatcher.feed_update(
            bot,
            Update(update_id=3, callback_query=confirm_callback),
            session=admin_session,
            settings=settings,
        )
        closed.assert_not_awaited()
        admin_state = dispatcher.fsm.get_context(bot=bot, chat_id=999, user_id=999)
        assert await admin_state.get_state() == profile.SupportClose.waiting_for_comment.state
        assert Message.edit_text.await_args.args[0] == texts.SUPPORT_CLOSE_COMMENT_PROMPT
        assert Message.edit_text.await_args.kwargs["reply_markup"] == (
            keyboards.support_close_comment_kb(ticket_id)
        )

        skip_callback = callback("support:close_skip:900").model_copy(
            update={"from_user": admin_user, "message": admin_screen}
        )
        await dispatcher.feed_update(
            bot,
            Update(update_id=4, callback_query=skip_callback),
            session=admin_session,
            settings=settings,
        )
        closed.assert_awaited_once_with(admin_session, ticket_id, 999)
        assert edit_markup.await_count == 1
        send_message.assert_awaited_once_with(
            chat_id=777,
            text=texts.SUPPORT_TICKET_CLOSED_NOTICE.format(
                ticket_id="۹۰۰", category=texts.SUPPORT_CATEGORIES["bug"]
            ),
            reply_markup=keyboards.support_user_reply_kb(ticket_id, status="closed"),
            reply_parameters=ReplyParameters(
                message_id=101, allow_sending_without_reply=True
            ),
        )

    asyncio.run(run())


def test_admin_close_comment_is_sent_as_reply_to_original_request(
    dispatcher, telegram, monkeypatch
):
    bot, _replies = telegram
    ticket_id = 900
    ticket = SimpleNamespace(
        id=ticket_id, user_id=777, status="open", category="bug"
    )
    copied = AsyncMock()
    sent = AsyncMock()
    edit_text = AsyncMock()
    monkeypatch.setattr(bot, "copy_message", copied)
    monkeypatch.setattr(bot, "send_message", sent)
    monkeypatch.setattr(bot, "edit_message_text", edit_text)
    monkeypatch.setattr(profile.support_repo, "get_ticket", AsyncMock(return_value=ticket))
    monkeypatch.setattr(profile.support_repo, "first_user_message_id", AsyncMock(return_value=101))
    record_message = AsyncMock()
    closed = AsyncMock(return_value=ticket)
    monkeypatch.setattr(profile.support_repo, "record_message", record_message)
    monkeypatch.setattr(profile.support_repo, "close_ticket", closed)
    monkeypatch.setattr(profile.support_repo, "is_blocked", AsyncMock(return_value=False))
    settings = Settings(
        bot_token="123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi",
        admin_telegram_ids="999",
    )
    admin = User(id=999, is_bot=False, first_name="Admin")
    admin_chat = Chat(id=999, type="private")
    admin_screen = message("ticket").model_copy(update={"chat": admin_chat})
    database = session()

    async def run():
        close_callback = callback("support:close:900").model_copy(
            update={"from_user": admin, "message": admin_screen}
        )
        await dispatcher.feed_update(
            bot,
            Update(update_id=1, callback_query=close_callback),
            session=database,
            settings=settings,
        )
        confirm_callback = callback("support:close_confirm:900").model_copy(
            update={"from_user": admin, "message": admin_screen}
        )
        await dispatcher.feed_update(
            bot,
            Update(update_id=2, callback_query=confirm_callback),
            session=database,
            settings=settings,
        )

        close_state = dispatcher.fsm.get_context(bot=bot, chat_id=999, user_id=999)
        assert await close_state.get_state() == profile.SupportClose.waiting_for_comment.state
        final_comment = Message(
            message_id=303,
            date=datetime(2026, 12, 2, tzinfo=timezone.utc),
            chat=admin_chat,
            from_user=admin,
            text="مشکل پیگیری و برطرف شد.",
        )
        await dispatcher.feed_update(
            bot,
            Update(update_id=3, message=final_comment),
            session=database,
            settings=settings,
        )

        copied.assert_awaited_once_with(
            chat_id=777,
            from_chat_id=999,
            message_id=303,
            reply_parameters=ReplyParameters(
                message_id=101, allow_sending_without_reply=True
            ),
        )
        record_message.assert_awaited_once_with(
            database, ticket_id, 999, "admin_reply", source_message_id=303
        )
        closed.assert_awaited_once()
        sent.assert_awaited_once_with(
            chat_id=777,
            text=texts.SUPPORT_TICKET_CLOSED_NOTICE.format(
                ticket_id="۹۰۰", category=texts.SUPPORT_CATEGORIES["bug"]
            ),
            reply_markup=keyboards.support_user_reply_kb(ticket_id, status="closed"),
            reply_parameters=ReplyParameters(
                message_id=101, allow_sending_without_reply=True
            ),
        )
        assert await close_state.get_state() is None

    asyncio.run(run())


def test_support_reopen_ticket_resolved(dispatcher, telegram, monkeypatch):
    bot, _replies = telegram
    ticket_id = 900
    reopened = AsyncMock(return_value=SimpleNamespace(id=ticket_id, status="open"))
    edit_markup = AsyncMock()
    monkeypatch.setattr(Message, "edit_reply_markup", edit_markup)
    monkeypatch.setattr(
        profile.support_repo,
        "get_ticket",
        AsyncMock(return_value=SimpleNamespace(id=ticket_id, user_id=777, status="resolved")),
    )
    monkeypatch.setattr(profile.support_repo, "reopen_ticket", reopened)
    settings = Settings(
        bot_token="123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi",
        admin_telegram_ids="999",
    )

    async def run():
        user = User(id=777, is_bot=False, first_name="Reader")
        user_session = session()
        user_callback = callback("support:reopen:900").model_copy(
            update={"from_user": user}
        )
        await dispatcher.feed_update(
            bot,
            Update(update_id=1, callback_query=user_callback),
            session=user_session,
            settings=settings,
        )
        reopened.assert_awaited_once_with(user_session, ticket_id, 777)
        edit_markup.assert_awaited_once_with(
            reply_markup=keyboards.support_user_reply_kb(ticket_id, status="open")
        )

    asyncio.run(run())


def test_admin_reopen_notifies_ticket_owner(dispatcher, telegram, monkeypatch):
    bot, _replies = telegram
    ticket_id = 900
    send_message = AsyncMock()
    monkeypatch.setattr(bot, "send_message", send_message)
    monkeypatch.setattr(
        profile.support_repo,
        "get_ticket",
        AsyncMock(
            return_value=SimpleNamespace(
                id=ticket_id, user_id=777, status="closed", category="bug"
            )
        ),
    )
    monkeypatch.setattr(
        profile.support_repo, "reopen_ticket", AsyncMock(return_value=None)
    )
    monkeypatch.setattr(profile.support_repo, "is_blocked", AsyncMock(return_value=False))
    settings = Settings(
        bot_token="123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi",
        admin_telegram_ids="999",
    )
    admin = User(id=999, is_bot=False, first_name="Admin")

    async def run():
        admin_callback = callback("support:reopen:900").model_copy(
            update={"from_user": admin}
        )
        await dispatcher.feed_update(
            bot,
            Update(update_id=1, callback_query=admin_callback),
            session=session(),
            settings=settings,
        )

        send_message.assert_awaited_once_with(
            chat_id=777,
            text=texts.SUPPORT_TICKET_REOPENED.format(ticket_id="۹۰۰"),
            reply_markup=keyboards.support_user_reply_kb(ticket_id),
        )

    asyncio.run(run())


def test_stale_user_reply_button_becomes_reopen_action(dispatcher, telegram, monkeypatch):
    bot, _replies = telegram
    ticket_id = 900
    edit_markup = AsyncMock()
    monkeypatch.setattr(Message, "edit_reply_markup", edit_markup)
    monkeypatch.setattr(
        profile.support_repo,
        "get_ticket",
        AsyncMock(
            return_value=SimpleNamespace(
                id=ticket_id, user_id=777, status="resolved", category="question"
            )
        ),
    )
    monkeypatch.setattr(profile.support_repo, "is_blocked", AsyncMock(return_value=False))

    async def run():
        await dispatcher.feed_update(
            bot,
            Update(update_id=1, callback_query=callback("support:continue:900")),
            session=session(),
        )

        CallbackQuery.answer.assert_awaited_with(texts.SUPPORT_TICKET_NOT_OPEN, show_alert=True)
        edit_markup.assert_awaited_once_with(
            reply_markup=keyboards.support_user_reply_kb(ticket_id, status="resolved")
        )

    asyncio.run(run())


def test_auto_resolved_ticket_notifies_owner_after_commit(telegram, monkeypatch):
    bot, _replies = telegram
    database = session()

    class SessionPool:
        def __call__(self):
            return self

        async def __aenter__(self):
            return database

        async def __aexit__(self, *_args):
            return False

    async def send_message(**kwargs):
        assert database.commit.await_count == 1
        return kwargs

    send_message_mock = AsyncMock(side_effect=send_message)
    monkeypatch.setattr(bot, "send_message", send_message_mock)
    monkeypatch.setattr(
        scheduler.support_repo,
        "auto_close_stale_tickets",
        AsyncMock(return_value=[(8, 777, "bug")]),
    )

    async def run():
        resolved = await scheduler.auto_close_stale_tickets_once(bot, SessionPool())

        assert resolved == 1
        send_message_mock.assert_awaited_once_with(
            chat_id=777,
            text=texts.SUPPORT_TICKET_RESOLVED_NOTICE.format(
                ticket_id="۸", category=texts.SUPPORT_CATEGORIES["bug"]
            ),
            reply_markup=keyboards.support_user_reply_kb(8, status="resolved"),
        )

    asyncio.run(run())


def test_catalog_add_creates_personal_book_without_page_count(dispatcher, telegram, monkeypatch):
    bot, _replies = telegram
    created = book()
    created.total_pages = None
    created.catalog_message_id = 201
    created.status = "planned"
    monkeypatch.setattr(
        catalog.book_catalog,
        "get_entry",
        AsyncMock(
            return_value=SimpleNamespace(
                message_id=201,
                file_name="Book title.pdf",
                caption_preview=None,
                media_type="Document",
            )
        ),
    )
    monkeypatch.setattr(
        catalog.users, "get_or_create", AsyncMock(return_value=SimpleNamespace(id=777))
    )
    add = AsyncMock(return_value=("ok", created))
    monkeypatch.setattr(catalog.books_repo, "add", add)
    database = session()
    settings = Settings(
        bot_token="123456:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghi",
        channel_catalog_channel_username="BOOKzMA",
    )

    async def run():
        await dispatcher.feed_update(
            bot,
            Update(update_id=1, callback_query=callback("catalog:add:201")),
            session=database,
            settings=settings,
        )
        add.assert_awaited_once_with(
            database, 777, "Book title", None, None, catalog_message_id=201
        )
        database.commit.assert_awaited_once()
        markup = Message.edit_text.await_args.kwargs["reply_markup"]
        buttons = [button for row in markup.inline_keyboard for button in row]
        assert any(button.callback_data == "catalog:download:201" for button in buttons)
        assert any(button.url == "https://t.me/BOOKzMA/201" for button in buttons)

    asyncio.run(run())


def test_book_page_logging_requires_a_total_page_count(dispatcher, telegram, monkeypatch):
    bot, _replies = telegram
    item = book()
    item.total_pages = None
    item.status = "planned"
    monkeypatch.setattr(
        books.books_repo,
        "get_progress",
        AsyncMock(return_value=BookProgress(item, 0)),
    )

    async def run():
        await dispatcher.feed_update(
            bot,
            Update(update_id=1, callback_query=callback("book:log:1")),
            session=session(),
        )
        CallbackQuery.answer.assert_awaited_once_with(
            texts.BOOK_PAGE_COUNT_MISSING, show_alert=True
        )

    asyncio.run(run())


def test_catalog_book_can_set_page_count_later(dispatcher, telegram, monkeypatch):
    bot, replies = telegram
    item = book()
    item.total_pages = None
    item.status = "planned"
    updated = BookProgress(item, 0)
    monkeypatch.setattr(books.books_repo, "get_progress", AsyncMock(return_value=updated))
    set_pages = AsyncMock(return_value=("ok", updated))
    monkeypatch.setattr(books.books_repo, "set_total_pages", set_pages)
    register = AsyncMock()
    monkeypatch.setattr(books, "register_reading", register)
    database = session()

    async def run():
        state = dispatcher.fsm.get_context(bot=bot, chat_id=777, user_id=777)
        await state.clear()
        await dispatcher.feed_update(
            bot,
            Update(update_id=1, callback_query=callback("book:set_pages:1")),
            session=database,
        )
        assert await state.get_state() == books.SetBookPages.waiting_for_total_pages.state
        await dispatcher.feed_update(
            bot,
            Update(update_id=2, message=message("۱۰۰")),
            session=database,
        )
        set_pages.assert_awaited_once_with(database, 777, 1, 100)
        database.commit.assert_awaited_once()
        assert await state.get_state() is None
        assert "Synthetic book" in replies.call_args.args[0]
        register.assert_not_awaited()

    asyncio.run(run())
