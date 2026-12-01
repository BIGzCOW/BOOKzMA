import asyncio
import sqlite3
from collections import defaultdict
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from BOOKzMA import keyboards, texts
from BOOKzMA.bot import ADMIN_COMMANDS
from BOOKzMA.handlers.catalog import _book_title
from BOOKzMA.repositories import support as support_repo
from BOOKzMA.services.books import normalize_author, normalize_title, progress_percent
from BOOKzMA.services.book_catalog_sync import (
    _read_source_batch,
    clean_caption,
    seconds_until_next_sync,
)
from BOOKzMA.utils import parse_positive_int


def test_book_text_normalization_and_limits():
    assert normalize_title("  سمفونی   مردگان  ") == "سمفونی مردگان"
    assert normalize_author("  عباس   معروفی ") == "عباس معروفی"
    assert normalize_title("   ") is None
    assert normalize_author("x" * 201) is None


def test_page_number_parsing_accepts_persian_digits_and_bounds_values():
    assert parse_positive_int("۱۲۳", 100_000) == 123
    assert parse_positive_int("٠٧", 100_000) == 7
    assert parse_positive_int("0", 100_000) is None
    assert parse_positive_int("12.5", 100_000) is None
    assert parse_positive_int("100001", 100_000) is None


def test_support_ticket_list_filters_sorts_and_paginates():
    async def run():
        tickets = [object()]
        session = SimpleNamespace(scalars=AsyncMock(return_value=tickets))

        result = await support_repo.list_tickets(session, "open", offset=8, limit=8)

        statement = session.scalars.await_args.args[0]
        sql = str(statement.compile(compile_kwargs={"literal_binds": True}))
        assert result == tickets
        assert "support_tickets.status = 'open'" in sql
        assert "ORDER BY support_tickets.updated_at DESC, support_tickets.id DESC" in sql
        assert "LIMIT 8 OFFSET 8" in sql


    asyncio.run(run())


def test_support_ticket_history_query_pages_message_refs_only():
    newest = SimpleNamespace(id=12)
    older = SimpleNamespace(id=11)
    session = SimpleNamespace(
        scalar=AsyncMock(return_value=8),
        scalars=AsyncMock(return_value=[older, newest]),
    )

    async def run():
        events, total = await support_repo.list_ticket_messages(
            session, 70, offset=5, limit=5
        )

        count_query = session.scalar.await_args.args[0]
        page_query = session.scalars.await_args.args[0]
        count_sql = str(count_query.compile(compile_kwargs={"literal_binds": True}))
        page_sql = str(page_query.compile(compile_kwargs={"literal_binds": True}))
        assert "support_events.source_message_id IS NOT NULL" in count_sql
        assert "support_events.source_message_id IS NOT NULL" in page_sql
        assert "ORDER BY support_events.id ASC" in page_sql
        assert "LIMIT 5 OFFSET 5" in page_sql
        assert events == [older, newest]
        assert total == 8

    asyncio.run(run())


def test_support_ticket_first_user_message_id_uses_oldest_reference():
    session = SimpleNamespace(scalar=AsyncMock(return_value=12345))

    async def run():
        message_id = await support_repo.first_user_message_id(session, 70)

        statement = session.scalar.await_args.args[0]
        sql = str(statement.compile(compile_kwargs={"literal_binds": True}))
        assert "support_events.kind = 'user_message'" in sql
        assert "ORDER BY support_events.id ASC" in sql
        assert "LIMIT 1" in sql
        assert message_id == 12345

    asyncio.run(run())


def test_support_category_creates_a_new_ticket_number_each_time():
    tickets = []

    async def assign_id():
        tickets[-1].id = len(tickets)

    session = SimpleNamespace(
        add=Mock(side_effect=tickets.append), flush=AsyncMock(side_effect=assign_id)
    )

    async def run():
        first = await support_repo.create_ticket(session, 70, "bug")
        second = await support_repo.create_ticket(session, 70, "idea")

        assert first.id == 1
        assert second.id == 2
        assert first.category == "bug"
        assert second.category == "idea"
        assert first.user_id == second.user_id == 70

    asyncio.run(run())


def test_support_auto_resolve_uses_last_activity_not_ticket_age(monkeypatch):
    ticket = SimpleNamespace(
        id=8, user_id=70, status="open", closed_at=None, category="bug"
    )
    session = SimpleNamespace(
        scalars=AsyncMock(return_value=[ticket.id]),
        get=AsyncMock(return_value=ticket),
        flush=AsyncMock(),
    )
    record_message = AsyncMock()
    monkeypatch.setattr(support_repo, "record_message", record_message)

    async def run():
        resolved = await support_repo.auto_close_stale_tickets(session, days=7)

        statement = session.scalars.await_args.args[0]
        sql = str(statement.compile(compile_kwargs={"literal_binds": True}))
        assert "support_tickets.updated_at <" in sql
        assert "support_tickets.created_at <" not in sql
        assert resolved == [(ticket.id, ticket.user_id, ticket.category)]
        assert ticket.status == "resolved"
        assert isinstance(ticket.closed_at, datetime)
        assert ticket.closed_at.tzinfo == timezone.utc
        record_message.assert_awaited_once_with(session, ticket.id, 0, "status_change")

    asyncio.run(run())


def test_support_status_transitions_are_idempotent(monkeypatch):
    closed = SimpleNamespace(id=8, status="closed")
    opened = SimpleNamespace(id=9, status="open")
    session = SimpleNamespace(get=AsyncMock(side_effect=[closed, opened]))
    record_message = AsyncMock()
    monkeypatch.setattr(support_repo, "record_message", record_message)

    async def run():
        assert await support_repo.close_ticket(session, 8, 70) is closed
        assert await support_repo.reopen_ticket(session, 9, 70) is opened
        record_message.assert_not_awaited()

    asyncio.run(run())


def test_support_ticket_keyboards_show_persian_numbers_and_valid_actions():
    ticket = SimpleNamespace(id=8, status="open", category="bug")
    markup = keyboards.support_admin_tickets_kb(
        [ticket], status_filter="open", page=0, page_count=2, counts={"open": 9}
    )
    ticket_button = markup.inline_keyboard[2][0]
    assert ticket_button.text.startswith("#۸ · باز · 🐛")
    assert ticket_button.callback_data == "support:admin:ticket:8:open:0"
    assert markup.inline_keyboard[3][0].callback_data == "support:admin:tickets:open:1"

    closed_markup = keyboards.support_user_reply_kb(8, status="closed")
    assert closed_markup.inline_keyboard[0][0].callback_data == "support:reopen:8"

    detail = keyboards.support_ticket_detail_kb(8, "closed", 70, False)
    assert detail.inline_keyboard[0][0].callback_data == "support:reopen:8"
    assert all(
        button.callback_data != "support:reply:8"
        for row in detail.inline_keyboard
        for button in row
    )

    close_actions = keyboards.support_close_comment_kb(8)
    assert close_actions.inline_keyboard[0][0].callback_data == "support:close_skip:8"
    assert close_actions.inline_keyboard[0][1].callback_data == "support:close_cancel:8"


def test_ticket_management_uses_admin_menu_not_a_command():
    assert "tickets" not in {command.command for command in ADMIN_COMMANDS}
    assert any(
        button.callback_data == "support:admin:tickets"
        for row in keyboards.admin_kb().inline_keyboard
        for button in row
    )


def test_progress_percent_is_bounded():
    assert progress_percent(0, 320) == 0
    assert progress_percent(80, 320) == 25
    assert progress_percent(320, 320) == 100
    assert progress_percent(400, 320) == 100
    assert progress_percent(1, 0) == 0
    assert progress_percent(199, 200) == 99
    assert progress_percent(99_999, 100_000) == 99
    assert progress_percent(-1, 100) == 0


def test_catalog_caption_removes_channel_signature_and_limits_preview():
    _display, preview, searchable = clean_caption(
        "عنوان کتاب @BOOKzMA\nاین توضیح t.me/BOOKzMA ادامه دارد.", "BOOKzMA"
    )

    assert "BOOKzMA" not in searchable
    assert "t.me" not in searchable
    assert searchable.startswith("عنوان کتاب")
    assert len(preview) <= 221


def test_catalog_results_show_escaped_snippets_and_file_metadata():
    rendered = texts.catalog_results(
        "عنوان",
        1,
        1,
        [("Book.pdf", "A short <snippet> & note", "Document", "application/pdf", 1024)],
    )

    assert "Book.pdf" in rendered
    assert "A short &lt;snippet&gt; &amp; note" in rendered
    assert "فرمت: pdf" in rendered
    assert "حجم:" in rendered


def test_catalog_result_buttons_use_persian_positions_to_match_details():
    markup = keyboards.catalog_results_kb(
        [(201, "Same title.pdf"), (202, "Same title.epub")],
        offset=6,
        has_previous=True,
        has_next=False,
    )
    labels = [button.text for row in markup.inline_keyboard[:2] for button in row]

    assert labels == ["📚 ۷. Same title.pdf", "📚 ۸. Same title.epub"]


def test_catalog_batch_reads_only_main_channel_metadata(tmp_path):
    database_path = tmp_path / "channel_data.db"
    connection = sqlite3.connect(database_path)
    connection.executescript(
        """
        CREATE TABLE channels (id INTEGER, username TEXT, is_main INTEGER);
        CREATE TABLE messages (
            id INTEGER, message_id INTEGER, channel_id INTEGER, file_name TEXT,
            file_size INTEGER, mime_type TEXT, media_type TEXT, date TEXT,
            text TEXT, in_main INTEGER, is_duplicate INTEGER, raw_data TEXT
        );
        INSERT INTO channels VALUES (24, 'BOOKzMA', 1);
        INSERT INTO channels VALUES (25, 'other', 0);
        INSERT INTO messages VALUES
            (10, 100, 24, 'Book.pdf', 1000, 'application/pdf', 'Document',
             '2026-11-03', 'A useful caption @BOOKzMA', 1, 0, 'PRIVATE_RAW');
        INSERT INTO messages VALUES
            (11, 101, 25, 'Other.pdf', 2000, 'application/pdf', 'Document',
             '2026-11-03', 'other channel', 0, 0, 'PRIVATE_RAW');
        INSERT INTO messages VALUES
            (12, 102, 24, 'Rejected.pdf', 3000, 'application/pdf', 'Document',
             '2026-11-03', 'duplicate', 1, 1, 'PRIVATE_RAW');
        """
    )
    connection.close()

    batch = _read_source_batch(database_path, "BOOKzMA", 0, 100)

    assert batch.source_rows == 2
    assert batch.next_source_row_id == 12
    assert len(batch.entries) == 1
    assert batch.entries[0]["message_id"] == 100
    assert batch.entries[0]["caption_search"] == "a useful caption"
    assert "raw_data" not in batch.entries[0]


def test_catalog_sync_waits_until_the_next_configured_utc_hour():
    from datetime import datetime, timezone

    before = datetime(2026, 11, 7, 2, 0, tzinfo=timezone.utc)
    at_hour = datetime(2026, 11, 7, 3, 0, tzinfo=timezone.utc)
    after = datetime(2026, 11, 7, 4, 0, tzinfo=timezone.utc)

    assert seconds_until_next_sync(before, 3) == 3600
    assert seconds_until_next_sync(at_hour, 3) == 24 * 3600
    assert seconds_until_next_sync(after, 3) == 23 * 3600


def test_book_text_escapes_user_values_and_callbacks_stay_bounded():
    detail = texts.book_detail("<script>", "A & B", 10, 100, "reading")

    assert "<script>" not in detail
    assert "&lt;script&gt;" in detail
    assert "A &amp; B" in detail

    markup = keyboards.book_detail_kb(2_147_483_647, "reading")
    callback_values = [
        button.callback_data
        for row in markup.inline_keyboard
        for button in row
        if button.callback_data is not None
    ]
    assert callback_values
    assert all(len(value.encode()) <= 64 for value in callback_values)


def test_catalog_channel_handle_is_removed_from_filename_and_library_title():
    file_name = "@Blue_library  درود بر کاتالونیا.pdf"

    result = texts.catalog_result(file_name, None, 682_629, "application/pdf")
    title = _book_title(file_name, None, "Document", 17)

    assert "@Blue_library" not in result
    assert "درود بر کاتالونیا.pdf" in result
    assert title == "درود بر کاتالونیا"


def test_embedded_channel_handle_keeps_file_extension_and_is_hidden_from_search_title():
    file_name = "برونرپوست@EppiccNURSE.pdf"

    assert texts.catalog_result(file_name, None, 1024, "application/pdf").startswith(
        "📚 <b>برونرپوست.pdf</b>"
    )
    assert _book_title(file_name, None, "Document", 289_334) == "برونرپوست"
    assert "@EppiccNURSE" not in texts.book_detail(file_name, None, 0, 100, "reading")
    assert "@EppiccNURSE" not in texts.pages_logged(file_name, 10, 10, 100, False, "استریک ثبت شد")


def test_catalog_file_size_is_rounded_to_one_decimal_place():
    result = texts.catalog_result("کتاب.pdf", None, 21_999_999, "application/pdf")

    assert "حجم: ۲۱ مگابایت" in result


def test_catalog_mime_type_is_escaped_in_html_output():
    result = texts.catalog_result("کتاب.pdf", None, None, "application/<b>spoof</b>")

    assert "فرمت: &lt;b&gt;spoof&lt;/b&gt;" in result
    assert "فرمت: <b>spoof</b>" not in result


def test_admin_dashboard_shows_book_archive_and_page_session_metrics():
    stats = defaultdict(
        int,
        {
            "archived_books": 4,
            "books_added_7d": 3,
            "books_archived_7d": 2,
            "books_restored_7d": 1,
            "catalog_searches_7d": 15,
            "catalog_searches_30d": 42,
            "catalog_result_pages_7d": 20,
            "catalog_results_shown_7d": 86,
            "catalog_empty_searches_7d": 3,
            "catalog_books_added_7d": 5,
            "catalog_downloads_succeeded_7d": 7,
            "catalog_downloads_failed_7d": 1,
            "page_sessions_7d": 8,
            "pages_7d": 120,
            "page_counts_set_7d": 2,
            "support_tickets_open": 5,
            "support_tickets_7d": 3,
            "support_messages_7d": 9,
            "support_replies_7d": 8,
            "support_blocked_users": 1,
        },
    )

    report = texts.admin_dashboard(stats, [])

    assert "آرشیوشده: ۴" in report
    assert "افزوده ۷ روزه: ۳" in report
    assert "آرشیو/بازگردانی ۷ روزه: ۲ / ۱" in report
    assert "خصوصی ۷/۳۰ روزه: ۱۵ / ۴۲" in report
    assert "صفحه/نتیجه/بی‌نتیجهٔ ۷روزه: ۲۰ / ۸۶ / ۳" in report
    assert "افزوده به کتابخانه: ۵" in report
    assert "فایل ارسال شده ۷ روزه: ۷ / ناموفق: ۱" in report
    assert "نشست/صفحه مطالعه ۷ روزه: ۸ / ۱۲۰" in report
    assert "تنظیم تعداد صفحات ۷ روزه: ۲" in report
    assert "تیکت باز/جدید: ۵ / ۳" in report
    assert "پیام/پاسخ ۷روزه: ۹ / ۸" in report
    assert "مسدود: ۱" in report


def test_catalog_book_details_offer_download_and_channel_link():
    markup = keyboards.book_detail_with_pages_kb(
        1,
        "reading",
        has_page_count=True,
        catalog_message_id=358_266,
        catalog_url="https://t.me/BOOKzMA/358266",
    )
    buttons = [button for row in markup.inline_keyboard for button in row]

    assert any(button.callback_data == "catalog:download:358266" for button in buttons)
    link_button = next(button for button in buttons if button.url is not None)
    assert link_button.url == "https://t.me/BOOKzMA/358266"
    assert link_button.style is None
    assert "style" not in link_button.model_dump(exclude_none=True)


def test_archived_shelf_keyboard_has_separate_navigation_and_pagination():
    markup = keyboards.bookshelf_kb(
        [(8, "Old@EppiccNURSE title", "archived")],
        page=1,
        has_previous=True,
        has_next=True,
        can_add=False,
        archived=True,
    )
    callbacks = [
        button.callback_data
        for row in markup.inline_keyboard
        for button in row
        if button.callback_data is not None
    ]

    assert "books:archive:p:0" in callbacks
    assert "books:archive:p:2" in callbacks
    assert "books" in callbacks
    assert "books:p:0" not in callbacks
    labels = [button.text for row in markup.inline_keyboard for button in row]
    assert all("@EppiccNURSE" not in label for label in labels)


def test_archived_book_detail_offers_restore_instead_of_archive():
    markup = keyboards.book_detail_with_pages_kb(42, "archived", has_page_count=True)
    callbacks = [
        button.callback_data
        for row in markup.inline_keyboard
        for button in row
        if button.callback_data is not None
    ]
    labels = [button.text for row in markup.inline_keyboard for button in row]

    assert "book:restore:42" in callbacks
    assert "book:archive:42" not in callbacks
    assert any("بازگردانی" in label for label in labels)
    assert markup.inline_keyboard[0][0].style == "success"


def test_finished_book_detail_offers_archive_alongside_catalog_actions():
    markup = keyboards.book_detail_with_pages_kb(
        42,
        "finished",
        has_page_count=True,
        catalog_message_id=358_266,
        catalog_url="https://t.me/BOOKzMA/358266",
    )
    buttons = [button for row in markup.inline_keyboard for button in row]
    callbacks = {button.callback_data for button in buttons if button.callback_data}
    labels = [button.text for button in buttons]

    assert "catalog:download:358266" in callbacks
    assert "book:archive:42" in callbacks
    assert not any(callback in callbacks for callback in ("book:log:42", "book:set_pages:42"))
    assert any("آرشیو کتاب" in label for label in labels)


def test_book_detail_and_note_page_offer_private_note_actions():
    detail = keyboards.book_detail_with_pages_kb(42, "archived", has_page_count=True, has_note=True)
    note = keyboards.book_note_kb(42, has_note=True)
    detail_callbacks = {button.callback_data for row in detail.inline_keyboard for button in row}
    note_callbacks = {button.callback_data for row in note.inline_keyboard for button in row}

    assert "book:note:42" in detail_callbacks
    assert "book:note:edit:42" in note_callbacks
    assert "book:note:clear:42" in note_callbacks
    assert "book:open:42" in note_callbacks


def test_book_note_display_escapes_title_and_user_text():
    rendered = texts.book_note("<Book>", "<b>private</b> & personal")

    assert "&lt;Book&gt;" in rendered
    assert "&lt;b&gt;private&lt;/b&gt; &amp; personal" in rendered


def test_buddy_intro_discloses_reading_status_and_streak():
    assert "وضعیت مطالعهٔ امروز" in texts.BUDDY_INTRO
    assert "استریک" in texts.BUDDY_INTRO


def test_insights_menu_only_promises_the_available_weekly_card():
    rendered = texts.insights_menu(5, 12, 1)

    assert "کارت این هفته" in rendered
    assert "عکس" in rendered
    assert "ارسال خودکار" in rendered


def test_inline_button_styles_are_consistent_by_action():
    home = keyboards.home_kb(read_today=False)
    home_buttons = [button for row in home.inline_keyboard for button in row]
    styles = {button.callback_data: button.style for button in home_buttons}

    assert styles["read"] == "success"
    assert list(styles) == ["read"]

    detail = keyboards.book_detail_kb(7, "reading")
    detail_buttons = [button for row in detail.inline_keyboard for button in row]
    detail_styles = {button.callback_data: button.style for button in detail_buttons}
    assert detail_styles["book:log:7"] == "success"
    assert detail_styles["book:archive:7"] == "danger"

    archived = keyboards.book_detail_kb(7, "archived")
    restore = archived.inline_keyboard[0][0]
    assert restore.callback_data == "book:restore:7"
    assert restore.style == "success"


def test_home_offers_direct_page_logging_for_started_books():
    for read_today in (False, True):
        home = keyboards.home_kb(
            read_today=read_today,
            reading_books=[(42, "A current book")],
        )
        buttons = [button for row in home.inline_keyboard for button in row]
        callbacks = {button.callback_data for button in buttons}

        assert "book:log:42" in callbacks
        assert any("A current book" in button.text for button in buttons)
        assert ("read" not in callbacks) is read_today


def test_home_without_started_books_keeps_daily_read_and_offers_the_shelf():
    home = keyboards.home_kb(read_today=False, reading_books=[])
    callbacks = {
        button.callback_data
        for row in home.inline_keyboard
        for button in row
        if button.callback_data
    }

    assert "read" in callbacks
    assert "books" in callbacks


def test_home_does_not_understate_the_number_of_hidden_books():
    reading_books = tuple((f"Book {index}", index, 100) for index in range(1, 5))

    rendered = texts.home(0, 0, "□□□□□□□", False, 0, reading_books=reading_books)

    assert "برای دیدن بقیه" in rendered
    assert "کتاب دیگر" not in rendered


def test_streak_leaderboard_shows_only_top_25_and_escapes_names():
    scores = [(30 - index, "<reader>" if index == 0 else f"reader {index}") for index in range(30)]

    leaderboard = texts.streak_leaderboard(scores)

    assert leaderboard.count("\n") == 25
    assert "&lt;reader&gt;" in leaderboard
    assert "reader 24" in leaderboard
    assert "reader 25" not in leaderboard


def test_leaderboard_toggle_colors_follow_the_action():
    opted_in = keyboards.profile_kb(opt_out=False).inline_keyboard[0][0]
    opted_out = keyboards.profile_kb(opt_out=True).inline_keyboard[0][0]

    assert opted_in.style == "danger"
    assert opted_out.style == "success"


def test_library_label_uses_requested_spelling():
    assert "کتابخانهٔ" not in keyboards.menu_kb().keyboard[1][0].text
    assert "کتابخانهٔ" not in texts.bookshelf(0, 0)


def test_reply_menus_group_secondary_destinations():
    main_labels = [button.text for row in keyboards.menu_kb().keyboard for button in row]
    profile_labels = [
        button.text for row in keyboards.profile_menu_kb(opt_out=False).keyboard for button in row
    ]
    settings_labels = [
        button.text for row in keyboards.profile_settings_menu_kb().keyboard for button in row
    ]
    more_labels = [
        button.text for row in keyboards.more_menu_kb(is_admin=True).keyboard for button in row
    ]

    assert main_labels == [
        f"📖 {texts.LOG_READING}",
        f"📚 {texts.LIBRARY}",
        f"🔎 {texts.SEARCH}",
        f"🏠 {texts.HOME_LABEL}",
        f"••• {texts.MORE_LABEL}",
    ]
    assert "🌍 منطقه زمانی" not in main_labels
    assert "🌍 منطقه زمانی" in settings_labels
    assert "⏰ یادآورها" in settings_labels
    assert "🏅 لیدربورد" in more_labels
    assert "⚙️ مدیریت ربات" in more_labels
    assert "➖ خروج از لیدربورد" in profile_labels
    assert "👤 پروفایل" in more_labels
    assert "🪥 مسباک" in more_labels
    assert "🤝 رفیق مطالعه" in more_labels


def test_bookshelf_summary_lists_started_books_and_all_categories():
    screen = texts.bookshelf(
        2,
        5,
        finished=1,
        planned=1,
        unstarted=1,
        archived_count=2,
        total_count=7,
        reading_titles=("Book A", "<Book B>"),
    )

    assert "در حال مطالعه (حداقل ۱ صفحه): ۲" in screen
    assert "• Book A" in screen
    assert "• &lt;Book B&gt;" in screen
    assert "تمام‌شده: ۱" in screen
    assert "برنامه‌ریزی‌شده: ۱" in screen
    assert "شروع‌نشده: ۱" in screen
    assert "آرشیوشده: ۲" in screen
    assert "کل کتاب‌ها: ۷" in screen


def test_archived_bookshelf_shows_archived_and_total_counts():
    screen = texts.bookshelf(
        0,
        3,
        archived=True,
        archived_count=3,
        total_count=8,
    )

    assert "کتاب‌های آرشیوشده: ۳" in screen
    assert "کل کتاب‌ها: ۸" in screen


def test_new_action_first_labels_follow_length_and_persian_rules():
    labels = [
        (texts.LOG_READING, "📖"),
        (texts.LIBRARY, "📚"),
        (texts.SEARCH, "🔎"),
        (texts.INSIGHTS, "📊"),
        (texts.HOME_LABEL, "🏠"),
        (texts.BACK_LABEL, "🔙"),
        (texts.SETTINGS, "⚙️"),
        (texts.BUDDY_INVITE, "👥"),
        (texts.REMINDER_SET, "⏰"),
        (texts.DELETE_LABEL, "❌"),
        (texts.EDIT_LABEL, "✏️"),
        (texts.SAVE_LABEL, "💾"),
        (texts.CANCEL_LABEL, "❌"),
        (texts.MORE_LABEL, "•••"),
        (texts.FREEZE_LABEL, "🛡️"),
    ]
    for label, emoji in labels:
        label_text = emoji + label if emoji and not label.startswith("•••") else label
        assert len(label) <= 20, f"label too long: {label}"
        assert not any(term in label for term in ("delete", "edit", "save", "cancel")), (
            f"English developer term found in label: {label}"
        )
        assert label_text.strip(), f"empty label: {label}"
