import asyncio
import logging
from datetime import datetime, timedelta, timezone

from aiogram import Bot
from aiogram.exceptions import (
    TelegramAPIError,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramRetryAfter,
    TelegramServerError,
)
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from BOOKzMA import keyboards, texts
from BOOKzMA.repositories import readings, streak_freezes, weekly_deliveries
from BOOKzMA.repositories import reminders as reminders_repo
from BOOKzMA.services.calendar import week_start_saturday
from BOOKzMA.services.reminder_cleanup import process_pending, request_cleanup
from BOOKzMA.services.streak import displayed_streak
from BOOKzMA.utils import local_now

log = logging.getLogger(__name__)

CHECK_EVERY = 30
# یادآوری که بیشتر از این دیر شده (مثلاً ربات خاموش بوده) دیگه فرستاده نمی‌شه
MAX_LATE = timedelta(minutes=10)
MAX_ATTEMPTS_PER_DAY = 3

# Weekly delivery settings
WEEKLY_PROMPT_HOUR = 9  # 9 AM local time
WEEKLY_MAX_LATE = timedelta(hours=6)  # prompt within 6 hours of window
MAX_DELIVERY_ATTEMPTS = 3

# Pre-compute the hour threshold for the prompt window
WEEKLY_WINDOW_END_HOUR = WEEKLY_PROMPT_HOUR + int(WEEKLY_MAX_LATE.total_seconds() / 3600)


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
    async with session_pool() as session:
        # Get all eligible users (not opted out, not broadcast_unavailable)
        from BOOKzMA.db.models import User
        from sqlalchemy import select

        # We need to check per-user timezone, so we'll iterate over all users
        # For efficiency, we'll check if today is Saturday in UTC as a rough filter
        # but the actual check is per-user
        users_result = await session.execute(
            select(User).where(
                User.broadcast_unavailable.is_(False),
                User.weekly_summary_opt_out.is_(False),
            )
        )
        users = users_result.scalars().all()

        for user in users:
            try:
                await _process_user_weekly_prompt(bot, session, user)
            except Exception:
                log.exception("failed to process weekly prompt for user %s", user.id)
        await session.commit()


async def _process_user_weekly_prompt(
    bot: Bot, session: AsyncSession, user
) -> None:
    tz_now = local_now(user.timezone)
    today = tz_now.date()

    # Only run on Saturday (week just ended)
    if today.weekday() != 5:  # Saturday = 5 in Python (Mon=0)
        return

    week_start = week_start_saturday(today)
    # Ensure we're in the prompt window (9 AM to 3 PM)
    if tz_now.hour < WEEKLY_PROMPT_HOUR or tz_now.hour >= WEEKLY_WINDOW_END_HOUR:
        return

    # Check if delivery already exists for this week
    existing = await weekly_deliveries.get_delivery_for_user_week(session, user.id, week_start)
    if existing and existing.status in ("prompted", "sent"):
        return

    # Insert delivery row (idempotent)
    status, delivery = await weekly_deliveries.get_or_create_delivery(session, user.id, week_start)
    if status == "unavailable":
        return
    if status == "exists" and delivery and delivery.status in ("prompted", "sent"):
        return

    # Send prompt
    text = texts.weekly_summary_prompt()
    try:
        await bot.send_message(
            user.id,
            text,
            reply_markup=keyboards.weekly_prompt_kb(week_start.isoformat()),
        )
    except TelegramForbiddenError:
        log.info("user %s blocked the bot during weekly prompt", user.id)
        await weekly_deliveries.mark_delivery_failed(session, user.id, week_start, "user_blocked")
        return
    except TelegramRetryAfter as e:
        log.warning(
            "rate limited on weekly prompt for user %s, retry after %s s",
            user.id,
            e.retry_after,
        )
        next_attempt = datetime.now(timezone.utc) + timedelta(seconds=e.retry_after)
        await weekly_deliveries.increment_attempts(session, user.id, week_start, next_attempt)
        return
    except (TelegramNetworkError, TelegramServerError):
        log.exception("temporary Telegram failure for user %s weekly prompt", user.id)
        return
    except TelegramAPIError:
        log.exception("could not send weekly prompt to %s", user.id)
        await weekly_deliveries.mark_delivery_failed(session, user.id, week_start, "api_error")
        return

    # Mark as prompted
    await weekly_deliveries.mark_delivery_prompted(
        session, user.id, week_start, datetime.now(timezone.utc)
    )
    # Track prompt KPI
    from BOOKzMA.repositories.analytics import upsert_insight_usage
    await upsert_insight_usage(session, today, "weekly", prompts_sent=1)
