import asyncio
import os
import random
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from zoneinfo import ZoneInfo

from BOOKzMA.db.models import InsightUsageDay, User, WeeklySummaryDelivery
from BOOKzMA.repositories import weekly_deliveries
from BOOKzMA.services import scheduler

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")

# شنبهٔ ۲۸ نوامبر ۲۰۲۶، ساعت ۰۹:۰۰ UTC؛ شنبهٔ ۱۲:۳۰ به وقت تهران (داخل پنجره).
FROZEN = datetime(2026, 11, 28, 9, 0, tzinfo=timezone.utc)
LAST_WEEK = date(2026, 11, 21)
KPI_DAY = FROZEN.date()


def _big_user_ids(count: int) -> list[int]:
    """شناسه‌های واقعی تلگرام که از حد integer پستگریز بیشترند و یکتا هستند."""
    base = 5_000_000_000_000_000_000 + random.randrange(1_000_000_000) * count
    return [base + i for i in range(count)]


class FrozenDateTime:
    def now(self, tz=None):
        return FROZEN if tz is None else FROZEN.astimezone(tz)


class FakeBot:
    def __init__(self):
        self.sent = []

    async def send_message(self, chat_id, text, reply_markup=None):
        self.sent.append((chat_id, text, reply_markup))
        return SimpleNamespace(message_id=1)


@pytest.mark.skipif(
    not TEST_DATABASE_URL,
    reason="TEST_DATABASE_URL must point to a disposable PostgreSQL database",
)
def test_delivery_row_is_idempotent_and_accepts_real_telegram_ids():
    async def run_test():
        engine = create_async_engine(TEST_DATABASE_URL)
        pool = async_sessionmaker(engine, expire_on_commit=False)
        user_id = _big_user_ids(1)[0]
        try:
            async with pool.begin() as session:
                session.add(User(id=user_id))

            async with pool() as session:
                status, created = await weekly_deliveries.get_or_create_delivery(
                    session, user_id, LAST_WEEK
                )
                await session.commit()
                assert status == "created"
                assert created is not None
                assert created.status == "pending"

                # سلکتور رکوردِ موجود را برمی‌گرداند تا ارسال تکراری نشود.
                status, existing = await weekly_deliveries.get_or_create_delivery(
                    session, user_id, LAST_WEEK
                )
                await session.commit()
                assert status == "exists"
                assert existing is not None
                assert existing.user_id == user_id

            async with pool() as session:
                row = await weekly_deliveries.get_delivery_for_user_week(
                    session, user_id, LAST_WEEK
                )
                assert row is not None
                assert row.week_start == LAST_WEEK
        finally:
            async with pool.begin() as session:
                await session.execute(delete(User).where(User.id == user_id))
            await engine.dispose()

    asyncio.run(run_test())


@pytest.mark.skipif(
    not TEST_DATABASE_URL,
    reason="TEST_DATABASE_URL must point to a disposable PostgreSQL database",
)
def test_delivery_lifecycle_records_prompted_attempts_and_last_error():
    async def run_test():
        engine = create_async_engine(TEST_DATABASE_URL)
        pool = async_sessionmaker(engine, expire_on_commit=False)
        user_id = _big_user_ids(1)[0]
        try:
            async with pool.begin() as session:
                session.add(User(id=user_id))
                await weekly_deliveries.get_or_create_delivery(session, user_id, LAST_WEEK)

            async with pool() as session:
                assert await weekly_deliveries.mark_delivery_prompted(
                    session, user_id, LAST_WEEK, FROZEN
                )
                await session.commit()

            async with pool() as session:
                await weekly_deliveries.increment_attempts(
                    session, user_id, LAST_WEEK, FROZEN + timedelta(hours=1)
                )
                await session.commit()

            async with pool() as session:
                await weekly_deliveries.mark_delivery_failed(
                    session, user_id, LAST_WEEK, "user_blocked"
                )
                await session.commit()

            async with pool() as session:
                row = await weekly_deliveries.get_delivery_for_user_week(
                    session, user_id, LAST_WEEK
                )
                assert row is not None
                assert row.status == "failed"
                assert row.last_error == "user_blocked"
                assert row.prompted_at == FROZEN
                assert row.attempts == 1
                assert row.next_attempt_at == FROZEN + timedelta(hours=1)
        finally:
            async with pool.begin() as session:
                await session.execute(delete(User).where(User.id == user_id))
            await engine.dispose()

    asyncio.run(run_test())


@pytest.mark.skipif(
    not TEST_DATABASE_URL,
    reason="TEST_DATABASE_URL must point to a disposable PostgreSQL database",
)
def test_delivery_rows_cascade_when_the_account_is_deleted():
    async def run_test():
        engine = create_async_engine(TEST_DATABASE_URL)
        pool = async_sessionmaker(engine, expire_on_commit=False)
        user_id = _big_user_ids(1)[0]
        try:
            async with pool.begin() as session:
                session.add(User(id=user_id))
                await weekly_deliveries.get_or_create_delivery(session, user_id, LAST_WEEK)

            async with pool.begin() as session:
                await session.execute(delete(User).where(User.id == user_id))

            async with pool() as session:
                row = await weekly_deliveries.get_delivery_for_user_week(
                    session, user_id, LAST_WEEK
                )
                assert row is None
        finally:
            await engine.dispose()

    asyncio.run(run_test())


@pytest.mark.skipif(
    not TEST_DATABASE_URL,
    reason="TEST_DATABASE_URL must point to a disposable PostgreSQL database",
)
def test_weekly_prompt_loop_skips_opted_out_unavailable_and_out_of_window_users(
    monkeypatch,
):
    async def run_test():
        engine = create_async_engine(TEST_DATABASE_URL)
        pool = async_sessionmaker(engine, expire_on_commit=False)
        eligible, opted_out, unavailable, other_zone = _big_user_ids(4)
        ids = [eligible, opted_out, unavailable, other_zone]
        bot = FakeBot()
        monkeypatch.setattr(scheduler, "datetime", FrozenDateTime())
        # local_now از ساعت واقعی استفاده می‌کند؛ آن را به لحظهٔ ثابت گره می‌زنیم
        # تا «شنبهٔ ۱۲:۳۰ به وقت تهران» واقعاً برقرار باشد.
        monkeypatch.setattr(
            scheduler,
            "local_now",
            lambda tz_name: FROZEN.astimezone(ZoneInfo(tz_name)),
        )
        try:
            async with pool.begin() as session:
                session.add_all(
                    [
                        User(id=eligible, timezone="Asia/Tehran"),
                        User(
                            id=opted_out,
                            timezone="Asia/Tehran",
                            weekly_summary_opt_out=True,
                        ),
                        User(id=unavailable, timezone="Asia/Tehran", broadcast_unavailable=True),
                        User(id=other_zone, timezone="Pacific/Niue"),
                    ]
                )

            await scheduler._send_weekly_prompts(bot, pool)

            sent_to = {chat_id for chat_id, _text, _kb in bot.sent}
            assert eligible in sent_to
            assert opted_out not in sent_to
            assert unavailable not in sent_to
            assert other_zone not in sent_to

            async with pool() as session:
                rows = {
                    row.user_id: row
                    for row in await session.scalars(
                        select(WeeklySummaryDelivery).where(
                            WeeklySummaryDelivery.user_id.in_(ids)
                        )
                    )
                }
                assert set(rows) == {eligible}
                assert rows[eligible].week_start == LAST_WEEK
                assert rows[eligible].status == "prompted"
                payload = bot.sent[[c for c, *_ in bot.sent].index(eligible)][2]
                assert payload.inline_keyboard[0][0].callback_data == (
                    f"insights:weekly:{LAST_WEEK.isoformat()}"
                )

            # KPI روزانه باید دقیقاً یک بار برای همین روز ثبت شده باشد.
            async with pool() as session:
                kpi = await session.scalar(
                    select(InsightUsageDay).where(
                        InsightUsageDay.day == KPI_DAY, InsightUsageDay.kind == "weekly"
                    )
                )
                assert kpi is not None
                assert kpi.prompts_sent >= 1
        finally:
            async with pool.begin() as session:
                await session.execute(delete(User).where(User.id.in_(ids)))
                await session.execute(
                    delete(InsightUsageDay).where(
                        InsightUsageDay.day == KPI_DAY, InsightUsageDay.kind == "weekly"
                    )
                )
            await engine.dispose()

    asyncio.run(run_test())


def test_local_window_helper_agrees_with_the_frozen_instant():
    """پیش‌نیاز تست بالا: زمان ثابت باید واقعاً داخل پنجرهٔ شنبهٔ تهران باشد."""
    assert scheduler.in_weekly_prompt_window_utc(FROZEN)
    assert scheduler.weekly_prompt_week_start(FROZEN) - timedelta(days=7) == LAST_WEEK
    local = FROZEN.astimezone(ZoneInfo("Asia/Tehran"))
    assert local.weekday() == 5
    assert local.hour in range(9, 15)
