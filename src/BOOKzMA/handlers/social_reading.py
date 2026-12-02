import re
from html import escape

from aiogram import F, Router
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from BOOKzMA import keyboards, texts
from BOOKzMA.handlers.common import show
from BOOKzMA.repositories import books as books_repo
from BOOKzMA.repositories import social_reading as social_repo
from BOOKzMA.repositories import users
from BOOKzMA.utils import local_today, parse_positive_int

router = Router()
private_router = Router()
private_router.message.filter(F.chat.type == "private")
private_router.callback_query.filter(F.message.chat.type == "private")
router.include_router(private_router)

SOCIAL_BOOK_RE = re.compile(r"social:(readers|notes):([0-9]{1,10})")
SOCIAL_READER_RE = re.compile(r"social:reader:([0-9]{1,20}):([0-9]{1,10})")
SOCIAL_NOTES_RE = re.compile(r"social:notes:([0-9]{1,10})(?:[:]([0-9]{1,9}))?")
SOCIAL_BOOK_VISIBILITY_RE = re.compile(r"social:books:(current|finished):toggle")
SOCIAL_NOTE_CHOOSE_RE = re.compile(r"social:note:choose:([0-9]{1,10})")
SOCIAL_NOTE_RE = re.compile(r"social:note:(private|readers):([0-9]{1,10})")
SOCIAL_NOTE_VIEW_RE = re.compile(r"social:note:view:([0-9]{1,10}):([0-9]{1,10})")
SOCIAL_NOTE_HIDE_RE = re.compile(r"social:note:hide:([0-9]{1,10}):([0-9]{1,10})")
SOCIAL_BLOCK_RE = re.compile(r"social:block:([0-9]{1,20})")
SOCIAL_UNBLOCK_RE = re.compile(r"social:unblock:([0-9]{1,20})")
SOCIAL_REPORT_RE = re.compile(
    r"social:report:(profile|note):([0-9]{1,20}):([0-9]{1,10})(?:[:](abuse|spam|privacy))?"
)
SOCIAL_REPORT_CANCEL_RE = re.compile(
    r"social:report:cancel:(profile|note):([0-9]{1,20}):([0-9]{1,10})"
)
SOCIAL_NOTE_REVEAL_RE = re.compile(r"social:note:reveal:([0-9]{1,10}):([0-9]{1,10})")

# Book Hub regex patterns
BOOK_HUB_MAIN_RE = re.compile(r"bookhub:main:([0-9]{1,10})")
BOOK_HUB_READERS_RE = re.compile(
    r"bookhub:readers:([0-9]{1,10})(?::(reading|finished|all))?(?::([0-9]{1,9}))?"
)
BOOK_HUB_NOTES_RE = re.compile(r"bookhub:notes:([0-9]{1,10})(?:[:]([0-9]{1,9}))?")
BOOK_HUB_READER_RE = re.compile(r"bookhub:reader:([0-9]{1,20}):([0-9]{1,10})")
BOOK_HUB_NOTE_CHOOSE_RE = re.compile(r"bookhub:note:choose:([0-9]{1,10})")
BOOK_HUB_NOTE_RE = re.compile(r"bookhub:note:(private|readers):([0-9]{1,10})")
BOOK_HUB_NOTE_VIEW_RE = re.compile(r"bookhub:note:view:([0-9]{1,10}):([0-9]{1,10})")
BOOK_HUB_NOTE_HIDE_RE = re.compile(r"bookhub:note:hide:([0-9]{1,10}):([0-9]{1,10})")
BOOK_HUB_NOTE_REVEAL_RE = re.compile(r"bookhub:note:reveal:([0-9]{1,10}):([0-9]{1,10})")


def is_spoiler(note_page: int | None, viewer_pages: int) -> bool:
    return note_page is not None and note_page > viewer_pages


class SocialReadingNote(StatesGroup):
    waiting_for_text = State()


def _book_id(match: re.Match[str] | None) -> int | None:
    if match is None:
        return None
    return _bounded_id(match.group(2))


def _bounded_id(raw_value: str, maximum: int = 2_147_483_647) -> int | None:
    value = int(raw_value)
    return value if 0 < value <= maximum else None


def _profile_keyboard(privacy):
    return keyboards.social_profile_kb(
        privacy.discoverable,
        privacy.show_progress,
        privacy.show_activity,
        privacy.show_current_books,
        privacy.show_finished_books,
    )


async def _render_readers(callback: CallbackQuery, session: AsyncSession, book_id: int) -> bool:
    progress = await books_repo.get_progress(session, callback.from_user.id, book_id)
    if progress is None:
        return False
    today = local_today(
        (
            await users.get_or_create(
                session,
                callback.from_user.id,
                callback.from_user.username,
                callback.from_user.full_name,
            )
        ).timezone
    )
    matches = await social_repo.same_book_readers(
        session, callback.from_user.id, progress.book, today
    )
    lines = []
    for match in matches:
        progress_text = (
            match.pages_read
            if match.show_progress == "exact"
            else (match.pages_read // 10 * 10 if match.show_progress == "approximate" else 0)
        )
        activity_visible = (
            match.show_activity == "today" and match.today
        ) or (match.show_activity == "week" and match.week_active)
        activity_today = match.today if activity_visible else None
        line = texts.social_reader_name(
            match.user.display_name, progress_text, activity_today
        )
        lines.append(line)
    await show(
        callback,
        texts.social_readers(progress.book.title, lines) if lines else texts.SOCIAL_NO_READERS,
        keyboards.social_readers_kb(
            book_id,
            [match.user.id for match in matches],
        ),
    )
    return True


async def _render_notes(
    callback: CallbackQuery,
    session: AsyncSession,
    book_id: int,
    offset: int,
) -> bool:
    progress = await books_repo.get_progress(session, callback.from_user.id, book_id)
    if progress is None:
        return False
    notes = await social_repo.visible_notes_for_book(
        session,
        callback.from_user.id,
        progress.book,
        limit=8,
        offset=offset,
    )
    lines = []
    for item in notes:
        spoiler = item.note.user_id != callback.from_user.id and is_spoiler(
            item.note.page_number, progress.pages_read
        )
        lines.append(
            texts.social_note_preview(
                item.author.display_name or item.author.username or "کتاب‌خوان",
                item.note.page_number,
                spoiler,
                item.note.text,
            )
        )
    text = "\n\n".join(lines) if lines else texts.SOCIAL_NO_NOTES
    await show(
        callback,
        text,
        keyboards.social_notes_kb(
            book_id,
            offset,
            [item.note.id for item in notes],
            has_prev=offset > 0,
            has_next=len(notes) == 8,
        ),
    )
    return True


@private_router.callback_query(F.data.startswith("social:readers:"))
async def on_readers(callback: CallbackQuery, session: AsyncSession) -> None:
    match = SOCIAL_BOOK_RE.fullmatch(callback.data or "")
    book_id = _book_id(match)
    if book_id is None or not await _render_readers(callback, session, book_id):
        await callback.answer(texts.BOOK_NOT_FOUND, show_alert=True)
        return
    await callback.answer()


@private_router.callback_query(F.data.startswith("social:reader:"))
async def on_reader_profile(callback: CallbackQuery, session: AsyncSession) -> None:
    match = SOCIAL_READER_RE.fullmatch(callback.data or "")
    if match is None:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    reader_id = _bounded_id(match.group(1), 9_223_372_036_854_775_807)
    book_id = _bounded_id(match.group(2))
    if reader_id is None or book_id is None or reader_id == callback.from_user.id:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    progress = await books_repo.get_progress(session, callback.from_user.id, book_id)
    if progress is None:
        await callback.answer(texts.BOOK_NOT_FOUND, show_alert=True)
        return
    viewer = await users.get_or_create(
        session,
        callback.from_user.id,
        callback.from_user.username,
        callback.from_user.full_name,
    )
    profile = await social_repo.reader_profile_for_book(
        session,
        callback.from_user.id,
        reader_id,
        progress.book,
        local_today(viewer.timezone),
    )
    if profile is None:
        await callback.answer(texts.SOCIAL_PROFILE_UNAVAILABLE, show_alert=True)
        return
    match = profile.match
    pages_read = (
        match.pages_read
        if match.show_progress == "exact"
        else match.pages_read // 10 * 10
        if match.show_progress == "approximate"
        else 0
    )
    activity_visible = (
        match.show_activity == "today" and match.today
    ) or (match.show_activity == "week" and match.week_active)
    activity_today = match.today if activity_visible else None
    await callback.answer()
    await show(
        callback,
        texts.social_reader_profile(
            progress.book.title,
            match.user.display_name,
            pages_read,
            activity_today,
            profile.current_books,
            profile.finished_books,
        ),
        keyboards.social_reader_profile_kb(book_id, reader_id),
    )


@private_router.callback_query(F.data.startswith("social:notes:"))
async def on_notes(callback: CallbackQuery, session: AsyncSession) -> None:
    match = SOCIAL_NOTES_RE.fullmatch(callback.data or "")
    if match is None:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    book_id = _bounded_id(match.group(1))
    offset = int(match.group(2) or "0") if match.group(2) else 0
    if book_id is None or offset < 0 or offset > 2_147_483_647:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    if not await _render_notes(callback, session, book_id, offset):
        await callback.answer(texts.BOOK_NOT_FOUND, show_alert=True)
        return
    await callback.answer()


@private_router.callback_query(F.data.regexp(SOCIAL_NOTE_CHOOSE_RE))
async def on_note_choose(callback: CallbackQuery, session: AsyncSession) -> None:
    match = SOCIAL_NOTE_CHOOSE_RE.fullmatch(callback.data or "")
    book_id = _bounded_id(match[1]) if match is not None else None
    if book_id is None:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    progress = await books_repo.get_progress(session, callback.from_user.id, book_id)
    if progress is None:
        await callback.answer(texts.BOOK_NOT_FOUND, show_alert=True)
        return
    privacy = await social_repo.get_or_create_privacy(session, callback.from_user.id)
    await session.commit()
    await callback.answer()
    await show(
        callback,
        texts.SOCIAL_NOTE_CHOOSE,
        keyboards.social_note_kb(book_id, privacy.discoverable),
    )


@private_router.callback_query(F.data.startswith("social:note:"))
async def on_note_choice(callback: CallbackQuery, session: AsyncSession, state: FSMContext) -> None:
    match = SOCIAL_NOTE_RE.fullmatch(callback.data or "")
    if match is None:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    visibility = match.group(1)
    book_id = _bounded_id(match.group(2))
    if book_id is None:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    if not await books_repo.get_progress(session, callback.from_user.id, book_id):
        await callback.answer(texts.BOOK_NOT_FOUND, show_alert=True)
        return
    if visibility == "readers":
        privacy = await social_repo.get_or_create_privacy(session, callback.from_user.id)
        if not privacy.discoverable:
            await session.commit()
            await callback.answer(texts.SOCIAL_NOTE_NEEDS_OPTIN, show_alert=True)
            await show(
                callback,
                texts.SOCIAL_PROFILE_MENU,
                _profile_keyboard(privacy),
            )
            return
    await state.set_state(SocialReadingNote.waiting_for_text)
    await state.update_data(book_id=book_id, visibility=visibility)
    await callback.answer()
    await show(callback, texts.SOCIAL_ASK_NOTE, None)


@private_router.message(
    SocialReadingNote.waiting_for_text,
    F.text,
    flags={"book_form_input": True},
)
async def on_note_text(message: Message, session: AsyncSession, state: FSMContext) -> None:
    data = await state.get_data()
    book_id = data.get("book_id")
    visibility = data.get("visibility")
    if not isinstance(book_id, int) or visibility not in {"private", "readers"}:
        await state.clear()
        await message.answer(texts.INVALID_ACTION)
        return

    raw = (message.text or "").strip()
    page_number = None
    if "|" in raw:
        prefix, remainder = raw.split("|", 1)
        parsed_page = parse_positive_int(prefix, 100000)
        if parsed_page is not None:
            page_number = parsed_page
            raw = remainder.strip()
    if not raw or len(raw) > 1500:
        await message.answer("یادداشت خالی نباید باشد و بیشتر از ۱۵۰۰ نویسه نباید باشد.")
        return

    note = await social_repo.create_reading_note(
        session, message.from_user.id, book_id, raw, page_number, visibility
    )
    if note is None:
        await state.clear()
        await message.answer(texts.INVALID_ACTION)
        return
    await session.commit()
    await state.clear()
    await message.answer(texts.SOCIAL_NOTE_SAVED)


@private_router.callback_query(F.data == "social:discoverable:toggle")
async def on_discoverable_toggle(callback: CallbackQuery, session: AsyncSession) -> None:
    privacy = await social_repo.get_or_create_privacy(session, callback.from_user.id)
    privacy = await social_repo.set_discoverable(
        session, callback.from_user.id, not privacy.discoverable
    )
    await session.commit()
    await callback.answer(
        texts.SOCIAL_DISCOVERY_ON if privacy.discoverable else texts.SOCIAL_DISCOVERY_OFF
    )
    await show(
        callback,
        texts.SOCIAL_PROFILE_MENU,
        _profile_keyboard(privacy),
    )


@private_router.callback_query(F.data == "social:progress:toggle")
async def on_progress_toggle(callback: CallbackQuery, session: AsyncSession) -> None:
    privacy = await social_repo.get_or_create_privacy(session, callback.from_user.id)
    next_value = (
        "exact"
        if privacy.show_progress == "approximate"
        else "approximate"
        if privacy.show_progress == "none"
        else "none"
    )
    privacy = await social_repo.set_progress_visibility(session, callback.from_user.id, next_value)
    await session.commit()
    await callback.answer(
        "پیشرفت تقریبی فعال شد."
        if next_value == "approximate"
        else "پیشرفت دقیق فعال شد."
        if next_value == "exact"
        else "پیشرفت پنهان شد."
    )
    await show(
        callback,
        texts.SOCIAL_PROFILE_MENU,
        _profile_keyboard(privacy),
    )


@private_router.callback_query(F.data == "social:activity:toggle")
async def on_activity_toggle(callback: CallbackQuery, session: AsyncSession) -> None:
    privacy = await social_repo.get_or_create_privacy(session, callback.from_user.id)
    next_value = {"none": "today", "today": "week", "week": "none"}[privacy.show_activity]
    privacy = await social_repo.set_activity_visibility(
        session, callback.from_user.id, next_value
    )
    await session.commit()
    labels = {
        "none": texts.SOCIAL_ACTIVITY_HIDDEN,
        "today": texts.SOCIAL_ACTIVITY_TODAY,
        "week": texts.SOCIAL_ACTIVITY_WEEK,
    }
    await callback.answer(labels[next_value])
    await show(
        callback,
        texts.SOCIAL_PROFILE_MENU,
        _profile_keyboard(privacy),
    )


@private_router.callback_query(F.data.startswith("social:books:"))
async def on_book_visibility_toggle(callback: CallbackQuery, session: AsyncSession) -> None:
    match = SOCIAL_BOOK_VISIBILITY_RE.fullmatch(callback.data or "")
    if match is None:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    kind = match.group(1)
    privacy = await social_repo.get_or_create_privacy(session, callback.from_user.id)
    current = privacy.show_current_books if kind == "current" else privacy.show_finished_books
    next_value = "titles" if current == "none" else "none"
    privacy = await social_repo.set_book_visibility(
        session, callback.from_user.id, kind, next_value
    )
    await session.commit()
    await callback.answer(
        texts.SOCIAL_BOOK_TITLES_ON if next_value == "titles" else texts.SOCIAL_BOOK_TITLES_OFF
    )
    await show(
        callback,
        texts.SOCIAL_PROFILE_MENU,
        _profile_keyboard(privacy),
    )


@private_router.callback_query(F.data == "social:profile")
async def on_social_profile(callback: CallbackQuery, session: AsyncSession) -> None:
    privacy = await social_repo.get_or_create_privacy(session, callback.from_user.id)
    await session.commit()
    await callback.answer()
    await show(
        callback,
        texts.SOCIAL_PROFILE_MENU,
        _profile_keyboard(privacy),
    )


@private_router.message(F.text == "👥 هم‌خوانی")
async def on_social_profile_message(message: Message, session: AsyncSession) -> None:
    privacy = await social_repo.get_or_create_privacy(session, message.from_user.id)
    await session.commit()
    await message.answer(
        texts.SOCIAL_PROFILE_MENU,
        reply_markup=_profile_keyboard(privacy),
    )


@private_router.callback_query(F.data.startswith("social:note:view:"))
async def on_note_view(callback: CallbackQuery, session: AsyncSession) -> None:
    match = SOCIAL_NOTE_VIEW_RE.fullmatch(callback.data or "")
    if match is None:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    note_id = _bounded_id(match.group(1))
    book_id = _bounded_id(match.group(2))
    if note_id is None or book_id is None:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    progress = await books_repo.get_progress(session, callback.from_user.id, book_id)
    if progress is None:
        await callback.answer(texts.BOOK_NOT_FOUND, show_alert=True)
        return
    item = await social_repo.get_visible_reading_note(
        session, callback.from_user.id, progress.book, note_id
    )
    if item is None:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    spoiler = item.note.user_id != callback.from_user.id and is_spoiler(
        item.note.page_number, progress.pages_read
    )
    await callback.answer()
    await show(
        callback,
        texts.social_note_preview(
            item.author.display_name or item.author.username or "کتاب‌خوان",
            item.note.page_number,
            spoiler,
            item.note.text,
        ),
        keyboards.social_note_detail_kb(
            book_id,
            note_id,
            is_owner=item.note.user_id == callback.from_user.id,
            author_id=item.author.id,
            is_spoiler=spoiler,
        ),
    )


@private_router.callback_query(F.data.startswith("social:note:reveal:"))
async def on_note_reveal(callback: CallbackQuery, session: AsyncSession) -> None:
    match = SOCIAL_NOTE_REVEAL_RE.fullmatch(callback.data or "")
    if match is None:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    note_id = _bounded_id(match.group(1))
    book_id = _bounded_id(match.group(2))
    if note_id is None or book_id is None:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    progress = await books_repo.get_progress(session, callback.from_user.id, book_id)
    if progress is None:
        await callback.answer(texts.BOOK_NOT_FOUND, show_alert=True)
        return
    item = await social_repo.get_visible_reading_note(
        session, callback.from_user.id, progress.book, note_id
    )
    if item is None:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    await callback.answer()
    await show(
        callback,
        texts.social_note_preview(
            item.author.display_name or item.author.username or "کتاب‌خوان",
            item.note.page_number,
            False,
            item.note.text,
        ),
        keyboards.social_note_detail_kb(
            book_id,
            note_id,
            is_owner=item.note.user_id == callback.from_user.id,
            author_id=item.author.id,
        ),
    )


@private_router.callback_query(F.data.startswith("social:note:hide:"))
async def on_note_hide(callback: CallbackQuery, session: AsyncSession) -> None:
    match = SOCIAL_NOTE_HIDE_RE.fullmatch(callback.data or "")
    if match is None:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    note_id = _bounded_id(match.group(1))
    book_id = _bounded_id(match.group(2))
    if note_id is None or book_id is None:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    removed = await social_repo.hide_reading_note(session, note_id, callback.from_user.id)
    if not removed:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    await session.commit()
    await callback.answer(texts.SOCIAL_NOTE_REMOVED)
    await _render_notes(callback, session, book_id, 0)


@private_router.callback_query(F.data.startswith("social:block:"))
async def on_social_block(callback: CallbackQuery, session: AsyncSession) -> None:
    match = SOCIAL_BLOCK_RE.fullmatch(callback.data or "")
    if match is None:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    blocked_id = _bounded_id(match.group(1), 9_223_372_036_854_775_807)
    if blocked_id is None:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    if not await social_repo.block_user(session, callback.from_user.id, blocked_id):
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    await session.commit()
    await callback.answer(texts.SOCIAL_BLOCKED, show_alert=True)
    await show(callback, texts.SOCIAL_BLOCKED, keyboards.social_unblock_kb(blocked_id))


@private_router.callback_query(F.data.startswith("social:unblock:"))
async def on_social_unblock(callback: CallbackQuery, session: AsyncSession) -> None:
    match = SOCIAL_UNBLOCK_RE.fullmatch(callback.data or "")
    if match is None:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    blocked_id = _bounded_id(match.group(1), 9_223_372_036_854_775_807)
    if blocked_id is None:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    if not await social_repo.unblock_user(session, callback.from_user.id, blocked_id):
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    await session.commit()
    await callback.answer(texts.SOCIAL_UNBLOCKED, show_alert=True)


@private_router.callback_query(F.data.startswith("social:report:"))
async def on_social_report(callback: CallbackQuery, session: AsyncSession) -> None:
    cancel_match = SOCIAL_REPORT_CANCEL_RE.fullmatch(callback.data or "")
    if cancel_match is not None:
        target_type, raw_target_id, raw_book_id = cancel_match.groups()
        target_maximum = 9_223_372_036_854_775_807 if target_type == "profile" else 2_147_483_647
        if (
            _bounded_id(raw_target_id, target_maximum) is None
            or _bounded_id(raw_book_id) is None
        ):
            await callback.answer(texts.INVALID_ACTION, show_alert=True)
            return
        book_id = int(raw_book_id)
        await callback.answer(texts.SOCIAL_REPORT_CANCELLED)
        if target_type == "profile":
            await _render_readers(callback, session, book_id)
        else:
            await _render_notes(callback, session, book_id, 0)
        return
    match = SOCIAL_REPORT_RE.fullmatch(callback.data or "")
    if match is None:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    target_type = match.group(1)
    target_maximum = 9_223_372_036_854_775_807 if target_type == "profile" else 2_147_483_647
    target_id = _bounded_id(match.group(2), target_maximum)
    book_id = _bounded_id(match.group(3))
    if target_id is None or book_id is None:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    reason = match.group(4)
    if reason is None:
        await callback.answer()
        await show(
            callback,
            "دلیل گزارش را انتخاب کن:",
            keyboards.social_report_kb(target_type, target_id, book_id),
        )
        return
    saved = await social_repo.report_target(
        session,
        callback.from_user.id,
        target_type,
        target_id,
        reason,
    )
    if saved == "duplicate":
        await callback.answer(texts.SOCIAL_ALREADY_REPORTED, show_alert=True)
        if target_type == "profile":
            await _render_readers(callback, session, book_id)
        else:
            await _render_notes(callback, session, book_id, 0)
        return
    if saved != "saved":
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    await session.commit()
    await callback.answer(texts.SOCIAL_REPORT_SAVED, show_alert=True)
    if target_type == "profile":
        await _render_readers(callback, session, book_id)
    else:
        await _render_notes(callback, session, book_id, 0)


# ==================== Book Hub Handlers ====================


async def _render_book_hub_main(
    callback: CallbackQuery, session: AsyncSession, book_id: int
) -> bool:
    """Render the main Book Hub view."""
    progress = await books_repo.get_progress(session, callback.from_user.id, book_id)
    if progress is None:
        return False

    await users.get_or_create(
        session,
        callback.from_user.id,
        callback.from_user.username,
        callback.from_user.full_name,
    )

    stats = await social_repo.book_hub_stats(session, callback.from_user.id, progress.book)
    catalog_preview = None
    if progress.book.catalog_message_id:
        catalog_entry = await social_repo.get_book_hub_catalog_info(
            session, progress.book.catalog_message_id
        )
        if catalog_entry and catalog_entry.caption_preview:
            catalog_preview = catalog_entry.caption_preview[:200]

    can_add_note = True  # User has this book in their library
    has_readers = stats.reading_count > 0 or stats.finished_count > 0
    has_notes = stats.notes_count > 0

    await show(
        callback,
        texts.book_hub_main(
            progress.book.title,
            progress.book.author,
            stats,
            catalog_preview,
        ),
        keyboards.book_hub_kb(
            book_id,
            callback.from_user.id,
            has_readers=has_readers,
            has_notes=has_notes,
            can_add_note=can_add_note,
        ),
    )
    return True


async def _render_book_hub_readers(
    callback: CallbackQuery,
    session: AsyncSession,
    book_id: int,
    status_filter: str | None,
    offset: int,
) -> bool:
    """Render the Book Hub readers list."""
    progress = await books_repo.get_progress(session, callback.from_user.id, book_id)
    if progress is None:
        return False

    viewer = await users.get_or_create(
        session,
        callback.from_user.id,
        callback.from_user.username,
        callback.from_user.full_name,
    )
    today = local_today(viewer.timezone)

    readers = await social_repo.book_hub_readers(
        session,
        callback.from_user.id,
        progress.book,
        today,
        limit=8,
        offset=offset,
        status_filter=status_filter,
    )
    total = await social_repo.count_book_hub_readers(
        session, callback.from_user.id, progress.book, status_filter
    )

    lines = []
    for reader in readers:
        lines.append(
            texts.book_hub_reader_name(
                reader.user.display_name,
                reader.pages_read,
                reader.status,
                reader.today if reader.show_activity in ("today", "week") else None,
                reader.show_progress,
                reader.show_activity,
            )
        )

    text = "\n\n".join(lines) if lines else texts.BOOK_HUB_NO_READERS
    status_label = {"reading": "در حال خواندن", "finished": "تمام‌شده", None: "همه"}.get(
        status_filter, "همه"
    )
    title = f"👥 هم‌خوان‌های «{escape(progress.book.title)}» — {status_label}"

    await show(
        callback,
        f"{title}\n\n{text}",
        keyboards.book_hub_readers_kb(
            book_id,
            [r.user.id for r in readers],
            status_filter,
            has_prev=offset > 0,
            has_next=offset + 8 < total,
            offset=offset,
        ),
    )
    return True


async def _render_book_hub_notes(
    callback: CallbackQuery,
    session: AsyncSession,
    book_id: int,
    offset: int,
) -> bool:
    """Render the Book Hub notes list."""
    progress = await books_repo.get_progress(session, callback.from_user.id, book_id)
    if progress is None:
        return False

    notes = await social_repo.visible_notes_for_book(
        session,
        callback.from_user.id,
        progress.book,
        limit=8,
        offset=offset,
    )

    lines = []
    for item in notes:
        spoiler = item.note.user_id != callback.from_user.id and is_spoiler(
            item.note.page_number, progress.pages_read
        )
        lines.append(
            texts.book_hub_notes_preview(
                item.author.display_name or item.author.username or "کتاب‌خوان",
                item.note.page_number,
                spoiler,
                item.note.text,
            )
        )

    text = "\n\n".join(lines) if lines else texts.BOOK_HUB_NO_NOTES

    await show(
        callback,
        text,
        keyboards.book_hub_notes_kb(
            book_id,
            offset,
            [item.note.id for item in notes],
            has_prev=offset > 0,
            has_next=len(notes) == 8,
        ),
    )
    return True


async def _render_book_hub_note_detail(
    callback: CallbackQuery,
    session: AsyncSession,
    book_id: int,
    note_id: int,
) -> bool:
    """Render a single note detail in Book Hub."""
    progress = await books_repo.get_progress(session, callback.from_user.id, book_id)
    if progress is None:
        return False

    item = await social_repo.get_visible_reading_note(
        session, callback.from_user.id, progress.book, note_id
    )
    if item is None:
        return False

    spoiler = item.note.user_id != callback.from_user.id and is_spoiler(
        item.note.page_number, progress.pages_read
    )

    await show(
        callback,
        texts.book_hub_notes_preview(
            item.author.display_name or item.author.username or "کتاب‌خوان",
            item.note.page_number,
            spoiler,
            item.note.text,
        ),
        keyboards.book_hub_note_detail_kb(
            book_id,
            note_id,
            is_owner=item.note.user_id == callback.from_user.id,
            author_id=item.author.id,
            is_spoiler=spoiler,
        ),
    )
    return True


@private_router.callback_query(F.data.regexp(BOOK_HUB_MAIN_RE))
async def on_book_hub_main(callback: CallbackQuery, session: AsyncSession) -> None:
    match = BOOK_HUB_MAIN_RE.fullmatch(callback.data or "")
    book_id = int(match.group(1)) if match else None
    if book_id is None or not await _render_book_hub_main(callback, session, book_id):
        await callback.answer(texts.BOOK_NOT_FOUND, show_alert=True)
        return
    await callback.answer()


@private_router.callback_query(F.data.regexp(BOOK_HUB_READERS_RE))
async def on_book_hub_readers(callback: CallbackQuery, session: AsyncSession) -> None:
    match = BOOK_HUB_READERS_RE.fullmatch(callback.data or "")
    if match is None:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    book_id = int(match.group(1))
    status_filter = match.group(2)
    if status_filter == "all":
        status_filter = None
    offset = int(match.group(3) or "0") if match.group(3) else 0
    if offset < 0 or offset > 2_147_483_647:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    if not await _render_book_hub_readers(callback, session, book_id, status_filter, offset):
        await callback.answer(texts.BOOK_NOT_FOUND, show_alert=True)
        return
    await callback.answer()


@private_router.callback_query(F.data.regexp(BOOK_HUB_NOTES_RE))
async def on_book_hub_notes(callback: CallbackQuery, session: AsyncSession) -> None:
    match = BOOK_HUB_NOTES_RE.fullmatch(callback.data or "")
    if match is None:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    book_id = int(match.group(1))
    offset = int(match.group(2) or "0") if match.group(2) else 0
    if offset < 0 or offset > 2_147_483_647:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    if not await _render_book_hub_notes(callback, session, book_id, offset):
        await callback.answer(texts.BOOK_NOT_FOUND, show_alert=True)
        return
    await callback.answer()


@private_router.callback_query(F.data.regexp(BOOK_HUB_READER_RE))
async def on_book_hub_reader(callback: CallbackQuery, session: AsyncSession) -> None:
    match = BOOK_HUB_READER_RE.fullmatch(callback.data or "")
    if match is None:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    reader_id = int(match.group(1))
    book_id = int(match.group(2))
    if reader_id == callback.from_user.id:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    progress = await books_repo.get_progress(session, callback.from_user.id, book_id)
    if progress is None:
        await callback.answer(texts.BOOK_NOT_FOUND, show_alert=True)
        return
    viewer = await users.get_or_create(
        session,
        callback.from_user.id,
        callback.from_user.username,
        callback.from_user.full_name,
    )
    profile = await social_repo.reader_profile_for_book(
        session,
        callback.from_user.id,
        reader_id,
        progress.book,
        local_today(viewer.timezone),
    )
    if profile is None:
        await callback.answer(texts.SOCIAL_PROFILE_UNAVAILABLE, show_alert=True)
        return
    match_obj = profile.match
    pages_read = (
        match_obj.pages_read
        if match_obj.show_progress == "exact"
        else match_obj.pages_read // 10 * 10
        if match_obj.show_progress == "approximate"
        else 0
    )
    activity_visible = (
        match_obj.show_activity == "today" and match_obj.today
    ) or (match_obj.show_activity == "week" and match_obj.week_active)
    activity_today = match_obj.today if activity_visible else None
    await callback.answer()
    await show(
        callback,
        texts.social_reader_profile(
            progress.book.title,
            match_obj.user.display_name,
            pages_read,
            activity_today,
            profile.current_books,
            profile.finished_books,
        ),
        keyboards.social_reader_profile_kb(book_id, reader_id),
    )


@private_router.callback_query(F.data.regexp(BOOK_HUB_NOTE_CHOOSE_RE))
async def on_book_hub_note_choose(callback: CallbackQuery, session: AsyncSession) -> None:
    match = BOOK_HUB_NOTE_CHOOSE_RE.fullmatch(callback.data or "")
    book_id = int(match.group(1)) if match else None
    if book_id is None:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    progress = await books_repo.get_progress(session, callback.from_user.id, book_id)
    if progress is None:
        await callback.answer(texts.BOOK_NOT_FOUND, show_alert=True)
        return
    privacy = await social_repo.get_or_create_privacy(session, callback.from_user.id)
    await session.commit()
    await callback.answer()
    await show(
        callback,
        texts.SOCIAL_NOTE_CHOOSE,
        keyboards.book_hub_note_kb(book_id, privacy.discoverable),
    )


@private_router.callback_query(F.data.regexp(BOOK_HUB_NOTE_RE))
async def on_book_hub_note_choice(
    callback: CallbackQuery, session: AsyncSession, state: FSMContext
) -> None:
    match = BOOK_HUB_NOTE_RE.fullmatch(callback.data or "")
    if match is None:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    visibility = match.group(1)
    book_id = int(match.group(2))
    if not await books_repo.get_progress(session, callback.from_user.id, book_id):
        await callback.answer(texts.BOOK_NOT_FOUND, show_alert=True)
        return
    if visibility == "readers":
        privacy = await social_repo.get_or_create_privacy(session, callback.from_user.id)
        if not privacy.discoverable:
            await session.commit()
            await callback.answer(texts.SOCIAL_NOTE_NEEDS_OPTIN, show_alert=True)
            await show(
                callback,
                texts.SOCIAL_PROFILE_MENU,
                keyboards.social_profile_kb(
                    privacy.discoverable,
                    privacy.show_progress,
                    privacy.show_activity,
                    privacy.show_current_books,
                    privacy.show_finished_books,
                ),
            )
            return
    await state.set_state(SocialReadingNote.waiting_for_text)
    await state.update_data(book_id=book_id, visibility=visibility)
    await callback.answer()
    await show(callback, texts.SOCIAL_ASK_NOTE, None)


@private_router.callback_query(F.data.regexp(BOOK_HUB_NOTE_VIEW_RE))
async def on_book_hub_note_view(callback: CallbackQuery, session: AsyncSession) -> None:
    match = BOOK_HUB_NOTE_VIEW_RE.fullmatch(callback.data or "")
    if match is None:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    note_id = int(match.group(1))
    book_id = int(match.group(2))
    if not await _render_book_hub_note_detail(callback, session, book_id, note_id):
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    await callback.answer()


@private_router.callback_query(F.data.regexp(BOOK_HUB_NOTE_HIDE_RE))
async def on_book_hub_note_hide(callback: CallbackQuery, session: AsyncSession) -> None:
    match = BOOK_HUB_NOTE_HIDE_RE.fullmatch(callback.data or "")
    if match is None:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    note_id = int(match.group(1))
    book_id = int(match.group(2))
    removed = await social_repo.hide_reading_note(session, note_id, callback.from_user.id)
    if not removed:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    await session.commit()
    await callback.answer(texts.SOCIAL_NOTE_REMOVED)
    await _render_book_hub_notes(callback, session, book_id, 0)


@private_router.callback_query(F.data.regexp(BOOK_HUB_NOTE_REVEAL_RE))
async def on_book_hub_note_reveal(callback: CallbackQuery, session: AsyncSession) -> None:
    match = BOOK_HUB_NOTE_REVEAL_RE.fullmatch(callback.data or "")
    if match is None:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    note_id = int(match.group(1))
    book_id = int(match.group(2))
    progress = await books_repo.get_progress(session, callback.from_user.id, book_id)
    if progress is None:
        await callback.answer(texts.BOOK_NOT_FOUND, show_alert=True)
        return
    item = await social_repo.get_visible_reading_note(
        session, callback.from_user.id, progress.book, note_id
    )
    if item is None:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    await callback.answer()
    await show(
        callback,
        texts.book_hub_notes_preview(
            item.author.display_name or item.author.username or "کتاب‌خوان",
            item.note.page_number,
            False,
            item.note.text,
        ),
        keyboards.book_hub_note_detail_kb(
            book_id,
            note_id,
            is_owner=item.note.user_id == callback.from_user.id,
            author_id=item.author.id,
        ),
    )
