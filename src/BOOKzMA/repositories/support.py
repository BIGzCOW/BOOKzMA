from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from BOOKzMA.db.models import SupportBlock, SupportEvent, SupportTicket, User


async def create_ticket(
    session: AsyncSession, user_id: int, category: str | None = None
) -> SupportTicket:
    ticket = SupportTicket(user_id=user_id, category=category)
    session.add(ticket)
    await session.flush()
    return ticket


async def get_ticket(session: AsyncSession, ticket_id: int) -> SupportTicket | None:
    return await session.get(SupportTicket, ticket_id)


async def record_message(
    session: AsyncSession,
    ticket_id: int,
    actor_id: int,
    kind: str,
    source_message_id: int | None = None,
) -> None:
    session.add(
        SupportEvent(
            ticket_id=ticket_id,
            actor_id=actor_id,
            kind=kind,
            source_message_id=source_message_id,
        )
    )
    await session.execute(
        select(SupportTicket.id).where(SupportTicket.id == ticket_id).with_for_update()
    )
    ticket = await session.get(SupportTicket, ticket_id)
    if ticket is not None:
        ticket.updated_at = datetime.now(timezone.utc)
    await session.flush()


async def list_ticket_messages(
    session: AsyncSession, ticket_id: int, *, offset: int = 0, limit: int = 5
) -> tuple[list[SupportEvent], int]:
    filters = (
        SupportEvent.ticket_id == ticket_id,
        SupportEvent.source_message_id.is_not(None),
    )
    total = await session.scalar(
        select(func.count()).select_from(SupportEvent).where(*filters)
    )
    events = list(
        await session.scalars(
            select(SupportEvent)
            .where(*filters)
            .order_by(SupportEvent.id.asc())
            .offset(max(offset, 0))
            .limit(min(max(limit, 1), 20))
        )
    )
    return events, total or 0


async def first_user_message_id(session: AsyncSession, ticket_id: int) -> int | None:
    return await session.scalar(
        select(SupportEvent.source_message_id)
        .where(
            SupportEvent.ticket_id == ticket_id,
            SupportEvent.kind == "user_message",
            SupportEvent.source_message_id.is_not(None),
        )
        .order_by(SupportEvent.id.asc())
        .limit(1)
    )


async def close_ticket(
    session: AsyncSession, ticket_id: int, actor_id: int
) -> SupportTicket | None:
    ticket = await session.get(SupportTicket, ticket_id)
    if ticket is None:
        return None
    if ticket.status != "open":
        return ticket
    ticket.status = "closed"
    ticket.closed_at = datetime.now(timezone.utc)
    await record_message(session, ticket_id, actor_id, "status_change")
    await session.flush()
    return ticket


async def reopen_ticket(
    session: AsyncSession, ticket_id: int, actor_id: int
) -> SupportTicket | None:
    ticket = await session.get(SupportTicket, ticket_id)
    if ticket is None:
        return None
    if ticket.status == "open":
        return ticket
    ticket.status = "open"
    ticket.closed_at = None
    await record_message(session, ticket_id, actor_id, "status_change")
    await session.flush()
    return ticket


async def list_tickets(
    session: AsyncSession,
    status_filter: str | None = None,
    *,
    offset: int = 0,
    limit: int = 8,
) -> list[SupportTicket]:
    query = select(SupportTicket).order_by(
        SupportTicket.updated_at.desc(), SupportTicket.id.desc()
    )
    if status_filter is not None:
        query = query.where(SupportTicket.status == status_filter)
    query = query.offset(max(offset, 0)).limit(min(max(limit, 1), 50))
    return list(await session.scalars(query))


async def ticket_status_counts(session: AsyncSession) -> dict[str, int]:
    result = await session.execute(
        select(SupportTicket.status, func.count()).group_by(SupportTicket.status)
    )
    counts = {"open": 0, "resolved": 0, "closed": 0}
    counts.update({status: count for status, count in result.all()})
    return counts


async def auto_close_stale_tickets(
    session: AsyncSession, days: int = 7, system_actor_id: int = 0
) -> list[tuple[int, int, str | None]]:
    """Close open tickets with no admin reply in the last ``days`` days.

    Returns ``(ticket_id, user_id, category)`` tuples for notifications after commit.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    stale = await session.scalars(
        select(SupportTicket.id)
        .where(SupportTicket.status == "open")
        .where(SupportTicket.updated_at < cutoff)
        .order_by(SupportTicket.id)
    )
    ticket_ids = list(stale)
    resolved: list[tuple[int, int, str | None]] = []
    for ticket_id in ticket_ids:
        ticket = await session.get(SupportTicket, ticket_id)
        if ticket is not None and ticket.status == "open":
            ticket.status = "resolved"
            ticket.closed_at = datetime.now(timezone.utc)
            await record_message(session, ticket_id, system_actor_id, "status_change")
            resolved.append((ticket.id, ticket.user_id, ticket.category))
    await session.flush()
    return resolved


async def is_blocked(session: AsyncSession, user_id: int) -> bool:
    return (
        await session.scalar(select(SupportBlock.user_id).where(SupportBlock.user_id == user_id))
        is not None
    )


async def toggle_block(session: AsyncSession, user_id: int, admin_id: int) -> bool:
    await session.execute(select(User.id).where(User.id == user_id).with_for_update())
    blocked = await is_blocked(session, user_id)
    if blocked:
        await session.execute(delete(SupportBlock).where(SupportBlock.user_id == user_id))
        return False
    session.add(SupportBlock(user_id=user_id, admin_id=admin_id))
    await session.flush()
    return True
