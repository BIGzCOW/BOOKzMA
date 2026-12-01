from datetime import date, timedelta

from aiogram import F, Router
from aiogram.types import BufferedInputFile, CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from BOOKzMA import keyboards, texts
from BOOKzMA.handlers.common import show
from BOOKzMA.repositories import readings, streak_freezes, users
from BOOKzMA.services.calendar import week_start_saturday
from BOOKzMA.services.insights import generate_weekly_card_image
from BOOKzMA.services.streak import displayed_streak, longest_streak
from BOOKzMA.utils import local_today

router = Router()

# قدیمی‌تر از این بازه، دادهٔ قابل‌اتکا برای کارت نداریم.
MAX_WEEK_LOOKBACK_DAYS = 365


async def _get_user_and_data(callback: CallbackQuery, session: AsyncSession):
    tg = callback.from_user
    user = await users.get_or_create(session, tg.id, tg.username, tg.full_name)
    await session.commit()
    today = local_today(user.timezone)
    days = await readings.get_days(session, user.id)
    frozen_days = await streak_freezes.used_days(session, user.id)
    return user, today, days, frozen_days


def _menu_text(user, today, days, frozen_days, freeze_balance: int) -> str:
    return texts.insights_menu(
        displayed_streak=displayed_streak(
            days, today, frozen_days, user.comeback_bonus_days, user.comeback_base_day
        ),
        longest_streak=longest_streak(days, frozen_days),
        freeze_balance=freeze_balance,
    )


async def _send_card(
    callback: CallbackQuery,
    image_data: bytes,
    kb,
) -> None:
    await callback.answer()
    if not isinstance(callback.message, Message):
        return
    await callback.message.answer_photo(
        BufferedInputFile(image_data, filename="weekly_card.png"),
        caption=texts.insights_weekly_caption(),
        reply_markup=kb,
    )


def _parse_week_start(raw: str, today: date) -> date | None:
    """اعتبارسنجی callback دستی: شنبه، نه در آینده، نه قدیمی‌تر از یک سال."""
    try:
        parsed = date.fromisoformat(raw)
    except ValueError:
        return None
    if parsed != week_start_saturday(parsed):
        return None
    if parsed > week_start_saturday(today):
        return None
    if parsed < week_start_saturday(today) - timedelta(days=MAX_WEEK_LOOKBACK_DAYS):
        return None
    return parsed


@router.callback_query(F.data == "insights")
async def on_insights_menu(callback: CallbackQuery, session: AsyncSession) -> None:
    user, today, days, frozen_days = await _get_user_and_data(callback, session)
    freeze_balance = await streak_freezes.balance(session, user.id)
    await show(
        callback,
        _menu_text(user, today, days, frozen_days, freeze_balance),
        keyboards.insights_kb(user.weekly_summary_opt_out),
    )


@router.callback_query(F.data == "insights:weekly")
async def on_insights_weekly(callback: CallbackQuery, session: AsyncSession) -> None:
    user, today, days, frozen_days = await _get_user_and_data(callback, session)
    kb = keyboards.insights_kb(user.weekly_summary_opt_out)

    image_data, error = await generate_weekly_card_image(
        user.id, days, frozen_days, today, user.display_name or ""
    )
    if error:
        await callback.answer(error, show_alert=True)
        await show(callback, texts.insights_fallback_weekly(), kb)
        return

    await _send_card(callback, image_data, kb)


@router.callback_query(F.data == "insights:weekly:toggle")
async def on_insights_weekly_toggle(callback: CallbackQuery, session: AsyncSession) -> None:
    user, today, days, frozen_days = await _get_user_and_data(callback, session)

    user.weekly_summary_opt_out = not user.weekly_summary_opt_out
    await session.commit()

    await callback.answer(
        texts.weekly_summary_opt_out_confirm(user.weekly_summary_opt_out)
    )
    freeze_balance = await streak_freezes.balance(session, user.id)
    await show(
        callback,
        _menu_text(user, today, days, frozen_days, freeze_balance),
        keyboards.insights_kb(user.weekly_summary_opt_out),
    )


@router.callback_query(F.data.startswith("insights:weekly:"))
async def on_insights_weekly_manual(callback: CallbackQuery, session: AsyncSession) -> None:
    """درخواست کارت برای یک هفتهٔ مشخص: insights:weekly:YYYY-MM-DD (شنبه)."""
    user, today, days, frozen_days = await _get_user_and_data(callback, session)
    kb = keyboards.insights_kb(user.weekly_summary_opt_out)

    week_start = _parse_week_start(callback.data.split(":", 2)[2], today)
    if week_start is None:
        await callback.answer(texts.insights_invalid_week(), show_alert=True)
        return

    # هفتهٔ درخواستی نباید از امروز جلوتر باشد؛ برای هفتهٔ جاری «امروز» مبناست.
    week_end = week_start + timedelta(days=6)
    effective_today = min(week_end, today)

    image_data, error = await generate_weekly_card_image(
        user.id, days, frozen_days, effective_today, user.display_name or ""
    )
    if error:
        await callback.answer(error, show_alert=True)
        await show(callback, texts.insights_fallback_weekly(), kb)
        return

    await _send_card(callback, image_data, kb)


@router.callback_query(F.data == "insights:heatmap")
async def on_insights_heatmap(callback: CallbackQuery, session: AsyncSession) -> None:
    await callback.answer(texts.insights_heatmap_coming_soon(), show_alert=True)


@router.callback_query(F.data == "insights:wrapped")
async def on_insights_wrapped(callback: CallbackQuery, session: AsyncSession) -> None:
    await callback.answer(texts.insights_wrapped_coming_soon(), show_alert=True)


@router.message(F.text.in_({f"📊 {texts.INSIGHTS}", "📊 بینش مطالعه", "📊 بینش من"}))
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
    freeze_balance = await streak_freezes.balance(session, user.id)
    await session.commit()

    await message.answer(
        _menu_text(user, today, days, frozen_days, freeze_balance),
        reply_markup=keyboards.insights_kb(user.weekly_summary_opt_out),
    )
