from datetime import date, datetime

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from BOOKzMA.db.models import WeeklySummaryDelivery, User


async def get_or_create_delivery(
    session: AsyncSession, user_id: int, week_start: date
) -> tuple[str, WeeklySummaryDelivery | None]:
    """Insert delivery row if not exists. Returns (status, delivery).
    status: 'created' / 'exists' / 'unavailable'
    """
    # Check if user is unavailable for broadcasts
    user = await session.scalar(select(User).where(User.id == user_id))
    if user is None or user.broadcast_unavailable:
        return "unavailable", None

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
    # Row already exists, fetch it
    existing = await session.scalar(
        select(WeeklySummaryDelivery).where(
            WeeklySummaryDelivery.user_id == user_id,
            WeeklySummaryDelivery.week_start == week_start,
        )
    )
    return "exists", existing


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


async def mark_delivery_sent(
    session: AsyncSession, user_id: int, week_start: date, delivered_at: datetime
) -> bool:
    result = await session.execute(
        update(WeeklySummaryDelivery)
        .where(
            WeeklySummaryDelivery.user_id == user_id,
            WeeklySummaryDelivery.week_start == week_start,
        )
        .values(delivered_at=delivered_at, status="sent")
    )
    return result.rowcount > 0


async def increment_attempts(
    session: AsyncSession, user_id: int, week_start: date, next_attempt_at: datetime | None = None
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


async def get_pending_deliveries(
    session: AsyncSession, week_start: date, limit: int = 500
) -> list[WeeklySummaryDelivery]:
    result = await session.scalars(
        select(WeeklySummaryDelivery)
        .where(
            WeeklySummaryDelivery.week_start == week_start,
            WeeklySummaryDelivery.status.in_(["pending", "prompted", "failed"]),
        )
        .order_by(WeeklySummaryDelivery.attempts)
        .limit(limit)
    )
    return list(result)


async def get_user_opt_out(session: AsyncSession, user_id: int) -> bool:
    user = await session.scalar(select(User.weekly_summary_opt_out).where(User.id == user_id))
    return user or False


async def set_user_opt_out(session: AsyncSession, user_id: int, opt_out: bool) -> None:
    await session.execute(
        update(User).where(User.id == user_id).values(weekly_summary_opt_out=opt_out)
    )


async def get_eligible_users_for_week(
    session: AsyncSession, week_start: date
) -> list[int]:
    """Get user IDs eligible for weekly summary for a given week."""
    # This is a complex query - for now return empty, will be implemented in scheduler
    result = await session.execute(
        select(User.id).where(
            User.broadcast_unavailable.is_(False),
            User.weekly_summary_opt_out.is_(False),
        )
    )
    return list(result.scalars())


async def get_delivery_for_user_week(
    session: AsyncSession, user_id: int, week_start: date
) -> WeeklySummaryDelivery | None:
    return await session.scalar(
        select(WeeklySummaryDelivery).where(
            WeeklySummaryDelivery.user_id == user_id,
            WeeklySummaryDelivery.week_start == week_start,
        )
    )


async def count_prompted_this_week(session: AsyncSession, week_start: date) -> int:
    return (
        await session.scalar(
            select(func.count())
            .select_from(WeeklySummaryDelivery)
            .where(
                WeeklySummaryDelivery.week_start == week_start,
                WeeklySummaryDelivery.status.in_(["prompted", "sent"]),
            )
        )
        or 0
    )