from aiogram import Bot, F, Router
from aiogram.types import CallbackQuery, Message
from aiogram.fsm.context import FSMContext
from sqlalchemy.ext.asyncio import AsyncSession

from BOOKzMA import texts
from BOOKzMA.handlers.common import offer_buddy_nudge, render_home
from BOOKzMA.repositories import users
from BOOKzMA.services.reading_registration import register_reading
from BOOKzMA.services.reminder_cleanup import request_cleanup
from BOOKzMA.utils import local_today

router = Router()


@router.callback_query(F.data == "read")
async def on_read(callback: CallbackQuery, session: AsyncSession, bot: Bot) -> None:
    tg = callback.from_user
    user = await users.get_or_create(session, tg.id, tg.username, tg.full_name)
    today = local_today(user.timezone)
    registration = await register_reading(session, user, today)
    await session.commit()
    await request_cleanup(
        bot,
        session,
        user.id,
        "reading",
        today,
        keep_message_id=(
            callback.message.message_id if isinstance(callback.message, Message) else None
        ),
    )

    toast = texts.read_toast(
        registration.streak,
        registration.created,
        freeze_used=(
            registration.freeze_change is not None
            and registration.freeze_change.used_day is not None
        ),
        freeze_earned=(
            registration.freeze_change is not None and registration.freeze_change.earned
        ),
        freeze_balance=registration.freeze_balance,
        comeback=texts.comeback_line(registration.comeback_change, registration.streak),
        badges=list(registration.badges),
    )
    await callback.answer(toast)
    await render_home(callback, session, tg)
    if registration.created:
        await offer_buddy_nudge(
            callback.message if isinstance(callback.message, Message) else None,
            session,
            user,
        )


@router.message(F.text.in_({f"📖 {texts.LOG_READING}", "📖 ثبت مطالعه", "📖 امروز خوندم"}))
async def on_menu_read(
    message: Message,
    session: AsyncSession,
    bot: Bot,
    state: FSMContext,
) -> None:
    await state.clear()
    if message.from_user is None:
        return
    tg = message.from_user
    user = await users.get_or_create(session, tg.id, tg.username, tg.full_name)
    today = local_today(user.timezone)
    registration = await register_reading(session, user, today)
    await session.commit()
    await request_cleanup(
        bot,
        session,
        user.id,
        "reading",
        today,
        keep_message_id=None,
    )

    toast = texts.read_toast(
        registration.streak,
        registration.created,
        freeze_used=(
            registration.freeze_change is not None
            and registration.freeze_change.used_day is not None
        ),
        freeze_earned=(
            registration.freeze_change is not None
            and registration.freeze_change.earned
        ),
        freeze_balance=registration.freeze_balance,
        comeback=texts.comeback_line(registration.comeback_change, registration.streak),
        badges=list(registration.badges),
    )
    await message.answer(toast)
    await render_home(message, session, tg)
    if registration.created:
        await offer_buddy_nudge(message, session, user)
