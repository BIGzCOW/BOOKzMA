import asyncio
import os
import random
from datetime import date

import pytest
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from BOOKzMA.db.models import (
    ReadingNote,
    ReadingPrivacySettings,
    PageLog,
    SocialBlock,
    SocialReport,
    User,
    UserBook,
)
from BOOKzMA.repositories import social_reading

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(
    not TEST_DATABASE_URL,
    reason="TEST_DATABASE_URL must point to a disposable PostgreSQL database",
)


def _user_id() -> int:
    return 4_600_000_000_000_000_000 + random.randrange(1_000_000_000)


def test_social_privacy_reports_moderation_and_account_cascades():
    async def run_test() -> None:
        engine = create_async_engine(TEST_DATABASE_URL)
        pool = async_sessionmaker(engine, expire_on_commit=False)
        reader_id, author_id, moderator_id = _user_id(), _user_id(), _user_id()
        note_id = report_id = None
        try:
            async with pool.begin() as session:
                session.add_all(
                    [
                        User(id=reader_id, display_name="Reader"),
                        User(id=author_id, display_name="Author"),
                        User(id=moderator_id, display_name="Moderator"),
                    ]
                )
                await session.flush()
                session.add(
                    ReadingPrivacySettings(
                        user_id=author_id,
                        discoverable=True,
                        profile_visibility="readers",
                        show_activity="week",
                        show_current_books="none",
                        show_finished_books="none",
                    )
                )
                author_book = UserBook(
                    user_id=author_id,
                    title="Shared test book",
                    total_pages=100,
                    status="reading",
                )
                reader_book = UserBook(
                    user_id=reader_id,
                    title="Shared test book",
                    total_pages=100,
                    status="reading",
                )
                finished_book = UserBook(
                    user_id=author_id,
                    title="Finished test book",
                    total_pages=80,
                    status="finished",
                )
                session.add_all([author_book, reader_book, finished_book])
                await session.flush()
                note = ReadingNote(
                    user_id=author_id,
                    user_book_id=author_book.id,
                    page_number=20,
                    text="A shared reflection",
                    visibility="readers",
                )
                session.add(note)
                session.add(
                    PageLog(
                        user_book_id=author_book.id,
                        day=date.today(),
                        pages_read=5,
                        source_message_id=73,
                    )
                )
                await session.flush()
                note_id = note.id

            async with pool.begin() as session:
                reader_book = await session.scalar(
                    select(UserBook).where(UserBook.user_id == reader_id)
                )
                visible = await social_reading.visible_notes_for_book(
                    session, reader_id, reader_book
                )
                assert [item.note.id for item in visible] == [note_id]
                matches = await social_reading.same_book_readers(
                    session, reader_id, reader_book, date.today()
                )
                assert len(matches) == 1
                assert matches[0].show_activity == "week"
                assert matches[0].week_active is True
                assert matches[0].today is True
                private_profile = await social_reading.reader_profile_for_book(
                    session, reader_id, author_id, reader_book, date.today()
                )
                assert private_profile is not None
                assert private_profile.current_books == ()
                assert private_profile.finished_books == ()
                assert (
                    await social_reading.report_target(
                        session, reader_id, "note", note_id, "privacy"
                    )
                    == "saved"
                )
                assert (
                    await social_reading.report_target(
                        session, reader_id, "note", note_id, "privacy"
                    )
                    == "duplicate"
                )
                report = await session.scalar(
                    select(SocialReport).where(SocialReport.reporter_id == reader_id)
                )
                assert report is not None
                report_id = report.id
                detail = await social_reading.get_report_detail(session, report_id)
                assert detail is not None
                assert detail.note.text == "A shared reflection"

            async with pool.begin() as session:
                await social_reading.set_book_visibility(session, author_id, "current", "titles")
                await social_reading.set_book_visibility(session, author_id, "finished", "titles")
                reader_book = await session.scalar(
                    select(UserBook).where(UserBook.user_id == reader_id)
                )
                shared_profile = await social_reading.reader_profile_for_book(
                    session, reader_id, author_id, reader_book, date.today()
                )
                assert shared_profile is not None
                assert shared_profile.current_books == ("Shared test book",)
                assert shared_profile.finished_books == ("Finished test book",)

            async with pool.begin() as session:
                assert await social_reading.block_user(session, reader_id, author_id)
                reader_book = await session.scalar(
                    select(UserBook).where(UserBook.user_id == reader_id)
                )
                assert (
                    await social_reading.visible_notes_for_book(session, reader_id, reader_book)
                    == []
                )
                assert (
                    await social_reading.reader_profile_for_book(
                        session, reader_id, author_id, reader_book, date.today()
                    )
                    is None
                )
                assert (
                    await social_reading.report_target(
                        session, reader_id, "profile", author_id, "abuse"
                    )
                    == "invalid"
                )

            async with pool.begin() as session:
                assert await social_reading.moderate_report(
                    session, report_id, moderator_id, "hide_note"
                )
                note = await session.get(ReadingNote, note_id)
                report = await session.get(SocialReport, report_id)
                assert note.status == "hidden"
                assert report.status == "reviewed"
                assert report.reviewed_by == moderator_id
                assert report.reviewed_at is not None
                assert not await social_reading.moderate_report(
                    session, report_id, moderator_id, "dismiss"
                )

            async with pool.begin() as session:
                await session.execute(delete(User).where(User.id == reader_id))
            async with pool() as session:
                assert await session.get(SocialReport, report_id) is None
                assert (
                    await session.scalar(
                        select(SocialBlock.blocker_id).where(SocialBlock.blocker_id == reader_id)
                    )
                    is None
                )

            async with pool.begin() as session:
                await session.execute(delete(User).where(User.id == author_id))
            async with pool() as session:
                detail = await social_reading.get_report_detail(session, report_id)
                assert detail is None
                assert await session.get(ReadingNote, note_id) is None
                assert await session.get(ReadingPrivacySettings, author_id) is None
        finally:
            async with pool.begin() as session:
                await session.execute(
                    delete(User).where(User.id.in_([reader_id, author_id, moderator_id]))
                )
            await engine.dispose()

    asyncio.run(run_test())
