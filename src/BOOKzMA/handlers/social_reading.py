import re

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
from BOOKzMA.utils import local_today

router = Router()
private_router = Router()
private_router.message.filter(F.chat.type == "private")
private_router.callback_query.filter(F.message.chat.type == "private")
router.include_router(private_router)

SOCIAL_BOOK_RE = re.compile(r"social:(readers|notes):([0-9]{1,10})")
SOCIAL_NOTE_RE = re.compile(r"social:note:(private|readers):([0-9]{1,10})")


class SocialReadingNote(StatesGroup):
    waiting_for_text = State()


def _book_id(match: re.Match[str] | None) -> int | None:
    if match is None:
        return None
    value = int(match.group(2))
    return value if 0 < value <= 2_147_483_647 else None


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
        line = texts.social_reader_name(match.user.display_name, progress_text, match.today)
        lines.append(line)
    await show(
        callback,
        texts.social_readers(progress.book.title, lines) if lines else texts.SOCIAL_NO_READERS,
        keyboards.social_readers_kb(book_id),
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


@private_router.callback_query(F.data.startswith("social:notes:"))
async def on_notes(callback: CallbackQuery, session: AsyncSession) -> None:
    match = SOCIAL_BOOK_RE.fullmatch(callback.data or "")
    book_id = _book_id(match)
    if book_id is None:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    progress = await books_repo.get_progress(session, callback.from_user.id, book_id)
    if progress is None:
        await callback.answer(texts.BOOK_NOT_FOUND, show_alert=True)
        return
    await callback.answer()
    await show(callback, texts.SOCIAL_ASK_NOTE, keyboards.social_note_kb(book_id))


@private_router.callback_query(F.data.startswith("social:note:"))
async def on_note_choice(callback: CallbackQuery, session: AsyncSession, state: FSMContext) -> None:
    match = SOCIAL_NOTE_RE.fullmatch(callback.data or "")
    if match is None:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    visibility = match.group(1)
    book_id = int(match.group(2))
    if not await books_repo.get_progress(session, callback.from_user.id, book_id):
        await callback.answer(texts.BOOK_NOT_FOUND, show_alert=True)
        return
    await state.set_state(SocialReadingNote.waiting_for_text)
    await state.update_data(book_id=book_id, visibility=visibility)
    await callback.answer()
    await show(callback, texts.SOCIAL_ASK_NOTE, None)


@private_router.message(SocialReadingNote.waiting_for_text, F.text)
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
        if prefix.isascii() and prefix.isdigit():
            page_number = int(prefix)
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
        keyboards.social_profile_kb(privacy.discoverable, privacy.show_progress),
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
        keyboards.social_profile_kb(privacy.discoverable, privacy.show_progress),
    )


@private_router.callback_query(F.data == "social:profile")
async def on_social_profile(callback: CallbackQuery, session: AsyncSession) -> None:
    privacy = await social_repo.get_or_create_privacy(session, callback.from_user.id)
    await session.commit()
    await callback.answer()
    await show(
        callback,
        texts.SOCIAL_PROFILE_MENU,
        keyboards.social_profile_kb(privacy.discoverable, privacy.show_progress),
    )


@router.message(F.text == "👥 هم‌خوانی")
async def on_social_profile_message(message: Message, session: AsyncSession) -> None:
    privacy = await social_repo.get_or_create_privacy(session, message.from_user.id)
    await session.commit()
    await message.answer(
        texts.SOCIAL_PROFILE_MENU,
        reply_markup=keyboards.social_profile_kb(privacy.discoverable, privacy.show_progress),
    )
