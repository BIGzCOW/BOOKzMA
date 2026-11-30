import asyncio
import os
import random
from datetime import date

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from BOOKzMA.api import Identity, _create_access_token, create_app
from BOOKzMA.config import Settings
from BOOKzMA.db.models import (
    Badge,
    DeletedAccount,
    MesbakEntry,
    PageLog,
    ReadingLog,
    StreakFreeze,
    User,
    UserBook,
)
from BOOKzMA.repositories.readings import mark_read

BOT_TOKEN = "test-bot-token"
TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")


def test_delete_me_route_is_documented_in_schema():
    settings = Settings(bot_token=SecretStr(BOT_TOKEN))
    schema = create_app(settings, run_bot=False).openapi()

    assert "delete" in schema["paths"]["/api/v1/me"]


def test_export_route_is_documented_in_schema():
    settings = Settings(bot_token=SecretStr(BOT_TOKEN))
    schema = create_app(settings, run_bot=False).openapi()

    assert "get" in schema["paths"]["/api/v1/me/export"]


@pytest.mark.skipif(
    not TEST_DATABASE_URL, reason="TEST_DATABASE_URL must point to a disposable PostgreSQL database"
)
def test_delete_me_removes_account_and_blocks_existing_token():
    async def run_test() -> None:
        engine = create_async_engine(TEST_DATABASE_URL)
        session_pool = async_sessionmaker(engine, expire_on_commit=False)
        user_id = 5_000_000_000_000_000_000 + random.randrange(1_000_000_000)
        settings = Settings(bot_token=SecretStr(BOT_TOKEN), database_url=TEST_DATABASE_URL)
        headers = {
            "Authorization": "Bearer "
            + _create_access_token(Identity(id=user_id, username="reader"), BOT_TOKEN)
        }
        try:
            async with session_pool.begin() as session:
                session.add(User(id=user_id))
                await mark_read(session, user_id, date(2026, 10, 20))

            with TestClient(create_app(settings, run_bot=False, run_migrations=False)) as client:
                assert client.get("/api/v1/me", headers=headers).status_code == 200
                assert client.delete("/api/v1/me", headers=headers).status_code == 204
                # توکن هنوز از نظر امضا معتبر است، ولی حساب حذف شده
                assert client.get("/api/v1/me", headers=headers).status_code == 401

            async with session_pool() as session:
                assert (
                    await session.scalar(
                        select(func.count())
                        .select_from(ReadingLog)
                        .where(ReadingLog.user_id == user_id)
                    )
                    == 0
                )
                assert (
                    await session.scalar(
                        select(func.count()).select_from(User).where(User.id == user_id)
                    )
                    == 0
                )
                tombstone = await session.scalar(
                    select(DeletedAccount.reason).where(DeletedAccount.user_id == user_id)
                )
                assert tombstone is None  # حذف از API بدون دلیل ثبت می‌شود
        finally:
            async with session_pool() as session:
                await session.execute(delete(User).where(User.id == user_id))
                await session.execute(
                    delete(DeletedAccount).where(DeletedAccount.user_id == user_id)
                )
                await session.commit()
            await engine.dispose()

    asyncio.run(run_test())


@pytest.mark.skipif(
    not TEST_DATABASE_URL, reason="TEST_DATABASE_URL must point to a disposable PostgreSQL database"
)
def test_export_my_data_streams_csv_with_real_columns():
    async def run_test() -> None:
        engine = create_async_engine(TEST_DATABASE_URL)
        session_pool = async_sessionmaker(engine, expire_on_commit=False)
        user_id = 6_000_000_000_000_000_000 + random.randrange(1_000_000_000)
        settings = Settings(bot_token=SecretStr(BOT_TOKEN), database_url=TEST_DATABASE_URL)
        headers = {
            "Authorization": "Bearer "
            + _create_access_token(Identity(id=user_id, username="=HYPERLINK(1)"), BOT_TOKEN)
        }
        try:
            async with session_pool.begin() as session:
                session.add(User(id=user_id))
                await mark_read(session, user_id, date(2026, 10, 20))
                session.add(
                    Badge(user_id=user_id, code="first_read", awarded_day=date(2026, 10, 20))
                )
                session.add(
                    StreakFreeze(user_id=user_id, kind="earned", quantity=1, day=date(2026, 10, 21))
                )
                session.add(
                    MesbakEntry(user_id=user_id, day=date(2026, 10, 22), slot=1, daily_goal=1)
                )
                book = UserBook(user_id=user_id, title="کتاب آزمایشی")
                session.add(book)
                await session.flush()
                session.add(
                    PageLog(
                        user_book_id=book.id,
                        day=date(2026, 10, 23),
                        pages_read=12,
                        source_message_id=123456,
                    )
                )

            with TestClient(create_app(settings, run_bot=False, run_migrations=False)) as client:
                response = client.get("/api/v1/me/export", headers=headers)
                assert response.status_code == 200
                assert response.headers["content-type"].startswith("text/csv")
                body = response.text
                assert "# Reading Log" in body
                assert "2026-10-20" in body
                assert "first_read" in body
                assert "# Page Logs" in body
                # CSV formula injection is neutralized for the user-controlled username.
                assert "'=HYPERLINK(1)" in body

            async with session_pool() as session:
                await session.execute(delete(User).where(User.id == user_id))
                await session.commit()
        finally:
            async with session_pool() as session:
                await session.execute(delete(User).where(User.id == user_id))
                await session.commit()
            await engine.dispose()

    asyncio.run(run_test())
