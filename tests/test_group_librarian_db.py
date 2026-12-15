import asyncio
import os
import random
from datetime import date, timedelta

import pytest
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from BOOKzMA.db.models import LibrarianGroup, LibrarianUsageDay
from BOOKzMA.repositories import group_librarian as repo
from BOOKzMA.repositories.users import delete_account

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(
    not TEST_DATABASE_URL,
    reason="TEST_DATABASE_URL must point to a disposable PostgreSQL database",
)


def _ids():
    base = 9_000_000_000_000_000 + random.randrange(1_000_000_000) * 10
    return -(base), -(base + 1)


def test_librarian_group_upsert_lifecycle_and_usage_invariant():
    async def run_test() -> None:
        engine = create_async_engine(TEST_DATABASE_URL)
        pool = async_sessionmaker(engine, expire_on_commit=False)
        chat_id, _ = _ids()
        try:
            async with pool.begin() as session:
                await repo.upsert_group_on_join(
                    session, chat_id=chat_id, chat_type="supergroup", title="گروه تست"
                )
                await repo.upsert_group_on_join(
                    session, chat_id=chat_id, chat_type="supergroup", title="گروه تست ۲"
                )
                group = await repo.get_group(session, chat_id)
                assert group is not None and group.enabled is False
                await repo.update_settings(session, chat_id, enabled=True, rate_profile="calm")
            async with pool.begin() as session:
                await repo.record_usage(
                    session,
                    chat_id,
                    searches=1,
                    searches_with_results=1,
                    result_pages=1,
                    user_id=777,
                    record_user=True,
                )
                await repo.record_usage(session, chat_id, searches=1, empty_searches=1)
                await repo.record_usage(session, chat_id, searches=1, errors=1)
                await repo.record_usage(session, chat_id, blocked_requests=1)
            async with pool() as session:
                row = await session.get(LibrarianUsageDay, (chat_id, date.today()))
                assert row is not None
                assert row.searches == (
                    row.searches_with_results + row.empty_searches + row.errors
                )
                stats = await repo.group_stats(session, chat_id, date.today())
                assert stats["searches_7d"] == 3
                assert stats["unique_users_7d"] == 1
            async with pool.begin() as session:
                await repo.set_removed(session, chat_id)
            async with pool() as session:
                group = await repo.get_group(session, chat_id)
                assert group.lifecycle_status == "removed"
                assert group.enabled is True  # settings preserved
        finally:
            async with pool.begin() as session:
                stmt = delete(LibrarianGroup).where(LibrarianGroup.chat_id == chat_id)
                await session.execute(stmt)
            await engine.dispose()

    asyncio.run(run_test())


def test_librarian_migrate_merges_counters_into_existing_target():
    async def run_test() -> None:
        engine = create_async_engine(TEST_DATABASE_URL)
        pool = async_sessionmaker(engine, expire_on_commit=False)
        old_id, new_id = _ids()
        day = date.today() - timedelta(days=1)
        try:
            async with pool.begin() as session:
                await repo.upsert_group_on_join(session, chat_id=old_id, chat_type="group")
                await repo.upsert_group_on_join(session, chat_id=new_id, chat_type="supergroup")
                await repo.record_usage(
                    session, old_id, day=day, searches=2, searches_with_results=2
                )
                await repo.record_usage(session, new_id, day=day, searches=1, empty_searches=1)
                await repo.observe_topic(session, old_id, 7, name="قدیمی")
                await repo.observe_topic(session, new_id, 7, name="تازه")
            async with pool.begin() as session:
                await repo.migrate_group(session, old_id, new_id)
            async with pool() as session:
                assert await repo.get_group(session, old_id) is None
                row = await session.get(LibrarianUsageDay, (new_id, day))
                assert row is not None and row.searches == 3
                topic = await repo.get_topic(session, new_id, 7)
                assert topic is not None and topic.name == "تازه"
        finally:
            async with pool.begin() as session:
                stmt = delete(LibrarianGroup).where(
                    LibrarianGroup.chat_id.in_([old_id, new_id])
                )
                await session.execute(stmt)
            await engine.dispose()

    asyncio.run(run_test())


def test_librarian_account_deletion_removes_raw_id_rows_but_keeps_aggregates():
    async def run_test() -> None:
        engine = create_async_engine(TEST_DATABASE_URL)
        pool = async_sessionmaker(engine, expire_on_commit=False)
        chat_id, _ = _ids()
        user_id = 8_000_000_000_000_000 + random.randrange(1_000_000_000)
        try:
            async with pool.begin() as session:
                await repo.upsert_group_on_join(session, chat_id=chat_id, chat_type="group")
                await repo.record_usage(
                    session, chat_id, searches=1, searches_with_results=1,
                    user_id=user_id, record_user=True,
                )
                await repo.create_session(
                    session, chat_id=chat_id, thread_id=None,
                    owner_user_id=user_id, query="بوف کور",
                )
            async with pool.begin() as session:
                await delete_account(session, user_id)
                # delete_account only cascades via users FK; librarian cleanup is explicit.
                await repo.delete_user_librarian_data(session, user_id)
            async with pool() as session:
                from BOOKzMA.db.models import LibrarianSearchSession, LibrarianUsageUser

                users_left = await session.scalar(
                    select(LibrarianUsageUser).where(LibrarianUsageUser.user_id == user_id)
                )
                sessions_left = await session.scalars(
                    select(LibrarianSearchSession).where(
                        LibrarianSearchSession.owner_user_id == user_id
                    )
                )
                assert users_left is None
                assert list(sessions_left) == []
                row = await session.get(LibrarianUsageDay, (chat_id, date.today()))
                assert row is not None and row.searches == 1
        finally:
            async with pool.begin() as session:
                stmt = delete(LibrarianGroup).where(LibrarianGroup.chat_id == chat_id)
                await session.execute(stmt)
            await engine.dispose()

    asyncio.run(run_test())
