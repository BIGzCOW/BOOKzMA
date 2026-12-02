from datetime import date, timedelta
from dataclasses import dataclass

from sqlalchemy import and_, delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from BOOKzMA.db.models import (
    BookCatalogEntry,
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
    week_active: bool
    show_progress: str
    show_activity: str


@dataclass(frozen=True)
class ReaderProfile:
    match: ReaderMatch
    current_books: tuple[str, ...]
    finished_books: tuple[str, ...]


@dataclass(frozen=True)
class VisibleReadingNote:
    note: ReadingNote
    author: User


@dataclass(frozen=True)
class SocialReportDetail:
    report: SocialReport
    reporter: User
    target_user: User | None
    note: ReadingNote | None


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


async def set_activity_visibility(
    session: AsyncSession, user_id: int, value: str
) -> ReadingPrivacySettings:
    if value not in {"none", "today", "week"}:
        raise ValueError("invalid activity visibility")
    privacy = await get_or_create_privacy(session, user_id)
    privacy.show_activity = value
    await session.flush()
    return privacy


async def set_book_visibility(
    session: AsyncSession, user_id: int, kind: str, value: str
) -> ReadingPrivacySettings:
    if kind not in {"current", "finished"} or value not in {"none", "titles"}:
        raise ValueError("invalid book visibility")
    privacy = await get_or_create_privacy(session, user_id)
    field = "show_current_books" if kind == "current" else "show_finished_books"
    setattr(privacy, field, value)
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
    reader_id: int | None = None,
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
        select(
            User,
            pages,
            today_pages,
            recent,
            ReadingPrivacySettings.show_progress,
            ReadingPrivacySettings.show_activity,
        )
        .join(UserBook, UserBook.user_id == User.id)
        .join(ReadingPrivacySettings, ReadingPrivacySettings.user_id == User.id)
        .outerjoin(PageLog, PageLog.user_book_id == UserBook.id)
        .where(
            User.id != viewer_id,
            UserBook.status != "archived",
            *([User.id == reader_id] if reader_id is not None else []),
            ReadingPrivacySettings.discoverable.is_(True),
            ReadingPrivacySettings.profile_visibility == "readers",
            ~User.id.in_(blocked_ids),
            ~User.id.in_(blockers),
            book_filter,
        )
        .group_by(
            User.id,
            UserBook.id,
            ReadingPrivacySettings.show_progress,
            ReadingPrivacySettings.show_activity,
        )
        .order_by(today_pages.desc(), recent.desc(), User.id)
        .offset(offset)
        .limit(limit)
    )
    return [
        ReaderMatch(
            user=user,
            pages_read=int(pages_read),
            today=int(today_pages) > 0,
            week_active=int(recent_pages) > 0,
            show_progress=show_progress,
            show_activity=show_activity,
        )
        for (
            user,
            pages_read,
            today_pages,
            recent_pages,
            show_progress,
            show_activity,
        ) in result.all()
    ]


async def reader_profile_for_book(
    session: AsyncSession,
    viewer_id: int,
    reader_id: int,
    book: UserBook,
    today: date,
) -> ReaderProfile | None:
    matches = await same_book_readers(
        session,
        viewer_id,
        book,
        today,
        limit=1,
        reader_id=reader_id,
    )
    if not matches:
        return None

    privacy = await session.get(ReadingPrivacySettings, reader_id)
    if privacy is None:
        return None

    current_books = ()
    if privacy.show_current_books == "titles":
        current_books = tuple(
            await session.scalars(
                select(UserBook.title)
                .where(UserBook.user_id == reader_id, UserBook.status == "reading")
                .order_by(UserBook.id.desc())
                .limit(5)
            )
        )
    finished_books = ()
    if privacy.show_finished_books == "titles":
        finished_books = tuple(
            await session.scalars(
                select(UserBook.title)
                .where(UserBook.user_id == reader_id, UserBook.status == "finished")
                .order_by(UserBook.finished_at.desc().nullslast(), UserBook.id.desc())
                .limit(5)
            )
        )
    return ReaderProfile(matches[0], current_books, finished_books)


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
                ReadingPrivacySettings.profile_visibility == "readers",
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
    blocked_ids, blockers = _blocked_in_either_direction(viewer_id)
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
                    ~ReadingNote.user_id.in_(blocked_ids),
                    ~ReadingNote.user_id.in_(blockers),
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
) -> str:
    if target_type not in {"profile", "note"}:
        return "invalid"
    if reason not in {"abuse", "spam", "privacy"}:
        return "invalid"

    if target_type == "profile":
        if target_id == reporter_id:
            return "invalid"
        blocked_ids, blockers = _blocked_in_either_direction(reporter_id)
        target = await session.scalar(
            select(User)
            .join(ReadingPrivacySettings, ReadingPrivacySettings.user_id == User.id)
            .where(
                User.id == target_id,
                ReadingPrivacySettings.discoverable.is_(True),
                ReadingPrivacySettings.profile_visibility == "readers",
                ~User.id.in_(blocked_ids),
                ~User.id.in_(blockers),
            )
        )
    else:
        target_book = await session.scalar(
            select(UserBook)
            .join(ReadingNote, ReadingNote.user_book_id == UserBook.id)
            .where(ReadingNote.id == target_id)
        )
        target = (
            await get_visible_reading_note(session, reporter_id, target_book, target_id)
            if target_book is not None
            else None
        )
    if target is None:
        return "invalid"

    existing = await session.scalar(
        select(SocialReport.id).where(
            SocialReport.reporter_id == reporter_id,
            SocialReport.target_type == target_type,
            SocialReport.target_id == target_id,
        )
    )
    if existing is not None:
        return "duplicate"

    result = await session.execute(
        insert(SocialReport)
        .values(
            reporter_id=reporter_id,
            target_type=target_type,
            target_id=target_id,
            reason=reason,
        )
        .on_conflict_do_nothing(index_elements=["reporter_id", "target_type", "target_id"])
        .returning(SocialReport.id)
    )
    return "saved" if result.scalar_one_or_none() is not None else "duplicate"


async def list_open_reports(
    session: AsyncSession, *, limit: int = 8, offset: int = 0
) -> list[tuple[SocialReport, User]]:
    result = await session.execute(
        select(SocialReport, User)
        .join(User, User.id == SocialReport.reporter_id)
        .where(SocialReport.status == "open")
        .order_by(SocialReport.created_at.asc(), SocialReport.id.asc())
        .offset(offset)
        .limit(limit)
    )
    return list(result.all())


async def get_report_detail(
    session: AsyncSession, report_id: int
) -> SocialReportDetail | None:
    row = (
        await session.execute(
            select(SocialReport, User)
            .join(User, User.id == SocialReport.reporter_id)
            .where(SocialReport.id == report_id)
        )
    ).first()
    if row is None:
        return None

    report, reporter = row
    if report.target_type == "note":
        note = await session.get(ReadingNote, report.target_id)
        target_user = await session.get(User, note.user_id) if note is not None else None
        return SocialReportDetail(report, reporter, target_user, note)

    target_user = await session.get(User, report.target_id)
    return SocialReportDetail(report, reporter, target_user, None)


async def moderate_report(
    session: AsyncSession,
    report_id: int,
    reviewer_id: int,
    action: str,
) -> bool:
    if action not in {"review", "dismiss", "hide_note"}:
        return False
    report = await session.scalar(
        select(SocialReport)
        .where(SocialReport.id == report_id, SocialReport.status == "open")
        .with_for_update()
    )
    if report is None:
        return False
    if action == "hide_note":
        if report.target_type != "note":
            return False
        note = await session.get(ReadingNote, report.target_id)
        if note is not None:
            note.status = "hidden"
    report.status = "dismissed" if action == "dismiss" else "reviewed"
    report.reviewed_by = reviewer_id
    report.reviewed_at = func.now()
    await session.flush()
    return True


async def hide_reading_note(session: AsyncSession, note_id: int, user_id: int) -> bool:
    result = await session.execute(
        update(ReadingNote)
        .where(ReadingNote.id == note_id, ReadingNote.user_id == user_id)
        .values(status="removed")
        .returning(ReadingNote.id)
    )
    return result.first() is not None


def _book_filter(book: UserBook):
    if book.catalog_message_id is not None:
        return UserBook.catalog_message_id == book.catalog_message_id
    return and_(
        func.lower(UserBook.title) == func.lower(book.title),
        func.lower(func.coalesce(UserBook.author, ""))
        == func.lower(func.coalesce(book.author, "")),
    )


def _blocked_in_either_direction(viewer_id: int):
    blocked_ids = select(SocialBlock.blocked_id).where(SocialBlock.blocker_id == viewer_id)
    blockers = select(SocialBlock.blocker_id).where(SocialBlock.blocked_id == viewer_id)
    return blocked_ids, blockers


def _visible_notes_clause(viewer_id: int):
    return (
        ((ReadingNote.visibility == "private") & (ReadingNote.user_id == viewer_id))
        | (
            (ReadingNote.visibility == "readers")
            & (ReadingNote.user_id != viewer_id)
            & (ReadingPrivacySettings.discoverable.is_(True))
            & (ReadingPrivacySettings.profile_visibility == "readers")
        )
    )


async def visible_notes_for_book(
    session: AsyncSession,
    viewer_id: int,
    book: UserBook,
    *,
    limit: int = 8,
    offset: int = 0,
) -> list[VisibleReadingNote]:
    blocked_ids, blockers = _blocked_in_either_direction(viewer_id)
    result = await session.execute(
        select(ReadingNote, User)
        .join(UserBook, UserBook.id == ReadingNote.user_book_id)
        .join(User, User.id == ReadingNote.user_id)
        .join(
            ReadingPrivacySettings,
            ReadingPrivacySettings.user_id == ReadingNote.user_id,
            isouter=True,
        )
        .where(
            ReadingNote.status == "active",
            _book_filter(book),
            _visible_notes_clause(viewer_id),
            ~ReadingNote.user_id.in_(blocked_ids),
            ~ReadingNote.user_id.in_(blockers),
        )
        .order_by(ReadingNote.created_at.desc(), ReadingNote.id.desc())
        .offset(offset)
        .limit(limit)
    )
    return [VisibleReadingNote(note=note, author=author) for note, author in result.all()]


async def get_visible_reading_note(
    session: AsyncSession,
    viewer_id: int,
    book: UserBook,
    note_id: int,
) -> VisibleReadingNote | None:
    blocked_ids, blockers = _blocked_in_either_direction(viewer_id)
    row = (
        await session.execute(
            select(ReadingNote, User)
            .join(UserBook, UserBook.id == ReadingNote.user_book_id)
            .join(User, User.id == ReadingNote.user_id)
            .join(
                ReadingPrivacySettings,
                ReadingPrivacySettings.user_id == ReadingNote.user_id,
                isouter=True,
            )
            .where(
                ReadingNote.id == note_id,
                ReadingNote.status == "active",
                _book_filter(book),
                _visible_notes_clause(viewer_id),
                ~ReadingNote.user_id.in_(blocked_ids),
                ~ReadingNote.user_id.in_(blockers),
            )
        )
    ).first()
    return VisibleReadingNote(note=row[0], author=row[1]) if row else None


async def unblock_user(session: AsyncSession, blocker_id: int, blocked_id: int) -> bool:
    if blocker_id == blocked_id:
        return False
    result = await session.execute(
        delete(SocialBlock)
        .where(SocialBlock.blocker_id == blocker_id, SocialBlock.blocked_id == blocked_id)
        .returning(SocialBlock.blocker_id)
    )
    return result.first() is not None


@dataclass(frozen=True)
class BookHubStats:
    reading_count: int
    finished_count: int
    notes_count: int
    total_pages_read: int


@dataclass(frozen=True)
class BookHubReader:
    user: User
    pages_read: int
    status: str  # "reading" or "finished"
    today: bool
    week_active: bool
    show_progress: str
    show_activity: str


async def book_hub_stats(
    session: AsyncSession,
    viewer_id: int,
    book: UserBook,
) -> BookHubStats:
    """Get aggregate statistics for a book's social hub."""
    blocked_ids = select(SocialBlock.blocked_id).where(SocialBlock.blocker_id == viewer_id)
    blockers = select(SocialBlock.blocker_id).where(SocialBlock.blocked_id == viewer_id)

    book_filter = _book_filter(book)

    # Reading count (currently reading)
    reading_count = (
        await session.scalar(
            select(func.count(func.distinct(UserBook.user_id)))
            .select_from(UserBook)
            .join(ReadingPrivacySettings, ReadingPrivacySettings.user_id == UserBook.user_id)
            .where(
                UserBook.user_id != viewer_id,
                UserBook.status == "reading",
                ReadingPrivacySettings.discoverable.is_(True),
                ReadingPrivacySettings.profile_visibility == "readers",
                ~UserBook.user_id.in_(blocked_ids),
                ~UserBook.user_id.in_(blockers),
                book_filter,
            )
        )
        or 0
    )

    # Finished count
    finished_count = (
        await session.scalar(
            select(func.count(func.distinct(UserBook.user_id)))
            .select_from(UserBook)
            .join(ReadingPrivacySettings, ReadingPrivacySettings.user_id == UserBook.user_id)
            .where(
                UserBook.user_id != viewer_id,
                UserBook.status == "finished",
                ReadingPrivacySettings.discoverable.is_(True),
                ReadingPrivacySettings.profile_visibility == "readers",
                ~UserBook.user_id.in_(blocked_ids),
                ~UserBook.user_id.in_(blockers),
                book_filter,
            )
        )
        or 0
    )

    # Public notes count
    notes_count = (
        await session.scalar(
            select(func.count(ReadingNote.id))
            .join(UserBook, UserBook.id == ReadingNote.user_book_id)
            .where(
                ReadingNote.status == "active",
                _book_filter(book),
                ReadingNote.visibility == "readers",
                ReadingNote.user_id != viewer_id,
                ~ReadingNote.user_id.in_(blocked_ids),
                ~ReadingNote.user_id.in_(blockers),
            )
        )
        or 0
    )

    # Total pages read by all discoverable readers
    pages = func.coalesce(func.sum(PageLog.pages_read), 0).label("total_pages")
    total_pages_read = (
        await session.scalar(
            select(pages)
            .join(UserBook, UserBook.id == PageLog.user_book_id)
            .join(ReadingPrivacySettings, ReadingPrivacySettings.user_id == UserBook.user_id)
            .where(
                UserBook.user_id != viewer_id,
                UserBook.status.in_(["reading", "finished"]),
                ReadingPrivacySettings.discoverable.is_(True),
                ReadingPrivacySettings.profile_visibility == "readers",
                ~UserBook.user_id.in_(blocked_ids),
                ~UserBook.user_id.in_(blockers),
                book_filter,
            )
        )
        or 0
    )

    return BookHubStats(
        reading_count=int(reading_count),
        finished_count=int(finished_count),
        notes_count=int(notes_count),
        total_pages_read=int(total_pages_read),
    )


async def book_hub_readers(
    session: AsyncSession,
    viewer_id: int,
    book: UserBook,
    today: date,
    *,
    limit: int = 8,
    offset: int = 0,
    status_filter: str | None = None,  # "reading" or "finished"
) -> list[BookHubReader]:
    """Get readers of a book for the Book Hub, optionally filtered by status."""
    blocked_ids = select(SocialBlock.blocked_id).where(SocialBlock.blocker_id == viewer_id)
    blockers = select(SocialBlock.blocker_id).where(SocialBlock.blocked_id == viewer_id)

    pages = func.coalesce(func.sum(PageLog.pages_read), 0).label("pages_read")
    week_start = today - timedelta(days=6)
    recent = func.coalesce(func.sum(PageLog.pages_read).filter(PageLog.day >= week_start), 0)
    today_pages = func.coalesce(func.sum(PageLog.pages_read).filter(PageLog.day == today), 0)

    conditions = [
        User.id != viewer_id,
        UserBook.status != "archived",
        ReadingPrivacySettings.discoverable.is_(True),
        ReadingPrivacySettings.profile_visibility == "readers",
        ~User.id.in_(blocked_ids),
        ~User.id.in_(blockers),
        _book_filter(book),
    ]
    if status_filter in ("reading", "finished"):
        conditions.append(UserBook.status == status_filter)

    result = await session.execute(
        select(
            User,
            pages,
            today_pages,
            recent,
            UserBook.status,
            ReadingPrivacySettings.show_progress,
            ReadingPrivacySettings.show_activity,
        )
        .join(UserBook, UserBook.user_id == User.id)
        .join(ReadingPrivacySettings, ReadingPrivacySettings.user_id == User.id)
        .outerjoin(PageLog, PageLog.user_book_id == UserBook.id)
        .where(*conditions)
        .group_by(
            User.id,
            UserBook.id,
            UserBook.status,
            ReadingPrivacySettings.show_progress,
            ReadingPrivacySettings.show_activity,
        )
        .order_by(today_pages.desc(), recent.desc(), User.id)
        .offset(offset)
        .limit(limit)
    )

    return [
        BookHubReader(
            user=user,
            pages_read=int(pages_read),
            status=status,
            today=int(today_pages) > 0,
            week_active=int(recent_pages) > 0,
            show_progress=show_progress,
            show_activity=show_activity,
        )
        for (
            user,
            pages_read,
            today_pages,
            recent_pages,
            status,
            show_progress,
            show_activity,
        ) in result.all()
    ]


async def count_book_hub_readers(
    session: AsyncSession,
    viewer_id: int,
    book: UserBook,
    status_filter: str | None = None,
) -> int:
    """Count readers of a book for the Book Hub."""
    blocked_ids = select(SocialBlock.blocked_id).where(SocialBlock.blocker_id == viewer_id)
    blockers = select(SocialBlock.blocker_id).where(SocialBlock.blocked_id == viewer_id)

    conditions = [
        UserBook.user_id != viewer_id,
        UserBook.status != "archived",
        ReadingPrivacySettings.discoverable.is_(True),
        ReadingPrivacySettings.profile_visibility == "readers",
        ~UserBook.user_id.in_(blocked_ids),
        ~UserBook.user_id.in_(blockers),
        _book_filter(book),
    ]
    if status_filter in ("reading", "finished"):
        conditions.append(UserBook.status == status_filter)

    return (
        await session.scalar(
            select(func.count(func.distinct(UserBook.user_id)))
            .select_from(UserBook)
            .join(ReadingPrivacySettings, ReadingPrivacySettings.user_id == UserBook.user_id)
            .where(*conditions)
        )
        or 0
    )


async def get_book_hub_catalog_info(
    session: AsyncSession,
    catalog_message_id: int,
) -> BookCatalogEntry | None:
    """Get catalog entry info for a book."""
    return await session.get(BookCatalogEntry, catalog_message_id)
