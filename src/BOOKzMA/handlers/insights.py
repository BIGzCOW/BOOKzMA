from aiogram import F, Router
from aiogram.types import BufferedInputFile, CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from BOOKzMA import keyboards, texts
from BOOKzMA.handlers.common import show
from BOOKzMA.repositories import readings, streak_freezes, users
from BOOKzMA.services.insights import generate_weekly_card_image
from BOOKzMA.services.streak import displayed_streak, longest_streak
from BOOKzMA.utils import local_today

router = Router()


async def _get_user_and_data(callback: CallbackQuery, session: AsyncSession):
    tg = callback.from_user
    user = await users.get_or_create(session, tg.id, tg.username, tg.full_name)
    await session.commit()
    today = local_today(user.timezone)
    days = await readings.get_days(session, user.id)
    frozen_days = await streak_freezes.used_days(session, user.id)
    return user, today, days, frozen_days


@router.callback_query(F.data == "insights")
async def on_insights_menu(callback: CallbackQuery, session: AsyncSession) -> None:
    user, today, days, frozen_days = await _get_user_and_data(callback, session)

    text = texts.insights_menu(
        displayed_streak=displayed_streak(
            days, today, frozen_days, user.comeback_bonus_days, user.comeback_base_day
        ),
        longest_streak=longest_streak(days, frozen_days),
        freeze_balance=await streak_freezes.balance(session, user.id),
    )
    await callback.answer()
    await show(callback, text, keyboards.insights_kb(user.weekly_summary_opt_out))


@router.callback_query(F.data == "insights:weekly")
async def on_insights_weekly(callback: CallbackQuery, session: AsyncSession) -> None:
    user, today, days, frozen_days = await _get_user_and_data(callback, session)

    image_data, error = await generate_weekly_card_image(
        user.id,
        days,
        frozen_days,
        today,
        user.display_name or "",
        session,
    )

    if error:
        await callback.answer(error, show_alert=True)
        text = texts.insights_fallback_weekly()
        await show(callback, text, keyboards.insights_kb(user.weekly_summary_opt_out))
        return

    await callback.answer()
    photo = BufferedInputFile(image_data, filename="weekly_card.png")
    if isinstance(callback.message, Message):
        await callback.message.answer_photo(
            photo,
            caption=texts.insights_weekly_caption(),
            reply_markup=keyboards.insights_kb(user.weekly_summary_opt_out),
        )
    else:
        await callback.message.answer_photo(
            photo,
            caption=texts.insights_weekly_caption(),
            reply_markup=keyboards.insights_kb(user.weekly_summary_opt_out),
        )


@router.callback_query(F.data == "insights:weekly:toggle")
async def on_insights_weekly_toggle(callback: CallbackQuery, session: AsyncSession) -> None:
    user, today, days, frozen_days = await _get_user_and_data(callback, session)

    # Toggle the opt-out setting
    user.weekly_summary_opt_out = not user.weekly_summary_opt_out
    await session.commit()

    await callback.answer(texts.weekly_summary_opt_out_confirm(user.weekly_summary_opt_out))
    await show(
        callback,
        texts.insights_menu(
            displayed_streak=displayed_streak(
                days, today, frozen_days, user.comeback_bonus_days, user.comeback_base_day
            ),
            longest_streak=longest_streak(days, frozen_days),
            freeze_balance=await streak_freezes.balance(session, user.id),
        ),
        keyboards.insights_kb(user.weekly_summary_opt_out),
    )


@router.callback_query(F.data.startswith("insights:weekly:"))
async def on_insights_weekly_manual(callback: CallbackQuery, session: AsyncSession) -> None:
    # Handle manual week delivery: insights:weekly:YYYY-MM-DD
    user, today, days, frozen_days = await _get_user_and_data(callback, session)

    week_start_str = callback.data.split(":", 2)[2]
    try:
        from datetime import date
        date.fromisoformat(week_start_str)
    except ValueError:
        await callback.answer("تاریخ نامعتبر", show_alert=True)
        return

    # Generate card for that specific week
    # We need to get the days for that specific week
    # For now, just generate current week's card (fallback)
    image_data, error = await generate_weekly_card_image(
        user.id,
        days,
        frozen_days,
        today,
        user.display_name or "",
        session,
    )

    if error:
        await callback.answer(error, show_alert=True)
        text = texts.insights_fallback_weekly()
        await show(callback, text, keyboards.insights_kb(user.weekly_summary_opt_out))
        return

    await callback.answer()
    photo = BufferedInputFile(image_data, filename="weekly_card.png")
    if isinstance(callback.message, Message):
        await callback.message.answer_photo(
            photo,
            caption=f"{texts.insights_weekly_caption()} (هفته {week_start_str})",
            reply_markup=keyboards.insights_kb(user.weekly_summary_opt_out),
        )
    else:
        await callback.message.answer_photo(
            photo,
            caption=f"{texts.insights_weekly_caption()} (هفته {week_start_str})",
            reply_markup=keyboards.insights_kb(user.weekly_summary_opt_out),
        )


@router.callback_query(F.data == "insights:heatmap")
async def on_insights_heatmap(callback: CallbackQuery, session: AsyncSession) -> None:
    await callback.answer(texts.insights_heatmap_coming_soon(), show_alert=True)


@router.callback_query(F.data == "insights:wrapped")
async def on_insights_wrapped(callback: CallbackQuery, session: AsyncSession) -> None:
    await callback.answer(texts.insights_wrapped_coming_soon(), show_alert=True)


@router.message(F.text == "📊 بینش مطالعه")
async def on_menu_insights(message: Message, session: AsyncSession) -> None:
    if message.from_user is None:
        return
    user = await users.get_or_create(
        session,
        message.from_user.id,
        message.from_user.username,
        message.from_user.full_name,
    )
    today = local_today(user.timezone)
    days = await readings.get_days(session, user.id)
    frozen_days = await streak_freezes.used_days(session, user.id)
    await session.commit()

    text = texts.insights_menu(
        displayed_streak=displayed_streak(
            days, today, frozen_days, user.comeback_bonus_days, user.comeback_base_day
        ),
        longest_streak=longest_streak(days, frozen_days),
        freeze_balance=await streak_freezes.balance(session, user.id),
    )
    await message.answer(text, reply_markup=keyboards.insights_kb(user.weekly_summary_opt_out))