import asyncio
import logging
from datetime import date, datetime, timedelta, timezone

from aiogram import Bot
from aiogram.exceptions import (
    TelegramAPIError,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramRetryAfter,
    TelegramServerError,
)
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from BOOKzMA import keyboards, texts
from BOOKzMA.db.models import User, WeeklySummaryDelivery
from BOOKzMA.repositories import readings, streak_freezes, weekly_deliveries
from BOOKzMA.repositories import reminders as reminders_repo
from BOOKzMA.repositories import support as support_repo
from BOOKzMA.services.reminder_cleanup import process_pending, request_cleanup
from BOOKzMA.services.streak import displayed_streak
from BOOKzMA.utils import fa, local_now

log = logging.getLogger(__name__)

CHECK_EVERY = 30
# یادآوری که بیشتر از این دیر شده (مثلاً ربات خاموش بوده) دیگه فرستاده نمی‌شه
MAX_LATE = timedelta(minutes=10)
MAX_ATTEMPTS_PER_DAY = 3

# Weekly delivery settings
WEEKLY_PROMPT_HOUR = 9  # 9 AM local time
WEEKLY_MAX_LATE = timedelta(hours=6)  # prompt within 6 hours of window
MAX_DELIVERY_ATTEMPTS = 3

# تیکت‌های بدون فعالیت بیش از این روز به حالت resolved تبدیل می‌شوند
AUTO_CLOSE_DAYS = 7

# Pre-compute the hour threshold for the prompt window
WEEKLY_WINDOW_END_HOUR = WEEKLY_PROMPT_HOUR + int(WEEKLY_MAX_LATE.total_seconds() / 3600)

# پنجرهٔ ارسال به وقت UTC: شنبهٔ ۹ تا ۱۵ به وقت هر منطقه‌ای بین UTC-12 و UTC+14
# بین جمعهٔ ۱۹:۰۰ و شنبه/یکشنبهٔ ۰۳:۰۰ UTC می‌افتد. بیرون از این بازه هیچ
# کاربری داخل پنجرهٔ محلی‌اش نیست و حلقه بدون کوئری رد می‌شود.
_WEEKLY_WINDOW_START_MINUTES = 4 * 24 * 60 + 19 * 60  # Friday 19:00 UTC
_WEEKLY_WINDOW_END_MINUTES = 6 * 24 * 60 + 3 * 60  # Sunday 03:00 UTC


def in_weekly_prompt_window_utc(now: datetime) -> bool:
    """آیا الان ممکن است منطقه‌زمانی‌ای داخل پنجرهٔ شنبهٔ محلی‌اش باشد؟"""
    minutes = now.weekday() * 24 * 60 + now.hour * 60 + now.minute
    return _WEEKLY_WINDOW_START_MINUTES <= minutes < _WEEKLY_WINDOW_END_MINUTES


def weekly_prompt_week_start(now: datetime) -> date:
    """شنبهٔ محلی که در لحظهٔ ``now`` پنجرهٔ ارسال در آن باز است.

    داخل پنجره، هر کاربری که به وقت خودش شنبهٔ ۹ تا ۱۵ باشد دقیقاً همین روزِ
    تقویمی را دارد، پس این تاریخ برای همه یکسان است. نباید آن را از «شنبهٔ
    هفتهٔ جاریِ تاریخ UTC» حساب کرد:
      * جمعهٔ UTC (۱۹:۰۰ تا ۲۴:۰۰) برای منطقه‌های UTC+10 تا +14 رخ می‌دهد و
        شنبهٔ محلی همان لحظه «فردا» است؛
      * شنبهٔ UTC ⇒ همان روز؛
      * یکشنبهٔ UTC (فقط ۰۰:۰۰ تا ۰۳:۰۰) ⇒ شنبهٔ محلی «دیروز» است.
    """
    day = now.date()
    weekday = now.weekday()
    if weekday == 4:  # جمعه
        return day + timedelta(days=1)
    if weekday == 6:  # یکشنبه
        return day - timedelta(days=1)
    return day


async def reminder_loop(bot: Bot, session_pool: async_sessionmaker[AsyncSession]) -> None:
    log.info("reminder loop started")
    while True:
        try:
            await send_due(bot, session_pool)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("reminder loop failed")
        await asyncio.sleep(CHECK_EVERY)


async def send_due(bot: Bot, session_pool: async_sessionmaker[AsyncSession]) -> None:
    async with session_pool() as session:
        await process_pending(bot, session)
        rows = await reminders_repo.list_all_with_users(session)
        blocked: set[int] = set()

        for reminder, user in rows:
            if user.id in blocked:
                continue
            now = local_now(user.timezone)
            today = now.date()
            if reminder.last_sent_on == today:
                continue
            if reminder.attempt_date != today:
                reminder.attempt_date = today
                reminder.attempt_count = 0
                reminder.retry_after_until = None
            if reminder.attempt_count >= MAX_ATTEMPTS_PER_DAY:
                continue
            if reminder.retry_after_until is not None and reminder.retry_after_until > now:
                continue
            due = datetime.combine(today, reminder.remind_at, tzinfo=now.tzinfo)
            late = now - due
            if late < timedelta(0) or late > MAX_LATE:
                continue

            # کسی که امروز خونده یادآوری نمی‌گیره
            if await readings.has_read(session, user.id, today):
                reminder.last_sent_on = today
                await session.commit()
                continue

            days = await readings.get_days(session, user.id)
            frozen_days = await streak_freezes.used_days(session, user.id)
            text = texts.reminder_push(
                displayed_streak(
                    days, today, frozen_days, user.comeback_bonus_days, user.comeback_base_day
                )
            )
            reminder.attempt_count += 1
            await session.commit()
            try:
                sent_message = await bot.send_message(
                    user.id, text, reply_markup=keyboards.reminder_push_kb()
                )
            except TelegramForbiddenError:
                blocked.add(user.id)
                await reminders_repo.delete_all_for_user(session, user.id)
                log.info("user %s blocked the bot, reminders removed", user.id)
            except TelegramRetryAfter as e:
                log.warning("rate limited, retrying after %s s", e.retry_after)
                reminder.retry_after_until = datetime.now(timezone.utc) + timedelta(
                    seconds=e.retry_after
                )
                await session.commit()
                await asyncio.sleep(e.retry_after)
                continue
            except (TelegramNetworkError, TelegramServerError):
                log.exception("temporary Telegram failure for user %s; will retry", user.id)
                await session.commit()
                continue
            except TelegramAPIError:
                log.exception("could not send reminder to %s", user.id)
                reminder.attempt_count = MAX_ATTEMPTS_PER_DAY
                await session.commit()
                continue
            reminder.last_sent_on = today
            reminder.retry_after_until = None
            await reminders_repo.record_message(
                session, user.id, "reading", reminder.id, today, sent_message.message_id
            )
            await session.commit()
            if await readings.has_read(session, user.id, today):
                await request_cleanup(bot, session, user.id, "reading", today)
            await asyncio.sleep(0.05)


async def weekly_summary_loop(bot: Bot, session_pool: async_sessionmaker[AsyncSession]) -> None:
    """Send weekly summary prompts every Saturday after the week ends."""
    log.info("weekly summary loop started")
    while True:
        try:
            await _send_weekly_prompts(bot, session_pool)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("weekly summary loop failed")
        await asyncio.sleep(CHECK_EVERY)


async def _send_weekly_prompts(bot: Bot, session_pool: async_sessionmaker[AsyncSession]) -> None:
    now_utc = datetime.now(timezone.utc)
    if not in_weekly_prompt_window_utc(now_utc):
        return

    # همهٔ کاربرانی که بررسی محلی را رد می‌کنند داخل همان شنبهٔ محلی‌اند، پس
    # «هفتهٔ گذشته» برای همه یک تاریخ مشترک است و فقط یک کوئری لازم است.
    last_week_start = weekly_prompt_week_start(now_utc) - timedelta(days=7)

    async with session_pool() as session:
        users = list(
            (
                await session.execute(
                    select(User.id, User.timezone).where(
                        User.broadcast_unavailable.is_(False),
                        User.weekly_summary_opt_out.is_(False),
                    )
                )
            ).all()
        )
        deliveries = {
            delivery.user_id: delivery
            for delivery in await session.scalars(
                select(WeeklySummaryDelivery).where(
                    WeeklySummaryDelivery.week_start == last_week_start
                )
            )
        }

        for user_id, timezone_name in users:
            try:
                await _process_user_weekly_prompt(
                    bot,
                    session,
                    user_id,
                    timezone_name,
                    last_week_start,
                    deliveries.get(user_id),
                    now_utc,
                )
            except Exception:
                log.exception("failed to process weekly prompt for user %s", user_id)
                await session.rollback()
            else:
                # ثبت به‌ازای هر کاربر تا پیامِ فرستاده‌شده همیشه همراه DB باشد
                # و پس از ری‌استارت دوباره ارسال نشود.
                await session.commit()


async def _process_user_weekly_prompt(
    bot: Bot,
    session: AsyncSession,
    user_id: int,
    timezone_name: str,
    last_week_start: date,
    delivery: WeeklySummaryDelivery | None,
    now_utc: datetime,
) -> None:
    tz_now = local_now(timezone_name)

    # فقط شنبه، در پنجرهٔ ۹ صبح تا ۳ بعدازظهر وقت محلی
    if tz_now.weekday() != 5:
        return
    if tz_now.hour < WEEKLY_PROMPT_HOUR or tz_now.hour >= WEEKLY_WINDOW_END_HOUR:
        return

    if delivery is not None:
        if delivery.status in ("prompted", "sent", "failed"):
            return
        if delivery.next_attempt_at is not None and delivery.next_attempt_at > now_utc:
            return
        if delivery.attempts >= MAX_DELIVERY_ATTEMPTS:
            await weekly_deliveries.mark_delivery_failed(
                session, user_id, last_week_start, "max_attempts"
            )
            return
    else:
        status, created = await weekly_deliveries.get_or_create_delivery(
            session, user_id, last_week_start
        )
        if status == "exists" and created is not None and created.status != "pending":
            return

    # هفته‌ای که دیروز (جمعه) تمام شد، نه هفتهٔ تازه‌شروع‌شدهٔ امروز.
    text = texts.weekly_summary_prompt()
    try:
        await bot.send_message(
            user_id,
            text,
            reply_markup=keyboards.weekly_prompt_kb(last_week_start.isoformat()),
        )
    except TelegramForbiddenError:
        log.info("user %s blocked the bot during weekly prompt", user_id)
        await weekly_deliveries.mark_delivery_failed(
            session, user_id, last_week_start, "user_blocked"
        )
        return
    except TelegramRetryAfter as e:
        log.warning(
            "rate limited on weekly prompt for user %s, retry after %s s",
            user_id,
            e.retry_after,
        )
        next_attempt = now_utc + timedelta(seconds=e.retry_after)
        await weekly_deliveries.increment_attempts(
            session, user_id, last_week_start, next_attempt
        )
        return
    except (TelegramNetworkError, TelegramServerError):
        log.exception("temporary Telegram failure for user %s weekly prompt", user_id)
        await weekly_deliveries.increment_attempts(session, user_id, last_week_start)
        return
    except TelegramAPIError:
        log.exception("could not send weekly prompt to %s", user_id)
        await weekly_deliveries.mark_delivery_failed(
            session, user_id, last_week_start, "api_error"
        )
        return

    await weekly_deliveries.mark_delivery_prompted(
        session, user_id, last_week_start, now_utc
    )
    # KPI روزانه بر مبنای تاریخ UTC، هماهنگ با آنالیتیکس ادمین (D-08)
    from BOOKzMA.repositories.analytics import upsert_insight_usage

    await upsert_insight_usage(session, now_utc.date(), "weekly", prompts_sent=1)


async def auto_close_stale_tickets_once(
    bot: Bot, session_pool: async_sessionmaker[AsyncSession]
) -> int:
    async with session_pool() as session:
        resolved = await support_repo.auto_close_stale_tickets(
            session, days=AUTO_CLOSE_DAYS
        )
        await session.commit()
    for ticket_id, user_id, category in resolved:
        try:
            await bot.send_message(
                chat_id=user_id,
                text=texts.SUPPORT_TICKET_RESOLVED_NOTICE.format(
                    ticket_id=fa(ticket_id),
                    category=texts.SUPPORT_CATEGORIES.get(
                        category or "", "بدون دسته‌بندی"
                    ),
                ),
                reply_markup=keyboards.support_user_reply_kb(ticket_id, status="resolved"),
            )
        except TelegramAPIError:
            log.warning("could not notify owner about resolved support ticket %s", ticket_id)
    return len(resolved)


async def auto_close_loop(
    bot: Bot, session_pool: async_sessionmaker[AsyncSession]
) -> None:
    """Resolve open tickets with no activity for AUTO_CLOSE_DAYS."""
    log.info("auto-close loop started")
    while True:
        try:
            resolved_count = await auto_close_stale_tickets_once(bot, session_pool)
            if resolved_count:
                log.info("auto-closed %d stale tickets to resolved", resolved_count)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("auto-close loop failed")
        await asyncio.sleep(CHECK_EVERY)
