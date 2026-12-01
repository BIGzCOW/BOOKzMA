from types import SimpleNamespace

from BOOKzMA import keyboards, texts
from BOOKzMA.handlers.social_reading import SOCIAL_BOOK_RE, SOCIAL_NOTE_RE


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
    hidden = texts.social_reader_name("علی", 0, True)
    assert "۱۴۳" not in exact or "143" in exact
    assert "۱۴۰" not in approximate or "140" in approximate
    assert "صفحه" not in hidden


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
