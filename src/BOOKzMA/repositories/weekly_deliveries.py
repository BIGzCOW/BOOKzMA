from datetime import date, datetime

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from BOOKzMA.db.models import WeeklySummaryDelivery


async def get_or_create_delivery(
    session: AsyncSession, user_id: int, week_start: date
) -> tuple[str, WeeklySummaryDelivery | None]:
    """Insert the delivery row if it is missing. Returns (status, delivery).

    status: 'created' / 'exists'. Callers must already exclude users that are
    unavailable or opted out of the weekly summary.
    """
    stmt = (
        insert(WeeklySummaryDelivery)
        .values(user_id=user_id, week_start=week_start, status="pending")
        .on_conflict_do_nothing()
        .returning(WeeklySummaryDelivery)
    )
    result = await session.execute(stmt)
    delivery = result.first()
    if delivery:
        return "created", delivery[0]
    existing = await get_delivery_for_user_week(session, user_id, week_start)
    return "exists", existing


async def get_delivery_for_user_week(
    session: AsyncSession, user_id: int, week_start: date
) -> WeeklySummaryDelivery | None:
    return await session.scalar(
        select(WeeklySummaryDelivery).where(
            WeeklySummaryDelivery.user_id == user_id,
            WeeklySummaryDelivery.week_start == week_start,
        )
    )


async def mark_delivery_prompted(
    session: AsyncSession, user_id: int, week_start: date, prompted_at: datetime
) -> bool:
    result = await session.execute(
        update(WeeklySummaryDelivery)
        .where(
            WeeklySummaryDelivery.user_id == user_id,
            WeeklySummaryDelivery.week_start == week_start,
        )
        .values(prompted_at=prompted_at, status="prompted")
    )
    return result.rowcount > 0


async def increment_attempts(
    session: AsyncSession,
    user_id: int,
    week_start: date,
    next_attempt_at: datetime | None = None,
) -> None:
    values = {"attempts": WeeklySummaryDelivery.attempts + 1}
    if next_attempt_at:
        values["next_attempt_at"] = next_attempt_at
    await session.execute(
        update(WeeklySummaryDelivery)
        .where(
            WeeklySummaryDelivery.user_id == user_id,
            WeeklySummaryDelivery.week_start == week_start,
        )
        .values(**values)
    )


async def mark_delivery_failed(
    session: AsyncSession, user_id: int, week_start: date, error: str
) -> None:
    await session.execute(
        update(WeeklySummaryDelivery)
        .where(
            WeeklySummaryDelivery.user_id == user_id,
            WeeklySummaryDelivery.week_start == week_start,
        )
        .values(status="failed", last_error=error)
    )
