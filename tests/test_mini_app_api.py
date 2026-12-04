import asyncio
import hashlib
import hmac
import json
import os
import random
import time
from datetime import date
from urllib.parse import urlencode

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from BOOKzMA.api import Identity, _create_access_token, create_app
from BOOKzMA.config import Settings
from BOOKzMA.db.models import BuddyPair, User
from BOOKzMA.repositories import books as books_repo

BOT_TOKEN = "test-bot-token"
TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")


def _signed_init_data(auth_date: int | None = None) -> str:
    values = {
        "auth_date": str(auth_date or int(time.time())),
        "user": json.dumps({"id": 12345, "username": "reader"}, separators=(",", ":")),
    }
    data_check_string = "\n".join(f"{key}={value}" for key, value in sorted(values.items()))
    secret_key = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
    values["hash"] = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()
    return urlencode(values)


def _auth_headers(user_id: int) -> dict[str, str]:
    token = _create_access_token(Identity(id=user_id, username="reader"), BOT_TOKEN)
    return {"Authorization": "Bearer " + token}


def _settings() -> Settings:
    return Settings(bot_token=SecretStr(BOT_TOKEN))


def _client() -> TestClient:
    return TestClient(create_app(_settings(), run_bot=False, run_migrations=False))


def test_mini_app_routes_are_documented_in_schema():
    schema = create_app(_settings(), run_bot=False).openapi()
    for path in (
        "/api/v1/me/stats",
        "/api/v1/me/badges",
        "/api/v1/me/leaderboard",
        "/api/v1/me/reading",
        "/api/v1/me/library",
        "/api/v1/me/library/{book_id}/pages",
        "/api/v1/me/catalog/search",
        "/api/v1/me/insights/card",
        "/api/v1/me/mesbak/profile",
        "/api/v1/me/buddies",
        "/api/v1/me/support/tickets",
    ):
        assert path in schema["paths"], path


def test_auth_issues_token_and_rejects_tampered_or_expired():
    with _client() as client:
        ok = client.post("/api/v1/auth/telegram", json={"init_data": _signed_init_data()})
        tampered = client.post(
            "/api/v1/auth/telegram",
            json={"init_data": _signed_init_data().replace("reader", "attacker")},
        )
        expired = client.post(
            "/api/v1/auth/telegram",
            json={"init_data": _signed_init_data(int(time.time()) - 90_000)},
        )
    assert ok.status_code == 200
    assert ok.json()["token_type"] == "bearer"
    assert tampered.status_code == 401
    assert expired.status_code == 401


def test_mini_app_endpoints_require_authentication():
    with _client() as client:
        for path in ("/api/v1/me/stats", "/api/v1/me/library", "/api/v1/me/reading"):
            assert client.get(path).status_code == 401


def test_security_headers_present():
    with _client() as client:
        response = client.get("/health")
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert "default-src 'self'" in response.headers["Content-Security-Policy"]


def test_auth_endpoint_rate_limited_by_ip():
    with _client() as client:
        statuses = [
            client.post(
                "/api/v1/auth/telegram", json={"init_data": _signed_init_data()}
            ).status_code
            for _ in range(11)
        ]
    assert statuses[:10] == [200] * 10
    assert statuses[10] == 429


def test_static_mini_app_is_served():
    with _client() as client:
        response = client.get("/app/")
    assert response.status_code == 200
    assert "telegram-web-app.js" in response.text


@pytest.mark.skipif(
    not TEST_DATABASE_URL, reason="TEST_DATABASE_URL must point to a disposable PostgreSQL database"
)
def test_rate_limited_endpoint_returns_429_per_user():
    async def run_test() -> None:
        engine = create_async_engine(TEST_DATABASE_URL)
        session_pool = async_sessionmaker(engine, expire_on_commit=False)
        user_id = 7_400_000_000_000_000_000 + random.randrange(1_000_000_000)
        settings = Settings(bot_token=SecretStr(BOT_TOKEN), database_url=TEST_DATABASE_URL)
        headers = _auth_headers(user_id)
        try:
            async with session_pool.begin() as session:
                session.add(User(id=user_id))
            with TestClient(create_app(settings, run_bot=False, run_migrations=False)) as client:
                statuses = [
                    client.get("/api/v1/me", headers=headers).status_code for _ in range(61)
                ]
            assert statuses[:60] == [200] * 60
            assert statuses[60] == 429
        finally:
            async with session_pool() as session:
                await session.execute(delete(User).where(User.id == user_id))
                await session.commit()
            await engine.dispose()

    asyncio.run(run_test())


@pytest.mark.skipif(
    not TEST_DATABASE_URL, reason="TEST_DATABASE_URL must point to a disposable PostgreSQL database"
)
def test_library_crud_and_page_logging_idempotency():
    async def run_test() -> None:
        engine = create_async_engine(TEST_DATABASE_URL)
        session_pool = async_sessionmaker(engine, expire_on_commit=False)
        user_id = 7_000_000_000_000_000_000 + random.randrange(1_000_000_000)
        other_id = user_id + 1
        settings = Settings(bot_token=SecretStr(BOT_TOKEN), database_url=TEST_DATABASE_URL)
        headers = _auth_headers(user_id)
        try:
            async with session_pool.begin() as session:
                session.add(User(id=user_id))
                session.add(User(id=other_id))

            with TestClient(create_app(settings, run_bot=False, run_migrations=False)) as client:
                created = client.post(
                    "/api/v1/me/library",
                    json={"title": "کتاب آزمایشی", "total_pages": 100},
                    headers=headers,
                )
                assert created.status_code == 201
                book_id = created.json()["id"]

                listed = client.get("/api/v1/me/library", headers=headers)
                assert listed.status_code == 200
                assert any(b["id"] == book_id for b in listed.json())

                # cross-user access is denied
                other_headers = _auth_headers(other_id)
                assert client.get(
                    f"/api/v1/me/library/{book_id}", headers=other_headers
                ).status_code == 404

                key = "idempotency-key-0001"
                first = client.post(
                    f"/api/v1/me/library/{book_id}/pages",
                    json={"pages_read": 10, "idempotency_key": key},
                    headers=headers,
                )
                assert first.status_code == 200
                assert first.json()["status"] == "ok"
                source_message_id = first.json()["source_message_id"]

                retry = client.post(
                    f"/api/v1/me/library/{book_id}/pages",
                    json={"pages_read": 10, "idempotency_key": key},
                    headers=headers,
                )
                assert retry.status_code == 200
                assert retry.json()["status"] == "duplicate"
                assert retry.json()["source_message_id"] == source_message_id
                assert retry.json()["progress"]["pages_read"] == 10

                other_key = client.post(
                    f"/api/v1/me/library/{book_id}/pages",
                    json={"pages_read": 5, "idempotency_key": "idempotency-key-0002"},
                    headers=headers,
                )
                assert other_key.status_code == 200
                assert other_key.json()["progress"]["pages_read"] == 15

                over = client.post(
                    f"/api/v1/me/library/{book_id}/pages",
                    json={"pages_read": 1000, "idempotency_key": "idempotency-key-0003"},
                    headers=headers,
                )
                assert over.status_code == 409

                updated = client.put(
                    f"/api/v1/me/library/{book_id}",
                    json={"note": "یادداشت"},
                    headers=headers,
                )
                assert updated.status_code == 200
                assert updated.json()["note"] == "یادداشت"

                assert client.post(
                    f"/api/v1/me/library/{book_id}/archive", headers=headers
                ).status_code == 204
                assert client.post(
                    f"/api/v1/me/library/{book_id}/restore", headers=headers
                ).status_code == 204

                stats = client.get("/api/v1/me/stats", headers=headers)
                assert stats.status_code == 200
                assert stats.json()["pages_read"] == 15
        finally:
            async with session_pool() as session:
                await session.execute(delete(User).where(User.id.in_([user_id, other_id])))
                await session.commit()
            await engine.dispose()

    asyncio.run(run_test())


@pytest.mark.skipif(
    not TEST_DATABASE_URL, reason="TEST_DATABASE_URL must point to a disposable PostgreSQL database"
)
def test_weekly_card_returns_png_or_rate_limited():
    async def run_test() -> None:
        engine = create_async_engine(TEST_DATABASE_URL)
        session_pool = async_sessionmaker(engine, expire_on_commit=False)
        user_id = 7_100_000_000_000_000_000 + random.randrange(1_000_000_000)
        settings = Settings(bot_token=SecretStr(BOT_TOKEN), database_url=TEST_DATABASE_URL)
        headers = _auth_headers(user_id)
        try:
            async with session_pool.begin() as session:
                session.add(User(id=user_id))
            with TestClient(create_app(settings, run_bot=False, run_migrations=False)) as client:
                response = client.get("/api/v1/me/insights/card", headers=headers)
            assert response.status_code in (200, 429)
            if response.status_code == 200:
                assert response.headers["content-type"] == "image/png"
        finally:
            async with session_pool() as session:
                await session.execute(delete(User).where(User.id == user_id))
                await session.commit()
            await engine.dispose()

    asyncio.run(run_test())


@pytest.mark.skipif(
    not TEST_DATABASE_URL, reason="TEST_DATABASE_URL must point to a disposable PostgreSQL database"
)
def test_support_tickets_hide_message_bodies_and_enforce_ownership():
    async def run_test() -> None:
        engine = create_async_engine(TEST_DATABASE_URL)
        session_pool = async_sessionmaker(engine, expire_on_commit=False)
        user_id = 7_200_000_000_000_000_000 + random.randrange(1_000_000_000)
        other_id = user_id + 1
        settings = Settings(bot_token=SecretStr(BOT_TOKEN), database_url=TEST_DATABASE_URL)
        headers = _auth_headers(user_id)
        try:
            async with session_pool.begin() as session:
                session.add(User(id=user_id))
                session.add(User(id=other_id))
            with TestClient(create_app(settings, run_bot=False, run_migrations=False)) as client:
                created = client.post(
                    "/api/v1/me/support/tickets", json={"category": "bug"}, headers=headers
                )
                assert created.status_code == 201
                ticket_id = created.json()["id"]
                listed = client.get("/api/v1/me/support/tickets", headers=headers)
                assert any(t["id"] == ticket_id for t in listed.json())
                detail = client.get(f"/api/v1/me/support/tickets/{ticket_id}", headers=headers)
                assert detail.status_code == 200
                assert detail.json()["message_count"] == 0
                assert "messages" not in detail.json()
                assert client.get(
                    f"/api/v1/me/support/tickets/{ticket_id}", headers=_auth_headers(other_id)
                ).status_code == 404
        finally:
            async with session_pool() as session:
                await session.execute(delete(User).where(User.id.in_([user_id, other_id])))
                await session.commit()
            await engine.dispose()

    asyncio.run(run_test())


@pytest.mark.skipif(
    not TEST_DATABASE_URL, reason="TEST_DATABASE_URL must point to a disposable PostgreSQL database"
)
def test_account_deletion_tombstone_blocks_token():
    async def run_test() -> None:
        engine = create_async_engine(TEST_DATABASE_URL)
        session_pool = async_sessionmaker(engine, expire_on_commit=False)
        user_id = 7_300_000_000_000_000_000 + random.randrange(1_000_000_000)
        settings = Settings(bot_token=SecretStr(BOT_TOKEN), database_url=TEST_DATABASE_URL)
        headers = _auth_headers(user_id)
        try:
            async with session_pool.begin() as session:
                session.add(User(id=user_id))
            with TestClient(create_app(settings, run_bot=False, run_migrations=False)) as client:
                assert client.get("/api/v1/me", headers=headers).status_code == 200
                assert client.delete("/api/v1/me", headers=headers).status_code == 204
                assert client.get("/api/v1/me", headers=headers).status_code == 401
        finally:
            async with session_pool() as session:
                await session.execute(delete(User).where(User.id == user_id))
                await session.commit()
            await engine.dispose()

    asyncio.run(run_test())

@pytest.mark.skipif(
    not TEST_DATABASE_URL, reason="TEST_DATABASE_URL must point to a disposable PostgreSQL database"
)
def test_catalog_search_returns_503_without_meilisearch():
    async def run_test() -> None:
        engine = create_async_engine(TEST_DATABASE_URL)
        session_pool = async_sessionmaker(engine, expire_on_commit=False)
        user_id = 7_950_000_000_000_000_000 + random.randrange(1_000_000_000)
        settings = Settings(bot_token=SecretStr(BOT_TOKEN), database_url=TEST_DATABASE_URL)
        headers = _auth_headers(user_id)
        try:
            async with session_pool.begin() as session:
                session.add(User(id=user_id))
            with TestClient(create_app(settings, run_bot=False, run_migrations=False)) as client:
                response = client.get(
                    "/api/v1/me/catalog/search?q=book", headers=headers
                )
            # No Meilisearch configured in tests -> 503 Service Unavailable.
            assert response.status_code == 503
        finally:
            async with session_pool() as session:
                await session.execute(delete(User).where(User.id == user_id))
                await session.commit()
            await engine.dispose()

    asyncio.run(run_test())


@pytest.mark.skipif(
    not TEST_DATABASE_URL, reason="TEST_DATABASE_URL must point to a disposable PostgreSQL database"
)
def test_leaderboard_and_badges_endpoints():
    async def run_test() -> None:
        engine = create_async_engine(TEST_DATABASE_URL)
        session_pool = async_sessionmaker(engine, expire_on_commit=False)
        user_id = 7_500_000_000_000_000_000 + random.randrange(1_000_000_000)
        settings = Settings(bot_token=SecretStr(BOT_TOKEN), database_url=TEST_DATABASE_URL)
        headers = _auth_headers(user_id)
        try:
            async with session_pool.begin() as session:
                session.add(User(id=user_id, display_name="خواننده"))
            with TestClient(create_app(settings, run_bot=False, run_migrations=False)) as client:
                board = client.get("/api/v1/me/leaderboard", headers=headers)
                assert board.status_code == 200
                body = board.json()
                assert "entries" in body and "my_rank" in body
                assert all("rank" in e and "streak" in e for e in body["entries"])
                badges = client.get("/api/v1/me/badges", headers=headers)
                assert badges.status_code == 200
                assert isinstance(badges.json(), list)
        finally:
            async with session_pool() as session:
                await session.execute(delete(User).where(User.id == user_id))
                await session.commit()
            await engine.dispose()

    asyncio.run(run_test())


@pytest.mark.skipif(
    not TEST_DATABASE_URL, reason="TEST_DATABASE_URL must point to a disposable PostgreSQL database"
)
def test_page_log_idempotency_same_key_different_pages_is_duplicate():
    async def run_test() -> None:
        engine = create_async_engine(TEST_DATABASE_URL)
        session_pool = async_sessionmaker(engine, expire_on_commit=False)
        user_id = 7_600_000_000_000_000_000 + random.randrange(1_000_000_000)
        settings = Settings(bot_token=SecretStr(BOT_TOKEN), database_url=TEST_DATABASE_URL)
        headers = _auth_headers(user_id)
        try:
            async with session_pool.begin() as session:
                session.add(User(id=user_id))
            with TestClient(create_app(settings, run_bot=False, run_migrations=False)) as client:
                book_id = client.post(
                    "/api/v1/me/library",
                    json={"title": "کتاب", "total_pages": 100},
                    headers=headers,
                ).json()["id"]
                key = "same-key-0001"
                first = client.post(
                    f"/api/v1/me/library/{book_id}/pages",
                    json={"pages_read": 10, "idempotency_key": key},
                    headers=headers,
                ).json()
                # Same key, different page count -> still duplicate, first wins (no double count).
                retry = client.post(
                    f"/api/v1/me/library/{book_id}/pages",
                    json={"pages_read": 999, "idempotency_key": key},
                    headers=headers,
                ).json()
                assert first["status"] == "ok"
                assert retry["status"] == "duplicate"
                assert retry["progress"]["pages_read"] == 10
        finally:
            async with session_pool() as session:
                await session.execute(delete(User).where(User.id == user_id))
                await session.commit()
            await engine.dispose()

    asyncio.run(run_test())


@pytest.mark.skipif(
    not TEST_DATABASE_URL, reason="TEST_DATABASE_URL must point to a disposable PostgreSQL database"
)
def test_concurrent_same_idempotency_key_counts_once():
    async def run_test() -> None:
        engine = create_async_engine(TEST_DATABASE_URL)
        session_pool = async_sessionmaker(engine, expire_on_commit=False)
        user_id = 7_700_000_000_000_000_000 + random.randrange(1_000_000_000)
        try:
            async with session_pool.begin() as session:
                session.add(User(id=user_id))
                book = await books_repo.add(session, user_id, "کتاب هم‌زمان", None, 100)
                book_id = book[1].id
            source_message_id = 123456789012345
            day = date(2026, 3, 2)

            async def log_once() -> str:
                async with session_pool() as session:
                    result = await books_repo.log_pages(
                        session, user_id, book_id, day, 5, source_message_id
                    )
                    await session.commit()
                    return result.status

            statuses = await asyncio.gather(log_once(), log_once())
            assert sorted(statuses) == ["duplicate", "ok"]
            async with session_pool() as session:
                progress = await books_repo.get_progress(session, user_id, book_id)
                assert progress.pages_read == 5
        finally:
            async with session_pool() as session:
                await session.execute(delete(User).where(User.id == user_id))
                await session.commit()
            await engine.dispose()

    asyncio.run(run_test())


@pytest.mark.skipif(
    not TEST_DATABASE_URL, reason="TEST_DATABASE_URL must point to a disposable PostgreSQL database"
)
def test_mesbak_configure_record_and_reminders():
    async def run_test() -> None:
        engine = create_async_engine(TEST_DATABASE_URL)
        session_pool = async_sessionmaker(engine, expire_on_commit=False)
        user_id = 7_800_000_000_000_000_000 + random.randrange(1_000_000_000)
        settings = Settings(bot_token=SecretStr(BOT_TOKEN), database_url=TEST_DATABASE_URL)
        headers = _auth_headers(user_id)
        try:
            async with session_pool.begin() as session:
                session.add(User(id=user_id))
            with TestClient(create_app(settings, run_bot=False, run_migrations=False)) as client:
                cfg = client.post(
                    "/api/v1/me/mesbak/profile",
                    json={"daily_goal": 2, "times": ["08:00", "20:00"]},
                    headers=headers,
                )
                assert cfg.status_code == 200
                rec = client.post(
                    "/api/v1/me/mesbak/entries", json={"slot": 1}, headers=headers
                )
                assert rec.status_code == 200
                assert rec.json()["status"] in ("ok", "duplicate")
                reminders = client.get("/api/v1/me/mesbak/reminders", headers=headers)
                assert reminders.status_code == 200
                assert len(reminders.json()) == 2
                deleted = client.delete("/api/v1/me/mesbak/reminders/1", headers=headers)
                assert deleted.status_code == 204
        finally:
            async with session_pool() as session:
                await session.execute(delete(User).where(User.id == user_id))
                await session.commit()
            await engine.dispose()

    asyncio.run(run_test())


@pytest.mark.skipif(
    not TEST_DATABASE_URL, reason="TEST_DATABASE_URL must point to a disposable PostgreSQL database"
)
def test_buddies_list_end_and_cross_user_isolation():
    async def run_test() -> None:
        engine = create_async_engine(TEST_DATABASE_URL)
        session_pool = async_sessionmaker(engine, expire_on_commit=False)
        user_id = 7_900_000_000_000_000_000 + random.randrange(1_000_000_000)
        other_id = user_id + 1
        settings = Settings(bot_token=SecretStr(BOT_TOKEN), database_url=TEST_DATABASE_URL)
        headers = _auth_headers(user_id)
        try:
            async with session_pool.begin() as session:
                session.add(User(id=user_id))
                session.add(User(id=other_id))
                pair = BuddyPair(user_a=min(user_id, other_id), user_b=max(user_id, other_id))
                session.add(pair)
                await session.flush()
                pair_id = pair.id
            with TestClient(create_app(settings, run_bot=False, run_migrations=False)) as client:
                listed = client.get("/api/v1/me/buddies", headers=headers)
                assert listed.status_code == 200
                assert any(p["pair_id"] == pair_id for p in listed.json())
                # A third party cannot end this pair.
                stranger = 7_900_000_000_000_000_001 + random.randrange(1_000_000)
                assert client.delete(
                    f"/api/v1/me/buddies/{pair_id}", headers=_auth_headers(stranger)
                ).status_code == 404
                assert client.delete(
                    f"/api/v1/me/buddies/{pair_id}", headers=headers
                ).status_code == 204
        finally:
            async with session_pool() as session:
                await session.execute(delete(User).where(User.id.in_([user_id, other_id])))
                await session.commit()
            await engine.dispose()

    asyncio.run(run_test())
