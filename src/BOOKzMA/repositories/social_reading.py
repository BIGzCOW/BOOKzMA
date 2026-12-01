from datetime import date, timedelta
from dataclasses import dataclass

from sqlalchemy import and_, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from BOOKzMA.db.models import (
    PageLog,
    ReadingNote,
    ReadingPrivacySettings,
    SocialBlock,
    SocialReport,
    User,
    UserBook,
)


@dataclass(frozen=True)
class ReaderMatch:
    user: User
    pages_read: int
    today: bool
    show_progress: str


async def get_or_create_privacy(session: AsyncSession, user_id: int) -> ReadingPrivacySettings:
    await session.execute(
        insert(ReadingPrivacySettings)
        .values(user_id=user_id)
        .on_conflict_do_nothing(index_elements=["user_id"])
    )
    return await session.get(ReadingPrivacySettings, user_id)  # type: ignore[return-value]


async def set_discoverable(
    session: AsyncSession, user_id: int, discoverable: bool
) -> ReadingPrivacySettings:
    privacy = await get_or_create_privacy(session, user_id)
    privacy.discoverable = discoverable
    privacy.profile_visibility = "readers" if discoverable else "private"
    await session.flush()
    return privacy


async def set_progress_visibility(
    session: AsyncSession, user_id: int, value: str
) -> ReadingPrivacySettings:
    if value not in {"none", "approximate", "exact"}:
        raise ValueError("invalid progress visibility")
    privacy = await get_or_create_privacy(session, user_id)
    privacy.show_progress = value
    await session.flush()
    return privacy


async def same_book_readers(
    session: AsyncSession,
    viewer_id: int,
    book: UserBook,
    today: date,
    *,
    limit: int = 8,
    offset: int = 0,
) -> list[ReaderMatch]:
    blocked_ids = select(SocialBlock.blocked_id).where(SocialBlock.blocker_id == viewer_id)
    blockers = select(SocialBlock.blocker_id).where(SocialBlock.blocked_id == viewer_id)

    if book.catalog_message_id is not None:
        book_filter = UserBook.catalog_message_id == book.catalog_message_id
    else:
        book_filter = and_(
            func.lower(UserBook.title) == func.lower(book.title),
            func.lower(func.coalesce(UserBook.author, ""))
            == func.lower(func.coalesce(book.author, "")),
        )

    pages = func.coalesce(func.sum(PageLog.pages_read), 0).label("pages_read")
    week_start = today - timedelta(days=6)
    recent = func.coalesce(func.sum(PageLog.pages_read).filter(PageLog.day >= week_start), 0)
    today_pages = func.coalesce(func.sum(PageLog.pages_read).filter(PageLog.day == today), 0)

    result = await session.execute(
        select(User, pages, today_pages, ReadingPrivacySettings.show_progress)
        .join(UserBook, UserBook.user_id == User.id)
        .join(ReadingPrivacySettings, ReadingPrivacySettings.user_id == User.id)
        .outerjoin(PageLog, PageLog.user_book_id == UserBook.id)
        .where(
            User.id != viewer_id,
            UserBook.status != "archived",
            ReadingPrivacySettings.discoverable.is_(True),
            ReadingPrivacySettings.profile_visibility == "readers",
            ~User.id.in_(blocked_ids),
            ~User.id.in_(blockers),
            book_filter,
        )
        .group_by(User.id, UserBook.id, ReadingPrivacySettings.show_progress)
        .order_by(today_pages.desc(), recent.desc(), User.id)
        .offset(offset)
        .limit(limit)
    )
    return [
        ReaderMatch(
            user=user,
            pages_read=int(pages_read),
            today=int(today_pages) > 0,
            show_progress=show_progress,
        )
        for user, pages_read, today_pages, show_progress in result.all()
    ]


async def count_same_book_readers(session: AsyncSession, viewer_id: int, book: UserBook) -> int:
    blocked_ids = select(SocialBlock.blocked_id).where(SocialBlock.blocker_id == viewer_id)
    blockers = select(SocialBlock.blocker_id).where(SocialBlock.blocked_id == viewer_id)
    if book.catalog_message_id is not None:
        book_filter = UserBook.catalog_message_id == book.catalog_message_id
    else:
        book_filter = and_(
            func.lower(UserBook.title) == func.lower(book.title),
            func.lower(func.coalesce(UserBook.author, ""))
            == func.lower(func.coalesce(book.author, "")),
        )
    return (
        await session.scalar(
            select(func.count(func.distinct(UserBook.user_id)))
            .select_from(UserBook)
            .join(ReadingPrivacySettings, ReadingPrivacySettings.user_id == UserBook.user_id)
            .where(
                UserBook.user_id != viewer_id,
                UserBook.status != "archived",
                ReadingPrivacySettings.discoverable.is_(True),
                ~UserBook.user_id.in_(blocked_ids),
                ~UserBook.user_id.in_(blockers),
                book_filter,
            )
        )
        or 0
    )


async def create_reading_note(
    session: AsyncSession,
    user_id: int,
    user_book_id: int,
    text: str,
    page_number: int | None,
    visibility: str,
) -> ReadingNote | None:
    if not text or len(text) > 1500 or visibility not in {"private", "readers"}:
        return None
    book = await session.scalar(
        select(UserBook).where(UserBook.id == user_book_id, UserBook.user_id == user_id)
    )
    if book is None:
        return None
    if page_number is not None and (
        page_number < 1 or (book.total_pages and page_number > book.total_pages)
    ):
        return None
    note = ReadingNote(
        user_id=user_id,
        user_book_id=user_book_id,
        text=text,
        page_number=page_number,
        visibility=visibility,
    )
    session.add(note)
    await session.flush()
    return note


async def book_notes(
    session: AsyncSession,
    viewer_id: int,
    user_book_id: int,
    *,
    limit: int = 8,
    offset: int = 0,
) -> list[ReadingNote]:
    return list(
        (
            await session.scalars(
                select(ReadingNote)
                .join(UserBook, UserBook.id == ReadingNote.user_book_id)
                .where(
                    ReadingNote.user_book_id == user_book_id,
                    ReadingNote.status == "active",
                    ((ReadingNote.visibility == "private") & (ReadingNote.user_id == viewer_id))
                    | ((ReadingNote.visibility == "readers") & (ReadingNote.user_id != viewer_id)),
                    ~ReadingNote.user_id.in_(
                        select(SocialBlock.blocked_id).where(SocialBlock.blocker_id == viewer_id)
                    ),
                )
                .order_by(ReadingNote.created_at.desc(), ReadingNote.id.desc())
                .offset(offset)
                .limit(limit)
            )
        ).all()
    )


async def block_user(session: AsyncSession, blocker_id: int, blocked_id: int) -> bool:
    if blocker_id == blocked_id:
        return False
    await session.execute(
        insert(SocialBlock)
        .values(blocker_id=blocker_id, blocked_id=blocked_id)
        .on_conflict_do_nothing(index_elements=["blocker_id", "blocked_id"])
    )
    return True


async def report_target(
    session: AsyncSession,
    reporter_id: int,
    target_type: str,
    target_id: int,
    reason: str,
) -> bool:
    if target_type not in {"profile", "note"} or len(reason) > 32:
        return False
    await session.execute(
        insert(SocialReport)
        .values(
            reporter_id=reporter_id,
            target_type=target_type,
            target_id=target_id,
            reason=reason,
        )
        .on_conflict_do_nothing(index_elements=["reporter_id", "target_type", "target_id"])
    )
    return True


async def hide_reading_note(session: AsyncSession, note_id: int, user_id: int) -> bool:
    result = await session.execute(
        update(ReadingNote)
        .where(ReadingNote.id == note_id, ReadingNote.user_id == user_id)
        .values(status="removed")
        .returning(ReadingNote.id)
    )
    return result.first() is not None
