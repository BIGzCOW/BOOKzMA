import re
from html import escape

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.exceptions import TelegramAPIError
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, Message, ReplyParameters
from sqlalchemy.ext.asyncio import AsyncSession

from BOOKzMA import keyboards, texts
from BOOKzMA.config import Settings
from BOOKzMA.db.models import User
from BOOKzMA.handlers.common import show
from BOOKzMA.repositories import badges as badges_repo
from BOOKzMA.repositories import readings, streak_freezes, users
from BOOKzMA.repositories import mesbak as mesbak_repo
from BOOKzMA.repositories import support as support_repo
from BOOKzMA.services.mesbak import completed_days, current_streak
from BOOKzMA.services.streak import displayed_streak, longest_streak
from BOOKzMA.utils import fa, local_today

router = Router()
SUPPORT_ACTION_RE = re.compile(
    r"support:(reply|block|continue):(\d{1,20})(?::(\d{1,20}))?"
)
SUPPORT_CATEGORY_RE = re.compile(r"support:category:(bug|idea|question|feedback|other)")
SUPPORT_CLOSE_REOPEN_RE = re.compile(r"support:(close|reopen):(\d{1,20})")
SUPPORT_CLOSE_ACTION_RE = re.compile(r"support:close_(confirm|cancel|skip):(\d{1,20})")
SUPPORT_ADMIN_TICKETS_RE = re.compile(
    r"support:admin:tickets(?::(open|resolved|closed|all):(\d{1,5}))?"
)
SUPPORT_ADMIN_TICKET_RE = re.compile(
    r"support:admin:ticket:(\d{1,10})(?::(open|resolved|closed|all):(\d{1,5}))?"
)
SUPPORT_ADMIN_HISTORY_RE = re.compile(
    r"support:admin:history:(\d{1,10}):(open|resolved|closed|all):(\d{1,5}):(\d{1,5})"
)
MAX_SUPPORT_TICKET_ID = 2_147_483_647
MAX_TELEGRAM_MESSAGE_ID = 9_223_372_036_854_775_807
SUPPORT_ADMIN_PAGE_SIZE = 8
SUPPORT_HISTORY_PAGE_SIZE = 5


def _support_ticket_id(data: str | None, action: str) -> int | None:
    match = SUPPORT_ACTION_RE.fullmatch(data or "")
    if match is None or match[1] != action:
        return None
    ticket_id = int(match[2])
    return ticket_id if ticket_id <= MAX_SUPPORT_TICKET_ID else None


async def _remove_support_prompt_markup(message: Message, data: dict) -> None:
    prompt_message_id = data.get("support_prompt_message_id")
    if not isinstance(prompt_message_id, int):
        return
    try:
        await message.bot.edit_message_reply_markup(
            chat_id=message.chat.id,
            message_id=prompt_message_id,
            reply_markup=None,
        )
    except TelegramAPIError:
        pass


def _support_reply_parameters(message_id: int | None) -> ReplyParameters | None:
    if not isinstance(message_id, int) or message_id <= 0:
        return None
    return ReplyParameters(message_id=message_id, allow_sending_without_reply=True)


class SupportTicket(StatesGroup):
    waiting_for_message = State()


class SupportReply(StatesGroup):
    waiting_for_message = State()


class SupportClose(StatesGroup):
    waiting_for_comment = State()


SUPPORT_FORM_STATES = frozenset(
    state.state
    for state in (
        *SupportTicket.__all_states__,
        *SupportReply.__all_states__,
        *SupportClose.__all_states__,
    )
)


async def render_profile(event: Message | CallbackQuery, session: AsyncSession) -> None:
    tg = event.from_user if isinstance(event, Message) else event.from_user
    user = await users.get_or_create(session, tg.id, tg.username, tg.full_name)
    today = local_today(user.timezone)
    mesbak_profile = await mesbak_repo.get_profile(session, user.id, today)
    mesbak_streak = None
    mesbak_freeze_balance = 0
    if mesbak_profile is not None and mesbak_profile.enabled:
        mesbak_freeze_days = await streak_freezes.used_days(session, user.id, habit="mesbak")
        mesbak_streak = current_streak(
            completed_days(await mesbak_repo.daily_records(session, user.id)),
            today,
            mesbak_freeze_days,
        )
        mesbak_freeze_balance = await streak_freezes.balance(session, user.id, habit="mesbak")
    await session.commit()
    days = await readings.get_days(session, user.id)
    frozen_days = await streak_freezes.used_days(session, user.id)
    profile_text = texts.profile(
        displayed_streak(
            days,
            local_today(user.timezone),
            frozen_days,
            user.comeback_bonus_days,
            user.comeback_base_day,
        ),
        longest_streak(days, frozen_days),
        await streak_freezes.balance(session, user.id),
        user.leaderboard_opt_out,
        await badges_repo.list_for_user(session, user.id),
        mesbak_streak,
        mesbak_freeze_balance,
    )
    if isinstance(event, Message):
        await event.answer(
            profile_text, reply_markup=keyboards.profile_menu_kb(user.leaderboard_opt_out)
        )
    else:
        await show(
            event,
            profile_text,
            keyboards.profile_kb(
                user.leaderboard_opt_out, mesbak_profile is not None and mesbak_profile.enabled
            ),
        )


@router.message(Command("profile"))
@router.message(F.text == "👤 پروفایل")
async def on_profile(message: Message, session: AsyncSession) -> None:
    await render_profile(message, session)


@router.message(F.text == "⚙️ تنظیمات")
async def on_profile_settings(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        texts.PROFILE_SETTINGS_MENU,
        reply_markup=keyboards.profile_settings_menu_kb(),
    )


@router.message(F.text == "🔙 پروفایل")
async def on_profile_back(message: Message, session: AsyncSession, state: FSMContext) -> None:
    await state.clear()
    await render_profile(message, session)


@router.message(F.text.in_({"➖ خروج از لیدربورد", "➕ حضور در لیدربورد"}))
async def on_menu_leaderboard_toggle(message: Message, session: AsyncSession) -> None:
    if message.from_user is None:
        return
    user = await users.get_or_create(
        session, message.from_user.id, message.from_user.username, message.from_user.full_name
    )
    desired_opt_out = message.text == "➖ خروج از لیدربورد"
    if user.leaderboard_opt_out != desired_opt_out:
        await users.set_leaderboard_opt_out(session, user.id, desired_opt_out)
        await session.commit()
    await render_profile(message, session)


@router.callback_query(F.data == "leaderboard:toggle")
async def on_leaderboard_toggle(callback: CallbackQuery, session: AsyncSession) -> None:
    user = await users.get_or_create(
        session,
        callback.from_user.id,
        callback.from_user.username,
        callback.from_user.full_name,
    )
    opt_out = not user.leaderboard_opt_out
    await users.set_leaderboard_opt_out(session, user.id, opt_out)
    await session.commit()
    await callback.answer("از لیدربورد خارج شدی" if opt_out else "در لیدربورد حضور داری")
    await render_profile(callback, session)


@router.callback_query(F.data == "leaderboard")
async def on_leaderboard(callback: CallbackQuery, session: AsyncSession) -> None:
    rows = await users.leaderboard_rows(session)
    text = _leaderboard_text(rows)
    current_user = await users.get_or_create(
        session,
        callback.from_user.id,
        callback.from_user.username,
        callback.from_user.full_name,
    )
    today = local_today(current_user.timezone)
    mesbak_profile = await mesbak_repo.get_profile(session, current_user.id, today)
    await session.commit()
    await callback.answer()
    if isinstance(callback.message, Message):
        await callback.message.edit_text(
            text,
            reply_markup=keyboards.profile_kb(
                current_user.leaderboard_opt_out,
                mesbak_profile is not None and mesbak_profile.enabled,
            ),
        )


def _leaderboard_text(rows) -> str:
    scores = []
    for _user_id, display_name, timezone_name, bonus_days, bonus_base, days, frozen_days in rows:
        current = displayed_streak(
            days, local_today(timezone_name), frozen_days, bonus_days, bonus_base
        )
        if current:
            scores.append((current, (display_name or "کتاب‌خوان").replace("\n", " ")))
    scores.sort(key=lambda row: (-row[0], row[1]))
    return texts.streak_leaderboard(scores)


@router.message(F.text == "🏅 لیدربورد")
async def on_menu_leaderboard(message: Message, session: AsyncSession) -> None:
    if message.from_user is None:
        return
    rows = await users.leaderboard_rows(session)
    user = await users.get_or_create(
        session, message.from_user.id, message.from_user.username, message.from_user.full_name
    )
    await session.commit()
    await message.answer(
        _leaderboard_text(rows),
        reply_markup=keyboards.leaderboard_kb(user.leaderboard_opt_out),
    )


@router.callback_query(F.data == "support")
async def on_support_callback(callback: CallbackQuery, settings: Settings) -> None:
    support_username = settings.support_telegram_username.strip().removeprefix("@")
    support_url = (
        f"https://t.me/{support_username}"
        if re.fullmatch(r"[A-Za-z0-9_]{5,32}", support_username)
        else ""
    )
    github_url = settings.github_url.strip()
    if not re.fullmatch(r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/?", github_url):
        github_url = ""
    await callback.answer()
    await show(
        callback,
        texts.support(),
        keyboards.support_kb(github_url, support_url),
    )


@router.callback_query(
    F.data == "support:ticket",
    lambda callback: (
        isinstance(callback.message, Message) and callback.message.chat.type == "private"
    ),
)
async def on_support_ticket(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession
) -> None:
    user = await users.get_or_create(
        session,
        callback.from_user.id,
        callback.from_user.username,
        callback.from_user.full_name,
    )
    if await support_repo.is_blocked(session, user.id):
        await callback.answer(texts.SUPPORT_USER_BLOCKED, show_alert=True)
        return
    await state.clear()
    await callback.answer()
    await show(callback, texts.SUPPORT_ASK_CATEGORY, keyboards.support_category_kb())


@router.callback_query(
    F.data == "support:ticket",
    lambda callback: (
        not isinstance(callback.message, Message) or callback.message.chat.type != "private"
    ),
)
async def on_group_support_ticket(callback: CallbackQuery) -> None:
    await callback.answer(texts.BOOK_PRIVATE_ONLY, show_alert=True)


@router.callback_query(
    F.data.startswith("support:category:"),
    lambda callback: (
        isinstance(callback.message, Message) and callback.message.chat.type == "private"
    ),
)
async def on_support_category(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession
) -> None:
    match = SUPPORT_CATEGORY_RE.fullmatch(callback.data or "")
    if match is None:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    slug = match[1]
    user = await users.get_or_create(
        session,
        callback.from_user.id,
        callback.from_user.username,
        callback.from_user.full_name,
    )
    if await support_repo.is_blocked(session, user.id):
        await callback.answer(texts.SUPPORT_USER_BLOCKED, show_alert=True)
        return
    ticket = await support_repo.create_ticket(session, user.id, category=slug)
    await session.commit()
    category_label = texts.SUPPORT_CATEGORIES.get(ticket.category or "", "بدون دسته‌بندی")
    await state.clear()
    await state.set_data(
        {
            "support_ticket_id": ticket.id,
            "support_prompt_message_id": (
                callback.message.message_id if isinstance(callback.message, Message) else None
            ),
        }
    )
    await state.set_state(SupportTicket.waiting_for_message)
    await callback.answer()
    await show(
        callback,
        texts.SUPPORT_TICKET_OPENED.format(
            ticket_id=fa(ticket.id), category=category_label
        ),
        keyboards.support_cancel_kb(),
    )


@router.callback_query(
    F.data.startswith("support:continue:"),
    lambda callback: (
        isinstance(callback.message, Message) and callback.message.chat.type == "private"
    ),
)
async def on_support_continue(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession
) -> None:
    ticket_id = _support_ticket_id(callback.data, "continue")
    ticket = await support_repo.get_ticket(session, ticket_id) if ticket_id else None
    if ticket is None or ticket.user_id != callback.from_user.id:
        await callback.answer(texts.SUPPORT_TICKET_MISSING, show_alert=True)
        return
    if await support_repo.is_blocked(session, ticket.user_id):
        await callback.answer(texts.SUPPORT_USER_BLOCKED, show_alert=True)
        return
    if ticket.status != "open":
        await callback.answer(texts.SUPPORT_TICKET_NOT_OPEN, show_alert=True)
        if isinstance(callback.message, Message):
            try:
                await callback.message.edit_reply_markup(
                    reply_markup=keyboards.support_user_reply_kb(
                        ticket.id, status=ticket.status
                    )
                )
            except TelegramAPIError:
                pass
        return
    await state.clear()
    await state.set_data(
        {
            "support_ticket_id": ticket.id,
            "support_prompt_message_id": (
                callback.message.message_id if isinstance(callback.message, Message) else None
            ),
        }
    )
    await state.set_state(SupportTicket.waiting_for_message)
    await callback.answer()
    await show(callback, texts.SUPPORT_ASK_MESSAGE, keyboards.support_cancel_kb())


@router.message(Command("support"))
@router.message(F.text == "💚 حمایت از پروژه")
@router.message(F.text == "💬 پشتیبانی")
@router.message(F.text == "💬 پشتیبانی / پیشنهاد")
async def on_support(message: Message, state: FSMContext, settings: Settings) -> None:
    await state.clear()
    support_username = settings.support_telegram_username.strip().removeprefix("@")
    support_url = (
        f"https://t.me/{support_username}"
        if re.fullmatch(r"[A-Za-z0-9_]{5,32}", support_username)
        else ""
    )
    github_url = settings.github_url.strip()
    if not re.fullmatch(r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/?", github_url):
        github_url = ""
    await message.answer(
        texts.support(), reply_markup=keyboards.support_kb(github_url, support_url)
    )


@router.message(
    SupportTicket.waiting_for_message,
    F.chat.type == "private",
    ~F.text.startswith("/"),
    flags={"book_form_input": True},
)
async def on_support_message(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    settings: Settings,
) -> None:
    if message.from_user is None:
        return
    if not settings.admin_ids:
        await state.clear()
        await message.answer(texts.SUPPORT_NOT_CONFIGURED)
        return
    data = await state.get_data()
    ticket_id = data.get("support_ticket_id")
    ticket = (
        await support_repo.get_ticket(session, ticket_id) if isinstance(ticket_id, int) else None
    )
    if ticket is None or ticket.user_id != message.from_user.id or ticket.status != "open":
        await state.clear()
        await message.answer(texts.SUPPORT_TICKET_MISSING)
        return
    if await support_repo.is_blocked(session, ticket.user_id):
        await state.clear()
        await message.answer(texts.SUPPORT_USER_BLOCKED)
        return
    name = escape(message.from_user.full_name)
    username = (
        f" (@{escape(message.from_user.username)})" if message.from_user.username else ""
    )
    category = texts.SUPPORT_CATEGORIES.get(
        getattr(ticket, "category", None) or "other", texts.SUPPORT_CATEGORIES["other"]
    )
    delivered = False
    for admin_id in settings.admin_ids:
        try:
            ticket_header = await message.bot.send_message(
                chat_id=admin_id,
                text=texts.SUPPORT_ADMIN_TICKET.format(
                    ticket_id=fa(ticket.id),
                    name=name,
                    username=username,
                    category=category,
                    user_id=message.from_user.id,
                ),
                reply_markup=keyboards.support_reply_kb(
                    ticket.id,
                    ticket.user_id,
                    False,
                    source_message_id=message.message_id,
                ),
            )
            await message.bot.copy_message(
                chat_id=admin_id,
                from_chat_id=message.chat.id,
                message_id=message.message_id,
                reply_to_message_id=ticket_header.message_id,
            )
            delivered = True
        except TelegramAPIError:
            continue

    if delivered:
        await support_repo.record_message(
            session,
            ticket.id,
            message.from_user.id,
            "user_message",
            source_message_id=message.message_id,
        )
        await session.commit()
        await _remove_support_prompt_markup(message, data)
        await state.clear()
    else:
        await session.rollback()
    await message.answer(
        texts.SUPPORT_RECEIVED if delivered else texts.SUPPORT_DELIVERY_FAILED,
        reply_markup=keyboards.support_user_reply_kb(ticket.id) if delivered else None,
    )


@router.callback_query(
    F.data.startswith("support:reply:"),
    lambda callback: (
        isinstance(callback.message, Message) and callback.message.chat.type == "private"
    ),
)
async def on_support_reply(
    callback: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
    settings: Settings,
) -> None:
    if callback.from_user.id not in settings.admin_ids:
        await callback.answer(texts.SUPPORT_REPLY_UNAUTHORIZED, show_alert=True)
        return
    ticket_id = _support_ticket_id(callback.data, "reply")
    match = SUPPORT_ACTION_RE.fullmatch(callback.data or "")
    ticket = await support_repo.get_ticket(session, ticket_id) if ticket_id else None
    source_message_id = int(match[3]) if match and match[3] else None
    if (
        ticket is None
        or ticket.status != "open"
        or (
            source_message_id is not None
            and not 1 <= source_message_id <= MAX_TELEGRAM_MESSAGE_ID
        )
    ):
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    await state.clear()
    await state.set_data(
        {
            "support_ticket_id": ticket.id,
            "support_reply_to_message_id": source_message_id,
            "support_prompt_message_id": (
                callback.message.message_id if isinstance(callback.message, Message) else None
            ),
        }
    )
    await state.set_state(SupportReply.waiting_for_message)
    await callback.answer()
    await show(callback, texts.SUPPORT_ASK_REPLY, keyboards.support_cancel_kb())


@router.callback_query(
    F.data.startswith("support:block:"),
    lambda callback: (
        isinstance(callback.message, Message) and callback.message.chat.type == "private"
    ),
)
async def on_support_block(
    callback: CallbackQuery, session: AsyncSession, settings: Settings
) -> None:
    if callback.from_user.id not in settings.admin_ids:
        await callback.answer(texts.SUPPORT_REPLY_UNAUTHORIZED, show_alert=True)
        return
    ticket_id = _support_ticket_id(callback.data, "block")
    ticket = await support_repo.get_ticket(session, ticket_id) if ticket_id else None
    if ticket is None:
        await callback.answer(texts.SUPPORT_TICKET_MISSING, show_alert=True)
        return
    blocked = await support_repo.toggle_block(session, ticket.user_id, callback.from_user.id)
    await session.commit()
    await callback.answer(texts.SUPPORT_BLOCKED if blocked else texts.SUPPORT_UNBLOCKED)
    if isinstance(callback.message, Message):
        try:
            await callback.message.edit_reply_markup(
                reply_markup=keyboards.support_ticket_detail_kb(
                    ticket.id, ticket.status, ticket.user_id, blocked
                )
            )
        except TelegramAPIError:
            return


@router.callback_query(
    F.data.startswith("support:close:"),
    lambda callback: (
        isinstance(callback.message, Message) and callback.message.chat.type == "private"
    ),
)
async def on_support_close(
    callback: CallbackQuery, session: AsyncSession, settings: Settings
) -> None:
    if callback.from_user.id not in settings.admin_ids:
        await callback.answer(texts.SUPPORT_REPLY_UNAUTHORIZED, show_alert=True)
        return
    match = SUPPORT_CLOSE_REOPEN_RE.fullmatch(callback.data or "")
    if match is None or match[1] != "close":
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    ticket_id = int(match[2])
    if ticket_id > MAX_SUPPORT_TICKET_ID:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    ticket = await support_repo.get_ticket(session, ticket_id) if ticket_id else None
    if ticket is None or ticket.status != "open":
        await callback.answer(texts.SUPPORT_TICKET_MISSING, show_alert=True)
        return
    await callback.answer()
    if isinstance(callback.message, Message):
        try:
            await callback.message.edit_reply_markup(
                reply_markup=keyboards.support_close_confirm_kb(ticket.id)
            )
        except TelegramAPIError:
            return


@router.callback_query(
    F.data.startswith("support:close_cancel:"),
    lambda callback: (
        isinstance(callback.message, Message) and callback.message.chat.type == "private"
    ),
)
async def on_support_close_cancel(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession, settings: Settings
) -> None:
    if callback.from_user.id not in settings.admin_ids:
        await callback.answer(texts.SUPPORT_REPLY_UNAUTHORIZED, show_alert=True)
        return
    match = SUPPORT_CLOSE_ACTION_RE.fullmatch(callback.data or "")
    if match is None or match[1] != "cancel":
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    ticket_id = int(match[2])
    if ticket_id > MAX_SUPPORT_TICKET_ID:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    ticket = await support_repo.get_ticket(session, ticket_id)
    if ticket is None:
        await callback.answer(texts.SUPPORT_TICKET_MISSING, show_alert=True)
        return
    await state.clear()
    blocked = await support_repo.is_blocked(session, ticket.user_id)
    await callback.answer()
    await show(
        callback,
        texts.SUPPORT_CLOSE_CANCELLED.format(ticket_id=fa(ticket.id)),
        keyboards.support_ticket_detail_kb(ticket.id, ticket.status, ticket.user_id, blocked),
    )


@router.callback_query(
    F.data.startswith("support:close_confirm:"),
    lambda callback: (
        isinstance(callback.message, Message) and callback.message.chat.type == "private"
    ),
)
async def on_support_close_confirm(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession, settings: Settings
) -> None:
    if callback.from_user.id not in settings.admin_ids:
        await callback.answer(texts.SUPPORT_REPLY_UNAUTHORIZED, show_alert=True)
        return
    match = SUPPORT_CLOSE_ACTION_RE.fullmatch(callback.data or "")
    if match is None or match[1] != "confirm":
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    ticket_id = int(match[2])
    if ticket_id > MAX_SUPPORT_TICKET_ID:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    ticket = await support_repo.get_ticket(session, ticket_id)
    if ticket is None:
        await callback.answer(texts.SUPPORT_TICKET_MISSING, show_alert=True)
        return
    if ticket.status != "open":
        await callback.answer(texts.SUPPORT_TICKET_ALREADY_CLOSED, show_alert=True)
        return
    await state.clear()
    await state.set_data(
        {
            "support_ticket_id": ticket.id,
            "support_prompt_message_id": (
                callback.message.message_id if isinstance(callback.message, Message) else None
            ),
        }
    )
    await state.set_state(SupportClose.waiting_for_comment)
    await callback.answer()
    await show(
        callback,
        texts.SUPPORT_CLOSE_COMMENT_PROMPT,
        keyboards.support_close_comment_kb(ticket.id),
    )


@router.callback_query(
    F.data.startswith("support:close_skip:"),
    lambda callback: (
        isinstance(callback.message, Message) and callback.message.chat.type == "private"
    ),
)
async def on_support_close_skip(
    callback: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
    settings: Settings,
) -> None:
    if callback.from_user.id not in settings.admin_ids:
        await callback.answer(texts.SUPPORT_REPLY_UNAUTHORIZED, show_alert=True)
        return
    match = SUPPORT_CLOSE_ACTION_RE.fullmatch(callback.data or "")
    if match is None or match[1] != "skip":
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    ticket_id = int(match[2])
    if ticket_id > MAX_SUPPORT_TICKET_ID:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    ticket = await support_repo.get_ticket(session, ticket_id)
    if ticket is None or ticket.status != "open":
        await callback.answer(texts.SUPPORT_TICKET_MISSING, show_alert=True)
        return
    first_message_id = await support_repo.first_user_message_id(session, ticket.id)
    await support_repo.close_ticket(session, ticket.id, callback.from_user.id)
    await session.commit()
    await state.clear()
    await callback.answer()
    notice_kwargs = {
        "chat_id": ticket.user_id,
        "text": texts.SUPPORT_TICKET_CLOSED_NOTICE.format(
            ticket_id=fa(ticket.id),
            category=texts.SUPPORT_CATEGORIES.get(ticket.category or "", "بدون دسته‌بندی"),
        ),
        "reply_markup": keyboards.support_user_reply_kb(ticket.id, status="closed"),
    }
    reply_parameters = _support_reply_parameters(first_message_id)
    if reply_parameters is not None:
        notice_kwargs["reply_parameters"] = reply_parameters
    try:
        await callback.bot.send_message(**notice_kwargs)
    except TelegramAPIError:
        pass
    blocked = await support_repo.is_blocked(session, ticket.user_id)
    await show(
        callback,
        texts.SUPPORT_TICKET_CLOSED.format(ticket_id=fa(ticket.id)),
        keyboards.support_ticket_detail_kb(
            ticket.id, "closed", ticket.user_id, blocked
        ),
    )


@router.message(
    SupportClose.waiting_for_comment,
    F.chat.type == "private",
    flags={"book_form_input": True},
)
async def on_support_close_comment(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    settings: Settings,
) -> None:
    if message.from_user is None or message.from_user.id not in settings.admin_ids:
        await state.clear()
        return
    if message.text and message.text.startswith("/"):
        await state.clear()
        return
    data = await state.get_data()
    ticket_id = data.get("support_ticket_id")
    ticket = (
        await support_repo.get_ticket(session, ticket_id) if isinstance(ticket_id, int) else None
    )
    if ticket is None or ticket.status != "open":
        await state.clear()
        await message.answer(texts.SUPPORT_TICKET_MISSING)
        return
    first_message_id = await support_repo.first_user_message_id(session, ticket.id)
    copy_kwargs = {
        "chat_id": ticket.user_id,
        "from_chat_id": message.chat.id,
        "message_id": message.message_id,
    }
    reply_parameters = _support_reply_parameters(first_message_id)
    if reply_parameters is not None:
        copy_kwargs["reply_parameters"] = reply_parameters
    try:
        await message.bot.copy_message(**copy_kwargs)
    except TelegramAPIError:
        await message.answer(texts.SUPPORT_REPLY_FAILED)
        return
    await support_repo.record_message(
        session,
        ticket.id,
        message.from_user.id,
        "admin_reply",
        source_message_id=message.message_id,
    )
    await support_repo.close_ticket(session, ticket.id, message.from_user.id)
    await session.commit()
    notice_kwargs = {
        "chat_id": ticket.user_id,
        "text": texts.SUPPORT_TICKET_CLOSED_NOTICE.format(
            ticket_id=fa(ticket.id),
            category=texts.SUPPORT_CATEGORIES.get(ticket.category or "", "بدون دسته‌بندی"),
        ),
        "reply_markup": keyboards.support_user_reply_kb(ticket.id, status="closed"),
    }
    if reply_parameters is not None:
        notice_kwargs["reply_parameters"] = reply_parameters
    try:
        await message.bot.send_message(**notice_kwargs)
    except TelegramAPIError:
        pass
    await state.clear()
    prompt_message_id = data.get("support_prompt_message_id")
    if isinstance(prompt_message_id, int):
        try:
            await message.bot.edit_message_text(
                chat_id=message.chat.id,
                message_id=prompt_message_id,
                text=texts.SUPPORT_TICKET_CLOSED.format(ticket_id=fa(ticket.id)),
                reply_markup=keyboards.support_ticket_detail_kb(
                    ticket.id,
                    "closed",
                    ticket.user_id,
                    await support_repo.is_blocked(session, ticket.user_id),
                ),
            )
        except TelegramAPIError:
            pass
    await message.answer(texts.SUPPORT_CLOSE_COMMENT_SENT)


@router.callback_query(
    F.data.startswith("support:reopen:"),
    lambda callback: (
        isinstance(callback.message, Message) and callback.message.chat.type == "private"
    ),
)
async def on_support_reopen(
    callback: CallbackQuery, session: AsyncSession, settings: Settings
) -> None:
    match = SUPPORT_CLOSE_REOPEN_RE.fullmatch(callback.data or "")
    if match is None or match[1] != "reopen":
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    ticket_id = int(match[2])
    if ticket_id > MAX_SUPPORT_TICKET_ID:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    ticket = await support_repo.get_ticket(session, ticket_id) if ticket_id else None
    if ticket is None:
        await callback.answer(texts.SUPPORT_TICKET_MISSING, show_alert=True)
        return
    is_admin = callback.from_user.id in settings.admin_ids
    if not is_admin and ticket.user_id != callback.from_user.id:
        await callback.answer(texts.SUPPORT_REPLY_UNAUTHORIZED, show_alert=True)
        return
    if ticket.status == "open":
        await callback.answer(texts.SUPPORT_TICKET_ALREADY_OPEN)
        return
    await support_repo.reopen_ticket(session, ticket.id, callback.from_user.id)
    await session.commit()
    await callback.answer(texts.SUPPORT_TICKET_REOPENED.format(ticket_id=fa(ticket.id)))
    if is_admin:
        try:
            await callback.bot.send_message(
                chat_id=ticket.user_id,
                text=texts.SUPPORT_TICKET_REOPENED.format(ticket_id=fa(ticket.id)),
                reply_markup=keyboards.support_user_reply_kb(ticket.id),
            )
        except TelegramAPIError:
            pass
    if isinstance(callback.message, Message):
        try:
            await callback.message.edit_reply_markup(
                reply_markup=(
                    keyboards.support_ticket_detail_kb(
                        ticket.id, "open", ticket.user_id,
                        await support_repo.is_blocked(session, ticket.user_id),
                    )
                    if is_admin
                    else keyboards.support_user_reply_kb(ticket.id)
                )
            )
        except TelegramAPIError:
            return


async def _show_support_admin_tickets(
    event: Message | CallbackQuery,
    session: AsyncSession,
    status_filter: str,
    page: int,
) -> None:
    counts = await support_repo.ticket_status_counts(session)
    total = sum(counts.values()) if status_filter == "all" else counts.get(status_filter, 0)
    page_count = max(1, (total + SUPPORT_ADMIN_PAGE_SIZE - 1) // SUPPORT_ADMIN_PAGE_SIZE)
    page = min(max(page, 0), page_count - 1)
    tickets = await support_repo.list_tickets(
        session,
        None if status_filter == "all" else status_filter,
        offset=page * SUPPORT_ADMIN_PAGE_SIZE,
        limit=SUPPORT_ADMIN_PAGE_SIZE,
    )
    await session.commit()
    text = texts.SUPPORT_ADMIN_TICKETS.format(
        filter_label={
            "open": "تیکت‌های باز",
            "resolved": "تیکت‌های حل‌شده",
            "closed": "تیکت‌های بسته",
            "all": "همهٔ تیکت‌ها",
        }[status_filter],
        open_count=fa(counts["open"]),
        resolved_count=fa(counts["resolved"]),
        closed_count=fa(counts["closed"]),
        page=fa(page + 1),
        page_count=fa(page_count),
    )
    if not tickets:
        text = f"{text}\n{texts.SUPPORT_ADMIN_TICKETS_EMPTY}"
    await show(
        event,
        text,
        keyboards.support_admin_tickets_kb(
            tickets, status_filter, page, page_count, counts
        ),
    )


@router.callback_query(
    F.data.startswith("support:admin:tickets"),
    lambda callback: (
        isinstance(callback.message, Message) and callback.message.chat.type == "private"
    ),
)
async def on_support_admin_tickets(
    callback: CallbackQuery, session: AsyncSession, settings: Settings
) -> None:
    if callback.from_user.id not in settings.admin_ids:
        await callback.answer(texts.SUPPORT_REPLY_UNAUTHORIZED, show_alert=True)
        return
    match = SUPPORT_ADMIN_TICKETS_RE.fullmatch(callback.data or "")
    if match is None:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    status_filter = match[1] or "open"
    page = int(match[2] or 0)
    await callback.answer()
    await _show_support_admin_tickets(callback, session, status_filter, page)


@router.callback_query(
    F.data.startswith("support:admin:ticket:"),
    lambda callback: (
        isinstance(callback.message, Message) and callback.message.chat.type == "private"
    ),
)
async def on_support_admin_ticket(
    callback: CallbackQuery, session: AsyncSession, settings: Settings
) -> None:
    if callback.from_user.id not in settings.admin_ids:
        await callback.answer(texts.SUPPORT_REPLY_UNAUTHORIZED, show_alert=True)
        return
    match = SUPPORT_ADMIN_TICKET_RE.fullmatch(callback.data or "")
    if match is None:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    ticket_id = int(match[1])
    if ticket_id > MAX_SUPPORT_TICKET_ID:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    status_filter = match[2] or "open"
    page = int(match[3] or 0)
    ticket = await support_repo.get_ticket(session, ticket_id)
    if ticket is None:
        await callback.answer(texts.SUPPORT_TICKET_MISSING, show_alert=True)
        return
    user = await session.get(User, ticket.user_id)
    blocked = await support_repo.is_blocked(session, ticket.user_id)
    await session.commit()
    await callback.answer()
    await show(
        callback,
        texts.SUPPORT_ADMIN_TICKET_DETAIL.format(
            ticket_id=fa(ticket.id),
            name=escape(user.display_name if user and user.display_name else "کاربر"),
            username=(f" (@{escape(user.username)})" if user and user.username else ""),
            user_id=ticket.user_id,
            category=texts.SUPPORT_CATEGORIES.get(
                ticket.category or "", "بدون دسته‌بندی"
            ),
            status={"open": "باز", "resolved": "حل‌شده", "closed": "بسته"}.get(
                ticket.status, ticket.status
            ),
        ),
        keyboards.support_ticket_detail_kb(
            ticket.id, ticket.status, ticket.user_id, blocked, status_filter, page
        ),
    )


@router.callback_query(
    F.data.startswith("support:admin:history:"),
    lambda callback: (
        isinstance(callback.message, Message) and callback.message.chat.type == "private"
    ),
)
async def on_support_admin_history(
    callback: CallbackQuery,
    session: AsyncSession,
    settings: Settings,
) -> None:
    if callback.from_user.id not in settings.admin_ids:
        await callback.answer(texts.SUPPORT_REPLY_UNAUTHORIZED, show_alert=True)
        return
    match = SUPPORT_ADMIN_HISTORY_RE.fullmatch(callback.data or "")
    if match is None:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    ticket_id, status_filter, ticket_page, history_page = (
        int(match[1]),
        match[2],
        int(match[3]),
        int(match[4]),
    )
    if ticket_id > MAX_SUPPORT_TICKET_ID:
        await callback.answer(texts.INVALID_ACTION, show_alert=True)
        return
    ticket = await support_repo.get_ticket(session, ticket_id)
    if ticket is None:
        await callback.answer(texts.SUPPORT_TICKET_MISSING, show_alert=True)
        return
    events, total = await support_repo.list_ticket_messages(
        session,
        ticket.id,
        offset=history_page * SUPPORT_HISTORY_PAGE_SIZE,
        limit=SUPPORT_HISTORY_PAGE_SIZE,
    )
    page_count = max(1, (total + SUPPORT_HISTORY_PAGE_SIZE - 1) // SUPPORT_HISTORY_PAGE_SIZE)
    clamped_page = min(max(history_page, 0), page_count - 1)
    if clamped_page != history_page:
        history_page = clamped_page
        events, total = await support_repo.list_ticket_messages(
            session,
            ticket.id,
            offset=history_page * SUPPORT_HISTORY_PAGE_SIZE,
            limit=SUPPORT_HISTORY_PAGE_SIZE,
        )
    await session.commit()
    await callback.answer()
    await show(
        callback,
        texts.SUPPORT_ADMIN_HISTORY.format(
            ticket_id=fa(ticket.id),
            start=fa(history_page * SUPPORT_HISTORY_PAGE_SIZE + 1 if total else 0),
            end=fa(history_page * SUPPORT_HISTORY_PAGE_SIZE + len(events)),
            total=fa(total),
            page=fa(history_page + 1),
            page_count=fa(page_count),
        )
        + (f"\n{texts.SUPPORT_ADMIN_HISTORY_EMPTY}" if not events else ""),
        keyboards.support_ticket_history_kb(
            ticket.id, status_filter, ticket_page, history_page, page_count
        ),
    )
    for event in events:
        if event.source_message_id is None:
            continue
        is_user_message = event.kind == "user_message"
        header_text = (
            texts.SUPPORT_HISTORY_USER_HEADER
            if is_user_message
            else texts.SUPPORT_HISTORY_ADMIN_HEADER
        ).format(ticket_id=fa(ticket.id))
        header = await callback.bot.send_message(
            chat_id=callback.from_user.id,
            text=header_text,
        )
        reply_markup = (
            keyboards.support_history_message_kb(ticket.id, event.source_message_id)
            if is_user_message and ticket.status == "open"
            else None
        )
        try:
            await callback.bot.copy_message(
                chat_id=callback.from_user.id,
                from_chat_id=event.actor_id,
                message_id=event.source_message_id,
                reply_to_message_id=header.message_id,
                reply_markup=reply_markup,
            )
        except TelegramAPIError:
            await callback.bot.send_message(
                chat_id=callback.from_user.id,
                text=texts.SUPPORT_HISTORY_UNAVAILABLE,
                reply_to_message_id=header.message_id,
            )


@router.message(
    SupportReply.waiting_for_message,
    F.chat.type == "private",
    flags={"book_form_input": True},
)
async def on_support_reply_message(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    settings: Settings,
) -> None:
    if message.from_user is None or message.from_user.id not in settings.admin_ids:
        await state.clear()
        return
    data = await state.get_data()
    ticket_id = data.get("support_ticket_id")
    ticket = (
        await support_repo.get_ticket(session, ticket_id) if isinstance(ticket_id, int) else None
    )
    if ticket is None or ticket.status != "open":
        await state.clear()
        await message.answer(texts.SUPPORT_TICKET_MISSING)
        return
    if message.text and message.text.startswith("/"):
        await state.clear()
        return
    reply_to_message_id = data.get("support_reply_to_message_id")
    reply_parameters = (
        ReplyParameters(
            message_id=reply_to_message_id,
            allow_sending_without_reply=True,
        )
        if isinstance(reply_to_message_id, int) and reply_to_message_id > 0
        else None
    )
    try:
        await message.bot.copy_message(
            chat_id=ticket.user_id,
            from_chat_id=message.chat.id,
            message_id=message.message_id,
            reply_parameters=reply_parameters,
            reply_markup=keyboards.support_user_reply_kb(ticket.id),
        )
    except TelegramAPIError:
        await message.answer(texts.SUPPORT_REPLY_FAILED)
        return
    await support_repo.record_message(
        session,
        ticket.id,
        message.from_user.id,
        "admin_reply",
        source_message_id=message.message_id,
    )
    await session.commit()
    await _remove_support_prompt_markup(message, data)
    await state.clear()
    await message.answer(texts.SUPPORT_REPLY_SENT)
