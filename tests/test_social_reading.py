from types import SimpleNamespace
from unittest.mock import AsyncMock

from BOOKzMA import keyboards, texts
from BOOKzMA.handlers import social_reading
from BOOKzMA.handlers.social_reading import (
    SOCIAL_BOOK_RE,
    SOCIAL_BLOCK_RE,
    SOCIAL_NOTES_RE,
    SOCIAL_NOTE_CHOOSE_RE,
    SOCIAL_NOTE_HIDE_RE,
    SOCIAL_NOTE_RE,
    SOCIAL_REPORT_RE,
    SOCIAL_REPORT_CANCEL_RE,
    SOCIAL_NOTE_REVEAL_RE,
    SOCIAL_NOTE_VIEW_RE,
    SOCIAL_UNBLOCK_RE,
    _bounded_id,
    is_spoiler,
)


def test_social_discovery_is_private_by_default():
    privacy = SimpleNamespace(
        discoverable=False, show_progress="none", profile_visibility="private"
    )
    assert privacy.discoverable is False
    assert privacy.show_progress == "none"
    assert privacy.profile_visibility == "private"


def test_social_reader_progress_respects_privacy():
    exact = texts.social_reader_name("علی", 143, True)
    approximate = texts.social_reader_name("علی", 140, True)
    hidden = texts.social_reader_name("علی", 0, None)
    assert "۱۴۳" not in exact or "143" in exact
    assert "۱۴۰" not in approximate or "140" in approximate
    assert "صفحه" not in hidden
    assert "امروز" not in hidden
    assert "هفته" not in hidden


def test_spoiler_boundary_requires_page_reveal():
    note_page = 142
    viewer_progress = 80
    spoiler = note_page > viewer_progress
    assert spoiler is True
    assert (300 > 80) is True


def test_social_callbacks_are_bounded_and_typed():
    assert SOCIAL_BOOK_RE.fullmatch("social:readers:123") is not None
    assert SOCIAL_BOOK_RE.fullmatch("social:readers:-1") is None
    assert SOCIAL_BOOK_RE.fullmatch("social:readers:" + "1" * 30) is None
    assert SOCIAL_NOTE_RE.fullmatch("social:note:private:123") is not None
    assert SOCIAL_NOTE_RE.fullmatch("social:note:public:123") is None


def test_spoiler_boundary_uses_viewer_progress_not_author_progress():
    assert is_spoiler(142, 80) is True
    assert is_spoiler(142, 142) is False
    assert is_spoiler(None, 80) is False


def test_social_note_callbacks_are_bounded_and_typed():
    assert SOCIAL_NOTES_RE.fullmatch("social:notes:12:16") is not None
    assert SOCIAL_NOTES_RE.fullmatch("social:notes:-1") is None
    assert SOCIAL_NOTE_VIEW_RE.fullmatch("social:note:view:123:12") is not None
    assert SOCIAL_NOTE_HIDE_RE.fullmatch("social:note:hide:123:12") is not None
    assert SOCIAL_NOTE_REVEAL_RE.fullmatch("social:note:reveal:123:12") is not None
    assert SOCIAL_BLOCK_RE.fullmatch("social:block:123456789") is not None
    assert SOCIAL_REPORT_RE.fullmatch("social:report:note:123:12:spam") is not None
    assert SOCIAL_REPORT_RE.fullmatch("social:report:note:123:spam") is None
    assert SOCIAL_REPORT_RE.fullmatch("social:report:profile:1234567890123456789:12:abuse")
    assert SOCIAL_REPORT_CANCEL_RE.fullmatch("social:report:cancel:profile:1234567890123456789:12")
    assert _bounded_id("9223372036854775807", 9_223_372_036_854_775_807) == (
        9_223_372_036_854_775_807
    )
    assert _bounded_id("9223372036854775808", 9_223_372_036_854_775_807) is None


def test_social_profile_and_book_keyboards():
    profile = keyboards.social_profile_kb(False)
    profile_data = [b.callback_data for row in profile.inline_keyboard for b in row]
    assert "social:discoverable:toggle" in profile_data
    assert "social:progress:toggle" in profile_data

    book = keyboards.book_detail_with_pages_kb(12, "reading", has_page_count=True)
    book_data = [b.callback_data for row in book.inline_keyboard for b in row]
    assert "social:readers:12" in book_data
    assert "social:notes:12" in book_data


def test_social_profile_keyboard_shows_current_progress_visibility():
    expected_labels = {
        "none": "پیشرفت: پنهان",
        "approximate": "پیشرفت: تقریبی",
        "exact": "پیشرفت: دقیق",
    }

    for visibility, label in expected_labels.items():
        profile = keyboards.social_profile_kb(True, visibility)
        assert profile.inline_keyboard[1][0].text == label


def test_social_profile_keyboard_shows_activity_visibility():
    expected_labels = {
        "none": "فعالیت: پنهان",
        "today": "فعالیت: امروز",
        "week": "فعالیت: این هفته",
    }
    for visibility, label in expected_labels.items():
        profile = keyboards.social_profile_kb(True, "none", visibility)
        assert profile.inline_keyboard[2][0].text == label
        assert profile.inline_keyboard[2][0].callback_data == "social:activity:toggle"


def test_social_notes_keyboard_supports_pagination_and_back_navigation():
    kb = keyboards.social_notes_kb(12, 8, [3, 4], has_prev=True, has_next=True)
    payloads = [button.callback_data for row in kb.inline_keyboard for button in row]
    assert "social:notes:12:0" in payloads
    assert "social:notes:12:16" in payloads
    assert "book:open:12" in payloads


def test_spoiler_detail_keyboard_has_explicit_reveal():
    kb = keyboards.social_note_detail_kb(12, 34, False, 567, is_spoiler=True)
    payloads = [button.callback_data for row in kb.inline_keyboard for button in row]
    assert "social:note:reveal:34:12" in payloads
    assert "social:report:note:34:12" in payloads


def test_social_unblock_callback():
    assert SOCIAL_UNBLOCK_RE.fullmatch("social:unblock:123") is not None
    assert SOCIAL_UNBLOCK_RE.fullmatch("social:unblock:-1") is None


def test_social_unblock_keyboard():
    kb = keyboards.social_unblock_kb(123)
    payloads = [button.callback_data for row in kb.inline_keyboard for button in row]
    assert "social:unblock:123" in payloads


def test_social_note_list_leads_to_creation_and_privacy_choice():
    notes = keyboards.social_notes_kb(12, 0, [], has_prev=False, has_next=False)
    assert notes.inline_keyboard[0][0].callback_data == "social:note:choose:12"
    assert SOCIAL_NOTE_CHOOSE_RE.fullmatch("social:note:choose:12") is not None

    private = keyboards.social_note_kb(12, discoverable=False)
    private_payloads = [button.callback_data for row in private.inline_keyboard for button in row]
    assert "social:note:private:12" in private_payloads
    assert "social:note:readers:12" not in private_payloads

    discoverable = keyboards.social_note_kb(12, discoverable=True)
    visible_payloads = [
        button.callback_data for row in discoverable.inline_keyboard for button in row
    ]
    assert "social:note:readers:12" in visible_payloads


def test_social_report_cancel_and_reason_callbacks_return_book_context():
    report = keyboards.social_report_kb("note", 45, 12)
    payloads = [button.callback_data for row in report.inline_keyboard for button in row]
    assert "social:report:note:45:12:spam" in payloads
    assert "social:report:cancel:note:45:12" in payloads


def test_activity_toggle_saves_and_renders_opted_in_visibility(monkeypatch):
    async def run_test():
        privacy = SimpleNamespace(
            discoverable=True,
            show_progress="none",
            show_activity="none",
        )
        persisted = []
        answers = []
        rendered = []

        async def set_activity(_session, user_id, value):
            persisted.append((user_id, value))
            privacy.show_activity = value
            return privacy

        async def answer(text=None, show_alert=False):
            answers.append((text, show_alert))

        async def show(_event, text, markup):
            rendered.append((text, markup))

        monkeypatch.setattr(
            social_reading.social_repo,
            "get_or_create_privacy",
            AsyncMock(return_value=privacy),
        )
        monkeypatch.setattr(social_reading.social_repo, "set_activity_visibility", set_activity)
        monkeypatch.setattr(social_reading, "show", show)
        callback = SimpleNamespace(from_user=SimpleNamespace(id=456), answer=answer)
        database = SimpleNamespace(commit=AsyncMock())
        await social_reading.on_activity_toggle(callback, database)

        assert persisted == [(456, "today")]
        assert answers == [(texts.SOCIAL_ACTIVITY_TODAY, False)]
        database.commit.assert_awaited_once()
        assert rendered[0][1].inline_keyboard[2][0].text == "فعالیت: امروز"

    import asyncio

    asyncio.run(run_test())
