"""SQL for the group librarian (GL-01). Handlers commit their own writes."""

from datetime import date, datetime, timedelta, timezone

from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from BOOKzMA.db.models import (
    BookCatalogEntry,
    LibrarianGroup,
    LibrarianGroupAdmin,
    LibrarianGroupTopic,
    LibrarianPopularBook,
    LibrarianSearchSession,
    LibrarianUsageDay,
    LibrarianUsageUser,
)

SESSION_TTL = timedelta(minutes=30)
_ALLOWED_SETTING_FIELDS = {
    "enabled",
    "detection_mode",
    "topic_mode",
    "rate_profile",
    "results_format",
}
_USAGE_FIELDS = {
    "searches",
    "searches_with_results",
    "empty_searches",
    "errors",
    "result_pages",
    "book_selections",
    "blocked_requests",
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


async def get_group(session: AsyncSession, chat_id: int) -> LibrarianGroup | None:
    return await session.get(LibrarianGroup, chat_id)


async def upsert_group_on_join(
    session: AsyncSession,
    *,
    chat_id: int,
    chat_type: str,
    title: str | None = None,
    is_forum: bool = False,
    bot_role: str | None = None,
) -> LibrarianGroup:
    """Register/refresh a group the bot is present in; never flips ``enabled``."""
    now = _now()
    statement = insert(LibrarianGroup).values(
        chat_id=chat_id,
        chat_type=chat_type,
        title=title,
        is_forum=is_forum,
        lifecycle_status="present",
        bot_role=bot_role,
        last_seen_at=now,
    )
    await session.execute(
        statement.on_conflict_do_update(
            index_elements=[LibrarianGroup.chat_id],
            set_={
                "chat_type": statement.excluded.chat_type,
                "title": func.coalesce(statement.excluded.title, LibrarianGroup.title),
                "is_forum": statement.excluded.is_forum,
                "lifecycle_status": "present",
                "bot_role": func.coalesce(
                    statement.excluded.bot_role, LibrarianGroup.bot_role
                ),
                "last_seen_at": statement.excluded.last_seen_at,
                "updated_at": statement.excluded.last_seen_at,
            },
        )
    )
    group = await session.get(LibrarianGroup, chat_id, populate_existing=True)
    assert group is not None
    return group


async def touch_group(
    session: AsyncSession,
    chat_id: int,
    *,
    title: str | None = None,
    is_forum: bool | None = None,
    bot_role: str | None = None,
) -> None:
    values: dict[str, object] = {"last_seen_at": _now()}
    if title is not None:
        values["title"] = title
    if is_forum is not None:
        values["is_forum"] = is_forum
    if bot_role is not None:
        values["bot_role"] = bot_role
    await session.execute(
        update(LibrarianGroup).where(LibrarianGroup.chat_id == chat_id).values(**values)
    )


async def set_removed(session: AsyncSession, chat_id: int) -> None:
    await session.execute(
        update(LibrarianGroup)
        .where(LibrarianGroup.chat_id == chat_id)
        .values(lifecycle_status="removed", bot_role=None, last_seen_at=_now())
    )


async def update_settings(session: AsyncSession, chat_id: int, **fields: object) -> None:
    if fields.keys() - _ALLOWED_SETTING_FIELDS:
        raise ValueError("invalid librarian setting fields")
    if not fields:
        return
    await session.execute(
        update(LibrarianGroup)
        .where(LibrarianGroup.chat_id == chat_id)
        .values(**fields, updated_at=_now())
    )


async def set_config_link(
    session: AsyncSession, chat_id: int, token_hash: str, expires_at: datetime
) -> None:
    await session.execute(
        update(LibrarianGroup)
        .where(LibrarianGroup.chat_id == chat_id)
        .values(
            config_link_hash=token_hash,
            config_link_expires_at=expires_at,
            updated_at=_now(),
        )
    )


async def consume_config_link(session: AsyncSession, chat_id: int) -> None:
    await session.execute(
        update(LibrarianGroup)
        .where(LibrarianGroup.chat_id == chat_id)
        .values(config_link_hash=None, config_link_expires_at=None, updated_at=_now())
    )


async def get_group_by_config_link_hash(
    session: AsyncSession, token_hash: str
) -> LibrarianGroup | None:
    result = await session.scalars(
        select(LibrarianGroup).where(LibrarianGroup.config_link_hash == token_hash)
    )
    return result.first()


async def migrate_group(
    session: AsyncSession,
    old_chat_id: int,
    new_chat_id: int,
    *,
    chat_type: str = "supergroup",
    title: str | None = None,
    is_forum: bool | None = None,
    bot_role: str | None = None,
) -> None:
    """Move a group row after Telegram upgrades it to a supergroup.

    If the target row already exists, target settings win; usage/popular
    counters are summed into the target, topics merge (target wins, gaps
    filled from source), and source sessions are dropped.
    """
    if old_chat_id == new_chat_id:
        return
    source = await session.get(LibrarianGroup, old_chat_id)
    if source is None:
        await upsert_group_on_join(
            session,
            chat_id=new_chat_id,
            chat_type=chat_type,
            title=title,
            is_forum=bool(is_forum),
            bot_role=bot_role,
        )
        return
    target = await session.get(LibrarianGroup, new_chat_id)
    if target is None:
        await session.execute(
            update(LibrarianGroup)
            .where(LibrarianGroup.chat_id == old_chat_id)
            .values(
                chat_id=new_chat_id,
                chat_type=chat_type,
                title=func.coalesce(title, LibrarianGroup.title),
                is_forum=is_forum if is_forum is not None else LibrarianGroup.is_forum,
                bot_role=func.coalesce(bot_role, LibrarianGroup.bot_role),
                lifecycle_status="present",
                last_seen_at=_now(),
            )
        )
        return
    # Merge into the existing target row.
    source_days = list(
        (
            await session.scalars(
                select(LibrarianUsageDay).where(LibrarianUsageDay.chat_id == old_chat_id)
            )
        ).all()
    )
    for source_day in source_days:
        statement = insert(LibrarianUsageDay).values(
            chat_id=new_chat_id,
            day=source_day.day,
            searches=source_day.searches,
            searches_with_results=source_day.searches_with_results,
            empty_searches=source_day.empty_searches,
            errors=source_day.errors,
            result_pages=source_day.result_pages,
            book_selections=source_day.book_selections,
            blocked_requests=source_day.blocked_requests,
        )
        await session.execute(
            statement.on_conflict_do_update(
                index_elements=[LibrarianUsageDay.chat_id, LibrarianUsageDay.day],
                set_={
                    name: getattr(LibrarianUsageDay, name)
                    + getattr(statement.excluded, name)
                    for name in _USAGE_FIELDS
                },
            )
        )
    source_popular = list(
        (
            await session.scalars(
                select(LibrarianPopularBook).where(
                    LibrarianPopularBook.chat_id == old_chat_id
                )
            )
        ).all()
    )
    for popular in source_popular:
        statement = insert(LibrarianPopularBook).values(
            chat_id=new_chat_id,
            catalog_message_id=popular.catalog_message_id,
            selections=popular.selections,
            last_selected_at=popular.last_selected_at,
        )
        await session.execute(
            statement.on_conflict_do_update(
                index_elements=[
                    LibrarianPopularBook.chat_id,
                    LibrarianPopularBook.catalog_message_id,
                ],
                set_={
                    "selections": LibrarianPopularBook.selections
                    + statement.excluded.selections,
                    "last_selected_at": func.coalesce(
                        statement.excluded.last_selected_at,
                        LibrarianPopularBook.last_selected_at,
                    ),
                },
            )
        )
    source_topics = list(
        (
            await session.scalars(
                select(LibrarianGroupTopic).where(
                    LibrarianGroupTopic.chat_id == old_chat_id
                )
            )
        ).all()
    )
    for topic in source_topics:
        statement = insert(LibrarianGroupTopic).values(
            chat_id=new_chat_id,
            thread_id=topic.thread_id,
            name=topic.name,
            enabled_override=topic.enabled_override,
            is_closed=topic.is_closed,
        )
        await session.execute(statement.on_conflict_do_nothing())
    await session.execute(
        delete(LibrarianSearchSession).where(
            LibrarianSearchSession.chat_id == old_chat_id
        )
    )
    await session.execute(
        update(LibrarianGroup)
        .where(LibrarianGroup.chat_id == new_chat_id)
        .values(
            chat_type=chat_type,
            title=func.coalesce(title, LibrarianGroup.title),
            is_forum=is_forum if is_forum is not None else LibrarianGroup.is_forum,
            lifecycle_status="present",
            last_seen_at=_now(),
        )
    )
    await session.execute(delete(LibrarianGroup).where(LibrarianGroup.chat_id == old_chat_id))


async def observe_topic(
    session: AsyncSession,
    chat_id: int,
    thread_id: int,
    *,
    name: str | None = None,
    is_closed: bool | None = None,
) -> None:
    statement = insert(LibrarianGroupTopic).values(
        chat_id=chat_id,
        thread_id=thread_id,
        name=name,
        is_closed=bool(is_closed) if is_closed is not None else False,
    )
    set_values: dict[str, object] = {"last_seen_at": _now()}
    if name is not None:
        set_values["name"] = statement.excluded.name
    if is_closed is not None:
        set_values["is_closed"] = statement.excluded.is_closed
    await session.execute(
        statement.on_conflict_do_update(
            index_elements=[LibrarianGroupTopic.chat_id, LibrarianGroupTopic.thread_id],
            set_=set_values,
        )
    )


async def get_topic(
    session: AsyncSession, chat_id: int, thread_id: int
) -> LibrarianGroupTopic | None:
    return await session.get(LibrarianGroupTopic, (chat_id, thread_id))


async def list_topics(
    session: AsyncSession, chat_id: int
) -> list[LibrarianGroupTopic]:
    result = await session.scalars(
        select(LibrarianGroupTopic)
        .where(LibrarianGroupTopic.chat_id == chat_id)
        .order_by(LibrarianGroupTopic.thread_id)
    )
    return list(result.all())


async def set_topic_override(
    session: AsyncSession, chat_id: int, thread_id: int, override: bool | None
) -> None:
    await session.execute(
        update(LibrarianGroupTopic)
        .where(
            LibrarianGroupTopic.chat_id == chat_id,
            LibrarianGroupTopic.thread_id == thread_id,
        )
        .values(enabled_override=override)
    )


async def create_session(
    session: AsyncSession,
    *,
    chat_id: int,
    thread_id: int | None,
    owner_user_id: int,
    query: str,
) -> LibrarianSearchSession:
    row = LibrarianSearchSession(
        chat_id=chat_id,
        thread_id=thread_id,
        owner_user_id=owner_user_id,
        query=query[:120],
        last_offset=0,
        expires_at=_now() + SESSION_TTL,
    )
    session.add(row)
    await session.flush()
    return row


async def get_session(
    session: AsyncSession, session_id: int, chat_id: int
) -> LibrarianSearchSession | None:
    result = await session.scalars(
        select(LibrarianSearchSession).where(
            LibrarianSearchSession.id == session_id,
            LibrarianSearchSession.chat_id == chat_id,
        )
    )
    return result.first()


async def delete_session(session: AsyncSession, row: LibrarianSearchSession) -> None:
    await session.delete(row)


async def touch_session_offset(
    session: AsyncSession, row: LibrarianSearchSession, offset: int
) -> None:
    await session.execute(
        update(LibrarianSearchSession)
        .where(LibrarianSearchSession.id == row.id)
        .values(last_offset=offset, expires_at=_now() + SESSION_TTL)
    )
    row.last_offset = offset


async def prune_expired_sessions(session: AsyncSession, chat_id: int) -> None:
    await session.execute(
        delete(LibrarianSearchSession).where(
            LibrarianSearchSession.chat_id == chat_id,
            LibrarianSearchSession.expires_at <= _now(),
        )
    )


async def record_usage(
    session: AsyncSession,
    chat_id: int,
    *,
    user_id: int | None = None,
    record_user: bool = False,
    day: date | None = None,
    **increments: int,
) -> None:
    if increments.keys() - _USAGE_FIELDS:
        raise ValueError("invalid librarian usage metrics")
    if any(type(value) is not int or value < 0 for value in increments.values()):
        raise ValueError("librarian usage increments must be non-negative integers")
    increments = {name: value for name, value in increments.items() if value}
    usage_day = day or _now().date()
    if increments:
        statement = insert(LibrarianUsageDay).values(
            chat_id=chat_id, day=usage_day, **increments
        )
        await session.execute(
            statement.on_conflict_do_update(
                index_elements=[LibrarianUsageDay.chat_id, LibrarianUsageDay.day],
                set_={
                    name: getattr(LibrarianUsageDay, name)
                    + getattr(statement.excluded, name)
                    for name in increments
                },
            )
        )
    if record_user and user_id is not None:
        await session.execute(
            insert(LibrarianUsageUser)
            .values(chat_id=chat_id, user_id=user_id, day=usage_day)
            .on_conflict_do_nothing()
        )


async def record_selection(
    session: AsyncSession, chat_id: int, catalog_message_id: int
) -> None:
    await record_usage(session, chat_id, book_selections=1)
    statement = insert(LibrarianPopularBook).values(
        chat_id=chat_id,
        catalog_message_id=catalog_message_id,
        selections=1,
        last_selected_at=_now(),
    )
    await session.execute(
        statement.on_conflict_do_update(
            index_elements=[
                LibrarianPopularBook.chat_id,
                LibrarianPopularBook.catalog_message_id,
            ],
            set_={
                "selections": LibrarianPopularBook.selections + 1,
                "last_selected_at": statement.excluded.last_selected_at,
            },
        )
    )


async def group_stats(
    session: AsyncSession, chat_id: int, today: date
) -> dict[str, int]:
    seven_days_ago = today - timedelta(days=6)
    thirty_days_ago = today - timedelta(days=29)

    async def sums(start: date) -> dict[str, int]:
        row = (
            await session.execute(
                select(
                    func.coalesce(func.sum(LibrarianUsageDay.searches), 0),
                    func.coalesce(func.sum(LibrarianUsageDay.searches_with_results), 0),
                    func.coalesce(func.sum(LibrarianUsageDay.empty_searches), 0),
                    func.coalesce(func.sum(LibrarianUsageDay.errors), 0),
                    func.coalesce(func.sum(LibrarianUsageDay.result_pages), 0),
                    func.coalesce(func.sum(LibrarianUsageDay.book_selections), 0),
                    func.coalesce(func.sum(LibrarianUsageDay.blocked_requests), 0),
                ).where(
                    LibrarianUsageDay.chat_id == chat_id,
                    LibrarianUsageDay.day.between(start, today),
                )
            )
        ).one()
        keys = (
            "searches",
            "searches_with_results",
            "empty_searches",
            "errors",
            "result_pages",
            "book_selections",
            "blocked_requests",
        )
        return dict(zip(keys, (int(value) for value in row), strict=True))

    stats = {f"{key}_7d": value for key, value in (await sums(seven_days_ago)).items()}
    stats.update(
        {f"{key}_30d": value for key, value in (await sums(thirty_days_ago)).items()}
    )
    stats["unique_users_7d"] = int(
        await session.scalar(
            select(func.count(func.distinct(LibrarianUsageUser.user_id))).where(
                LibrarianUsageUser.chat_id == chat_id,
                LibrarianUsageUser.day.between(seven_days_ago, today),
            )
        )
        or 0
    )
    stats["unique_users_30d"] = int(
        await session.scalar(
            select(func.count(func.distinct(LibrarianUsageUser.user_id))).where(
                LibrarianUsageUser.chat_id == chat_id,
                LibrarianUsageUser.day.between(thirty_days_ago, today),
            )
        )
        or 0
    )
    return stats


async def top_books(
    session: AsyncSession, chat_id: int, limit: int = 5
) -> list[tuple[int, str | None, int]]:
    result = await session.execute(
        select(
            LibrarianPopularBook.catalog_message_id,
            BookCatalogEntry.file_name,
            LibrarianPopularBook.selections,
        )
        .outerjoin(
            BookCatalogEntry,
            BookCatalogEntry.message_id == LibrarianPopularBook.catalog_message_id,
        )
        .where(LibrarianPopularBook.chat_id == chat_id)
        .order_by(LibrarianPopularBook.selections.desc())
        .limit(limit)
    )
    return [(int(mid), name, int(sel)) for mid, name, sel in result.all()]


async def top_groups(
    session: AsyncSession, since: date, limit: int = 5
) -> list[tuple[str | None, int]]:
    result = await session.execute(
        select(LibrarianGroup.title, func.coalesce(func.sum(LibrarianUsageDay.searches), 0))
        .outerjoin(
            LibrarianUsageDay, LibrarianUsageDay.chat_id == LibrarianGroup.chat_id
        )
        .where(LibrarianUsageDay.day >= since)
        .group_by(LibrarianGroup.chat_id, LibrarianGroup.title)
        .order_by(func.coalesce(func.sum(LibrarianUsageDay.searches), 0).desc())
        .limit(limit)
    )
    return [(title, int(searches)) for title, searches in result.all()]


async def record_group_admin(
    session: AsyncSession, chat_id: int, user_id: int
) -> None:
    await session.execute(
        insert(LibrarianGroupAdmin)
        .values(chat_id=chat_id, user_id=user_id)
        .on_conflict_do_nothing()
    )


async def list_admin_groups(
    session: AsyncSession, user_id: int
) -> list[LibrarianGroup]:
    """Groups (still present) where this user was once a verified group admin."""
    result = await session.scalars(
        select(LibrarianGroup)
        .join(
            LibrarianGroupAdmin,
            LibrarianGroupAdmin.chat_id == LibrarianGroup.chat_id,
        )
        .where(
            LibrarianGroupAdmin.user_id == user_id,
            LibrarianGroup.lifecycle_status == "present",
        )
        .order_by(LibrarianGroup.title.nullslast(), LibrarianGroup.chat_id)
    )
    return list(result.all())


async def delete_user_librarian_data(session: AsyncSession, user_id: int) -> None:
    """Raw-id rows are not reached by the users cascade; daily aggregates stay."""
    await session.execute(
        delete(LibrarianGroupAdmin).where(LibrarianGroupAdmin.user_id == user_id)
    )
    await session.execute(
        delete(LibrarianUsageUser).where(LibrarianUsageUser.user_id == user_id)
    )
    await session.execute(
        delete(LibrarianSearchSession).where(
            LibrarianSearchSession.owner_user_id == user_id
        )
    )
