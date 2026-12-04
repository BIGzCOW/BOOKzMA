import hashlib
import hmac
import json
import logging
import asyncio
import time as time_module
from contextlib import asynccontextmanager
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from typing import AsyncIterator
from urllib.parse import parse_qsl
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import jwt
from alembic import command
from alembic.config import Config
from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from aiogram.client.session.base import BaseSession
from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from io import StringIO
import csv

from BOOKzMA.bot import start_bot
from BOOKzMA.config import Settings
from BOOKzMA.constants import MAX_BOOK_NOTE_LENGTH, MAX_BOOK_PAGES, STREAK_LEADERBOARD_LIMIT
from BOOKzMA.db.session import create_session_pool
from BOOKzMA.repositories import badges as badges_repo
from BOOKzMA.repositories import book_catalog, books, buddy, mesbak, readings, reminders, support
from BOOKzMA.repositories import streak_freezes, users
from BOOKzMA.services import books as books_service
from BOOKzMA.services import badges as badges_service
from BOOKzMA.services import insights
from BOOKzMA.services.meilisearch import MeilisearchClient, MeilisearchUnavailable
from BOOKzMA.services.reading_registration import register_reading
from BOOKzMA.services.streak import displayed_streak, longest_streak, weekly_summary, compute_streak
from BOOKzMA.services.calendar import week_start_saturday
from BOOKzMA.services.streak_freezes import on_read
from BOOKzMA.utils import local_today
from BOOKzMA.logging_config import setup_logging
from BOOKzMA.db.models import (
    ReadingLog,
    Reminder,
    StreakFreeze,
    Badge,
    MesbakEntry,
    MesbakReminder,
    PageLog,
    SupportTicket,
    UserBook,
)

log = logging.getLogger(__name__)
ACCESS_TOKEN_TTL = timedelta(hours=1)
INIT_DATA_MAX_AGE = timedelta(days=1)
bearer_scheme = HTTPBearer(auto_error=False)


class TelegramAuthRequest(BaseModel):
    init_data: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class UserResponse(BaseModel):
    id: int
    username: str | None
    timezone: str


class DayResponse(BaseModel):
    date: date
    read: bool


class WeeklySummaryResponse(BaseModel):
    start: date
    end: date
    days_read: int
    streak: int
    longest_streak: int
    days: list[DayResponse]


class ReadResponse(BaseModel):
    created: bool
    summary: WeeklySummaryResponse


class ReminderCreate(BaseModel):
    time: time


class ReminderResponse(BaseModel):
    id: int
    time: time


class TimezoneUpdate(BaseModel):
    timezone: str


class Identity(BaseModel):
    id: int
    username: str | None = None


class BookCreate(BaseModel):
    title: str
    author: str | None = None
    total_pages: int | None = Field(default=None, ge=1, le=MAX_BOOK_PAGES)
    catalog_message_id: int | None = None


class BookUpdate(BaseModel):
    title: str | None = None
    author: str | None = None
    note: str | None = None
    total_pages: int | None = Field(default=None, ge=1, le=MAX_BOOK_PAGES)


class PageLogCreate(BaseModel):
    pages_read: int = Field(ge=1, le=MAX_BOOK_PAGES)
    day: date | None = None
    idempotency_key: str = Field(min_length=8, max_length=64)


class MesbakConfigure(BaseModel):
    daily_goal: int = Field(ge=1, le=5)
    times: list[time] = Field(min_length=1, max_length=5)


class MesbakEntryCreate(BaseModel):
    slot: int = Field(ge=1, le=5)
    day: date | None = None


class MesbakReminderSet(BaseModel):
    slot: int = Field(ge=1, le=5)
    time: time


class SupportTicketCreate(BaseModel):
    category: str | None = Field(default=None, max_length=32)


class FixedWindowRateLimiter:
    """Per-process fixed-window counter (D-04/D-10); no Redis (AGENTS.md hard rule)."""

    def __init__(self) -> None:
        self._hits: dict[tuple[str, int, int], int] = {}

    def allow(self, bucket: str, limit: int, window_seconds: int) -> bool:
        window = int(time_module.time() // window_seconds)
        key = (bucket, window, limit)
        count = self._hits.get(key, 0)
        if count >= limit:
            return False
        self._hits[key] = count + 1
        if len(self._hits) > 10_000:
            self._prune(window)
        return True

    def _prune(self, current_window: int) -> None:
        stale = [key for key in self._hits if key[1] < current_window - 1]
        for key in stale:
            del self._hits[key]


class SimpleTTLCache:
    """In-memory TTL cache for leaderboard (no Redis per AGENTS.md)."""

    def __init__(self, ttl_seconds: int = 60) -> None:
        self._cache: dict[str, tuple[float, object]] = {}
        self._ttl = ttl_seconds

    def get(self, key: str) -> object | None:
        entry = self._cache.get(key)
        if entry is None:
            return None
        expires_at, value = entry
        if time_module.time() > expires_at:
            del self._cache[key]
            return None
        return value

    def set(self, key: str, value: object) -> None:
        self._cache[key] = (time_module.time() + self._ttl, value)
        if len(self._cache) > 1000:
            self._prune()

    def _prune(self) -> None:
        now = time_module.time()
        stale = [k for k, (exp, _) in self._cache.items() if exp <= now]
        for k in stale:
            del self._cache[k]


leaderboard_cache = SimpleTTLCache(ttl_seconds=60)


def _verify_init_data(init_data: str, bot_token: str) -> Identity:
    pairs = parse_qsl(init_data, keep_blank_values=True)
    values = dict(pairs)
    if len(values) != len(pairs) or "hash" not in values:
        raise ValueError("Invalid Telegram init data")

    received_hash = values.pop("hash")
    data_check_string = "\n".join(f"{key}={value}" for key, value in sorted(values.items()))
    secret_key = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    calculated_hash = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(calculated_hash, received_hash):
        raise ValueError("Invalid Telegram init data")

    try:
        auth_date = datetime.fromtimestamp(int(values["auth_date"]), tz=timezone.utc)
        age = datetime.now(timezone.utc) - auth_date
        if age < timedelta(seconds=-30) or age > INIT_DATA_MAX_AGE:
            raise ValueError("Expired Telegram init data")
        user_data = json.loads(values["user"])
        user_id = user_data["id"]
        if isinstance(user_id, bool) or not isinstance(user_id, int):
            raise ValueError("Invalid Telegram user")
        username = user_data.get("username")
        if username is not None and not isinstance(username, str):
            username = None
        return Identity(id=user_id, username=username)
    except (KeyError, TypeError, ValueError, OverflowError, OSError, json.JSONDecodeError) as exc:
        raise ValueError("Invalid Telegram init data") from exc


def _token_secret(bot_token: str) -> bytes:
    return hmac.new(bot_token.encode(), b"BOOKzMA API access token v1", hashlib.sha256).digest()


def _create_access_token(identity: Identity, bot_token: str) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode(
        {
            "sub": str(identity.id),
            "username": identity.username,
            "iat": now,
            "exp": now + ACCESS_TOKEN_TTL,
        },
        _token_secret(bot_token),
        algorithm="HS256",
    )


def _decode_access_token(token: str, bot_token: str) -> Identity:
    payload = jwt.decode(token, _token_secret(bot_token), algorithms=["HS256"])
    subject = payload.get("sub")
    if not isinstance(subject, str) or not subject.isdecimal():
        raise jwt.InvalidTokenError("Invalid subject")
    username = payload.get("username")
    return Identity(id=int(subject), username=username if isinstance(username, str) else None)


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    pool: async_sessionmaker[AsyncSession] = request.app.state.session_pool
    async with pool() as session:
        yield session


async def require_identity(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> Identity:
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token")
    token = credentials.credentials
    bot_token = request.app.state.settings.bot_token.get_secret_value()
    try:
        return _decode_access_token(token, bot_token)
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired bearer token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


async def _load_user(session: AsyncSession, identity: Identity):
    if await users.is_deleted(session, identity.id):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Account deleted")
    user = await users.get_or_create(session, identity.id, identity.username)
    await session.commit()
    return user


async def _get_weekly_summary(session: AsyncSession, user_id: int, tz_name: str):
    today = local_today(tz_name)
    days = await readings.get_days(session, user_id)
    frozen_days = await streak_freezes.used_days(session, user_id)
    summary = weekly_summary(days, today, frozen_days)
    summary["longest_streak"] = longest_streak(days, frozen_days)
    return summary


def _upgrade_database(database_url: str) -> None:
    project_root = Path(__file__).resolve().parents[2]
    config = Config(str(project_root / "alembic.ini"))
    config.attributes["database_url"] = database_url
    command.upgrade(config, "head")


@asynccontextmanager
async def _lifespan(app: FastAPI):
    settings: Settings = app.state.settings
    log_level = settings.log_level if hasattr(settings, "log_level") else "INFO"
    setup_logging(log_level)
    if app.state.run_migrations:
        await asyncio.to_thread(_upgrade_database, settings.database_url)
        log.info("database migrations are up to date")
    engine, session_pool = create_session_pool(settings.database_url)
    app.state.engine = engine
    app.state.session_pool = session_pool
    bot = None
    tasks = []
    catalog_search_client = None
    if settings.meili_url is not None and settings.meili_api_key is not None:
        catalog_search_client = MeilisearchClient(
            str(settings.meili_url),
            settings.meili_api_key.get_secret_value(),
            settings.meili_index_name,
            timeout=settings.meili_timeout_seconds,
            matching_strategy=settings.meili_matching_strategy,
        )
    app.state.catalog_search_client = catalog_search_client
    try:
        if app.state.run_bot:
            bot, tasks = await start_bot(
                settings,
                session_pool,
                bot_session=app.state.bot_session,
                catalog_search_client=catalog_search_client,
            )
        yield
    finally:
        log.info("shutting down application")
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        if bot is not None:
            await bot.session.close()
        if catalog_search_client is not None:
            await catalog_search_client.aclose()
        await engine.dispose()
        log.info("application shutdown complete")


def create_app(
    settings: Settings | None = None,
    run_bot: bool = True,
    run_migrations: bool = True,
    bot_session: BaseSession | None = None,
) -> FastAPI:
    app = FastAPI(title="BOOKzMA API", version="1.3.1", lifespan=_lifespan)
    app.state.settings = settings or Settings()
    app.state.run_bot = run_bot
    app.state.run_migrations = run_migrations
    app.state.bot_session = bot_session
    origins = [
        origin.strip() for origin in app.state.settings.web_origins.split(",") if origin.strip()
    ]
    if origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_methods=["GET", "POST", "PUT", "DELETE"],
            allow_headers=["Authorization", "Content-Type"],
        )

    limiter = FixedWindowRateLimiter()
    app.state.rate_limiter = limiter

    def rate_limit(bucket: str, limit: int, window_seconds: int = 60):
        async def dependency(
            request: Request, identity: Identity = Depends(require_identity)
        ) -> None:
            request.state.identity = identity
            if not limiter.allow(f"{bucket}:user:{identity.id}", limit, window_seconds):
                retry_after = window_seconds - (int(time_module.time()) % window_seconds)
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Rate limit exceeded",
                    headers={"Retry-After": str(retry_after)},
                )

        return dependency

    def rate_limit_ip(bucket: str, limit: int, window_seconds: int = 60):
        async def dependency(request: Request) -> None:
            client_ip = request.client.host if request.client else "unknown"
            if not limiter.allow(f"{bucket}:ip:{client_ip}", limit, window_seconds):
                retry_after = window_seconds - (int(time_module.time()) % window_seconds)
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Rate limit exceeded",
                    headers={"Retry-After": str(retry_after)},
                )

        return dependency

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self' https://telegram.org; "
            "connect-src 'self' https://telegram.org; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data:; font-src 'self' https://telegram.org data:; "
            "worker-src 'self'; frame-ancestors 'none'"
        )
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    static_dir = Path(__file__).resolve().parent / "static"
    if static_dir.is_dir():
        app.mount("/app", StaticFiles(directory=str(static_dir), html=True), name="mini_app")

    @app.get("/health", tags=["system"])
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/health/ready", tags=["system"])
    async def health_ready(request: Request) -> dict[str, str | bool]:
        pool: async_sessionmaker[AsyncSession] = request.app.state.session_pool
        db_ok = False
        try:
            async with pool() as session:
                await session.execute("SELECT 1")
            db_ok = True
        except Exception:
            pass
        return {"status": "ok", "database": db_ok}

    @app.post("/api/v1/auth/telegram", response_model=TokenResponse, tags=["auth"])
    async def telegram_auth(
        payload: TelegramAuthRequest,
        _: None = Depends(rate_limit_ip("auth", 10)),
    ) -> TokenResponse:
        token_value = app.state.settings.bot_token.get_secret_value()
        try:
            identity = _verify_init_data(payload.init_data, token_value)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid Telegram init data"
            ) from exc
        return TokenResponse(
            access_token=_create_access_token(identity, token_value),
            expires_in=int(ACCESS_TOKEN_TTL.total_seconds()),
        )

    @app.get("/api/v1/me", response_model=UserResponse, tags=["account"])
    async def get_me(
        identity: Identity = Depends(require_identity),
        session: AsyncSession = Depends(get_session),
        _: None = Depends(rate_limit("me", 60)),
    ) -> UserResponse:
        user = await _load_user(session, identity)
        return UserResponse(id=user.id, username=user.username, timezone=user.timezone)

    @app.put("/api/v1/me/timezone", response_model=UserResponse, tags=["account"])
    async def update_timezone(
        payload: TimezoneUpdate,
        identity: Identity = Depends(require_identity),
        session: AsyncSession = Depends(get_session),
        _: None = Depends(rate_limit("timezone", 10)),
    ) -> UserResponse:
        try:
            ZoneInfo(payload.timezone)
        except ZoneInfoNotFoundError as exc:
            raise HTTPException(status_code=422, detail="Unknown timezone") from exc
        user = await _load_user(session, identity)
        await users.set_timezone(session, user.id, payload.timezone)
        await session.commit()
        return UserResponse(id=user.id, username=user.username, timezone=payload.timezone)

    @app.get(
        "/api/v1/me/weekly-summary",
        response_model=WeeklySummaryResponse,
        tags=["reading"],
    )
    async def get_weekly_summary(
        identity: Identity = Depends(require_identity),
        session: AsyncSession = Depends(get_session),
        _: None = Depends(rate_limit("weekly", 30)),
    ) -> WeeklySummaryResponse:
        user = await _load_user(session, identity)
        return WeeklySummaryResponse(**await _get_weekly_summary(session, user.id, user.timezone))

    @app.post("/api/v1/me/read", response_model=ReadResponse, tags=["reading"])
    async def mark_read_today(
        identity: Identity = Depends(require_identity),
        session: AsyncSession = Depends(get_session),
        _: None = Depends(rate_limit("read", 30)),
    ) -> ReadResponse:
        user = await _load_user(session, identity)
        today = local_today(user.timezone)
        created = await readings.mark_read(session, user.id, today)
        if created:
            await on_read(session, user.id, today)
        await session.commit()
        return ReadResponse(
            created=created,
            summary=WeeklySummaryResponse(
                **await _get_weekly_summary(session, user.id, user.timezone)
            ),
        )

    @app.get("/api/v1/me/reminders", response_model=list[ReminderResponse], tags=["reminders"])
    async def list_reminders(
        identity: Identity = Depends(require_identity),
        session: AsyncSession = Depends(get_session),
        _: None = Depends(rate_limit("reminders", 60)),
    ) -> list[ReminderResponse]:
        user = await _load_user(session, identity)
        records = await reminders.list_for_user(session, user.id)
        return [ReminderResponse(id=item.id, time=item.remind_at) for item in records]

    @app.post(
        "/api/v1/me/reminders",
        response_model=ReminderResponse,
        status_code=201,
        tags=["reminders"],
    )
    async def add_reminder(
        payload: ReminderCreate,
        identity: Identity = Depends(require_identity),
        session: AsyncSession = Depends(get_session),
        _: None = Depends(rate_limit("reminders_add", 10)),
    ) -> ReminderResponse:
        user = await _load_user(session, identity)
        result = await reminders.add(session, user.id, payload.time)
        if result == "limit":
            await session.rollback()
            raise HTTPException(status_code=409, detail="Reminder limit reached")
        if result == "dup":
            await session.rollback()
            raise HTTPException(status_code=409, detail="Reminder already exists")
        await session.commit()
        record = next(
            item
            for item in await reminders.list_for_user(session, user.id)
            if item.remind_at == payload.time
        )
        return ReminderResponse(id=record.id, time=record.remind_at)

    @app.delete("/api/v1/me", status_code=204, tags=["account"])
    async def delete_me(
        identity: Identity = Depends(require_identity),
        session: AsyncSession = Depends(get_session),
        _: None = Depends(rate_limit("delete", 5)),
    ) -> None:
        await users.delete_account(session, identity.id)
        await session.commit()

    @app.delete("/api/v1/me/reminders/{reminder_id}", status_code=204, tags=["reminders"])
    async def delete_reminder(
        reminder_id: int,
        identity: Identity = Depends(require_identity),
        session: AsyncSession = Depends(get_session),
        _: None = Depends(rate_limit("reminders_del", 20)),
    ) -> None:
        user = await _load_user(session, identity)
        deleted = await reminders.delete_one(session, user.id, reminder_id)
        if not deleted:
            await session.rollback()
            raise HTTPException(status_code=404, detail="Reminder not found")
        await session.commit()

    @app.get("/api/v1/me/export", tags=["account"])
    async def export_my_data(
        identity: Identity = Depends(require_identity),
        session: AsyncSession = Depends(get_session),
        _: None = Depends(rate_limit("export", 10)),
    ):
        from fastapi.responses import StreamingResponse

        user = await _load_user(session, identity)

        # Collect all user data
        readings_data = await session.execute(
            select(ReadingLog).where(ReadingLog.user_id == user.id).order_by(ReadingLog.day)
        )
        reminders_data = await session.execute(
            select(Reminder).where(Reminder.user_id == user.id).order_by(Reminder.remind_at)
        )
        freezes_data = await session.execute(
            select(StreakFreeze).where(StreakFreeze.user_id == user.id).order_by(StreakFreeze.day)
        )
        badges_data = await session.execute(
            select(Badge).where(Badge.user_id == user.id).order_by(Badge.awarded_day)
        )
        mesbak_data = await session.execute(
            select(MesbakEntry)
            .where(MesbakEntry.user_id == user.id)
            .order_by(MesbakEntry.created_at)
        )
        pagelog_data = await session.execute(
            select(PageLog)
            .join(UserBook, PageLog.user_book_id == UserBook.id)
            .where(UserBook.user_id == user.id)
            .order_by(PageLog.created_at)
        )

        # Create CSV output
        output = StringIO()
        writer = csv.writer(output)

        def csv_safe(value: str) -> str:
            # Prevent CSV formula injection for user-controlled text (OWASP).
            if value[:1] in ("=", "+", "-", "@", "\t", "\r"):
                return "'" + value
            return value

        # User info
        writer.writerow(["# User Information"])
        writer.writerow(["Field", "Value"])
        writer.writerow(["id", user.id])
        writer.writerow(["username", csv_safe(user.username or "")])
        writer.writerow(["timezone", user.timezone])
        writer.writerow(["created_at", user.created_at.isoformat() if user.created_at else ""])
        writer.writerow([])

        # Readings
        writer.writerow(["# Reading Log"])
        writer.writerow(["user_id", "day", "created_at"])
        for r in readings_data.scalars():
            created_at_str = r.created_at.isoformat() if r.created_at else ""
            writer.writerow([r.user_id, r.day.isoformat(), created_at_str])
        writer.writerow([])

        # Reminders
        writer.writerow(["# Reminders"])
        writer.writerow(["id", "remind_at", "last_sent_on", "attempt_count"])
        for r in reminders_data.scalars():
            writer.writerow([r.id, r.remind_at.isoformat(), r.last_sent_on or "", r.attempt_count])
        writer.writerow([])

        # Streak Freezes
        writer.writerow(["# Streak Freezes"])
        writer.writerow(["id", "day", "kind", "quantity"])
        for f in freezes_data.scalars():
            writer.writerow([f.id, f.day.isoformat(), f.kind, f.quantity])
        writer.writerow([])

        # Badges
        writer.writerow(["# Badges"])
        writer.writerow(["id", "code", "awarded_day"])
        for b in badges_data.scalars():
            writer.writerow([b.id, b.code, b.awarded_day.isoformat()])
        writer.writerow([])

        # Mesbak Entries
        writer.writerow(["# Mesbak Entries"])
        writer.writerow(["day", "slot", "daily_goal", "created_at"])
        for m in mesbak_data.scalars():
            created_at_str = m.created_at.isoformat() if m.created_at else ""
            writer.writerow([m.day.isoformat(), m.slot, m.daily_goal, created_at_str])
        writer.writerow([])

        # Page Logs
        writer.writerow(["# Page Logs"])
        writer.writerow(["id", "user_book_id", "day", "pages_read", "created_at"])
        for p in pagelog_data.scalars():
            created_at_str = p.created_at.isoformat() if p.created_at else ""
            writer.writerow([p.id, p.user_book_id, p.day.isoformat(), p.pages_read, created_at_str])

        output.seek(0)

        return StreamingResponse(
            iter([output.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename=bookzma_export_{user.id}.csv"},
        )

    def _serialize_book(progress) -> dict:
        book = progress.book
        total = book.total_pages
        return {
            "id": book.id,
            "title": book.title,
            "author": book.author,
            "note": book.note,
            "status": book.status,
            "total_pages": total,
            "pages_read": progress.pages_read,
            "progress_percent": books_service.progress_percent(progress.pages_read, total)
            if total
            else 0,
            "catalog_message_id": book.catalog_message_id,
            "created_at": book.created_at.isoformat() if book.created_at else None,
        }

    @app.get("/api/v1/me/stats", tags=["stats"])
    async def get_stats(
        identity: Identity = Depends(require_identity),
        session: AsyncSession = Depends(get_session),
        _: None = Depends(rate_limit("stats", 60)),
    ) -> dict:
        user = await _load_user(session, identity)
        today = local_today(user.timezone)
        
        shelf_task = books.shelf_summary(session, user.id)
        days_task = readings.get_days(session, user.id)
        frozen_task = streak_freezes.used_days(session, user.id)
        total_pages_task = session.scalar(
            select(func.coalesce(func.sum(PageLog.pages_read), 0))
            .join(UserBook, UserBook.id == PageLog.user_book_id)
            .where(UserBook.user_id == user.id)
        )
        badges_task = badges_repo.list_for_user(session, user.id)
        freeze_balance_task = streak_freezes.balance(session, user.id)

        shelf, days, frozen, total_pages, badges, freeze_balance = await asyncio.gather(
            shelf_task,
            days_task,
            frozen_task,
            total_pages_task,
            badges_task,
            freeze_balance_task,
        )

        return {
            "total_books": shelf.total_count,
            "reading_books": shelf.reading_count,
            "finished_books": shelf.finished_count,
            "planned_books": shelf.planned_count,
            "archived_books": shelf.archived_count,
            "unstarted_books": shelf.unstarted_count,
            "pages_read": int(total_pages or 0),
            "streak": displayed_streak(
                days, today, frozen, user.comeback_bonus_days, user.comeback_base_day
            ),
            "longest_streak": longest_streak(days, frozen),
            "freeze_balance": freeze_balance,
            "badges": badges,
        }

    @app.get("/api/v1/me/badges", tags=["stats"])
    async def get_badges(
        identity: Identity = Depends(require_identity),
        session: AsyncSession = Depends(get_session),
        _: None = Depends(rate_limit("badges", 60)),
    ) -> list[dict]:
        user = await _load_user(session, identity)
        codes = await badges_repo.list_for_user(session, user.id)
        return [{"code": code, "label": badges_service.badge_label(code)} for code in codes]

    @app.get("/api/v1/me/leaderboard", tags=["stats"])
    async def get_leaderboard(
        identity: Identity = Depends(require_identity),
        session: AsyncSession = Depends(get_session),
        _: None = Depends(rate_limit("leaderboard", 30)),
    ) -> dict:
        user = await _load_user(session, identity)
        cache_key = "leaderboard:global"
        cached = leaderboard_cache.get(cache_key)
        if cached is not None:
            entries = cached
        else:
            rows = await users.leaderboard_rows(session)
            entries: list[dict] = []
            for row in rows:
                row_user_id, display_name, tz_name, bonus_days, bonus_base, days, frozen = row
                member_today = local_today(tz_name)
                streak = displayed_streak(days, member_today, frozen, bonus_days, bonus_base)
                entries.append(
                    {
                        "user_id": row_user_id,
                        "display_name": display_name or "کاربر",
                        "streak": streak,
                        "is_me": row_user_id == user.id,
                    }
                )
            entries.sort(key=lambda item: (-item["streak"], item["display_name"], item["user_id"]))
            leaderboard_cache.set(cache_key, entries)
        top = entries[:STREAK_LEADERBOARD_LIMIT]
        for rank, item in enumerate(top, start=1):
            item["rank"] = rank
        my_rank = next((item["rank"] for item in top if item["is_me"]), None)
        return {"entries": top, "my_rank": my_rank, "total": len(entries)}

    @app.get("/api/v1/me/reading", tags=["reading"])
    async def get_reading_today(
        identity: Identity = Depends(require_identity),
        session: AsyncSession = Depends(get_session),
        _: None = Depends(rate_limit("reading", 60)),
    ) -> dict:
        user = await _load_user(session, identity)
        today = local_today(user.timezone)
        days = await readings.get_days(session, user.id)
        frozen = await streak_freezes.used_days(session, user.id)
        day_set = set(days)
        frozen_set = set(frozen)
        streak = displayed_streak(
            days, today, frozen, user.comeback_bonus_days, user.comeback_base_day
        )
        week_start = week_start_saturday(today)
        week_days = [week_start + timedelta(days=offset) for offset in range(7)]
        read_days = [day for day in week_days if day in day_set]
        summary = {
            "start": week_days[0],
            "end": week_days[-1],
            "days_read": len(read_days),
            "streak": compute_streak(day_set, today, frozen_set),
            "longest_streak": longest_streak(days, frozen),
            "days": [
                {"date": day, "read": day in day_set, "frozen": day in frozen_set}
                for day in week_days
            ],
        }
        return {
            "date": today.isoformat(),
            "read": today in day_set,
            "streak": streak,
            "summary": summary,
        }

    @app.get("/api/v1/me/library", tags=["library"])
    async def list_library(
        offset: int = 0,
        limit: int = 20,
        archived: bool = False,
        q: str | None = None,
        status: str | None = None,
        sort: str | None = None,
        identity: Identity = Depends(require_identity),
        session: AsyncSession = Depends(get_session),
        _: None = Depends(rate_limit("library", 60)),
    ) -> list[dict]:
        user = await _load_user(session, identity)
        offset = max(offset, 0)
        limit = max(1, min(limit, 50))
        rows = await books.list_visible(
            session,
            user.id,
            offset=offset,
            limit=limit,
            archived=archived,
            q=q,
            status=status,
            sort=sort,
        )
        return [_serialize_book(row) for row in rows]

    @app.post("/api/v1/me/library", status_code=201, tags=["library"])
    async def add_book(
        payload: BookCreate,
        identity: Identity = Depends(require_identity),
        session: AsyncSession = Depends(get_session),
        _: None = Depends(rate_limit("library_add", 20)),
    ) -> dict:
        user = await _load_user(session, identity)
        title = books_service.normalize_title(payload.title)
        if title is None:
            raise HTTPException(status_code=422, detail="Invalid book title")
        author = books_service.normalize_author(payload.author) if payload.author else None
        result, book = await books.add(
            session,
            user.id,
            title,
            author,
            payload.total_pages,
            catalog_message_id=payload.catalog_message_id,
        )
        if result == "exists" and book is not None:
            await session.commit()
            progress = await books.get_progress(session, user.id, book.id)
            return _serialize_book(progress)
        await session.commit()
        progress = await books.get_progress(session, user.id, book.id)
        return _serialize_book(progress)

    @app.get("/api/v1/me/library/{book_id}", tags=["library"])
    async def get_book(
        book_id: int,
        identity: Identity = Depends(require_identity),
        session: AsyncSession = Depends(get_session),
        _: None = Depends(rate_limit("library", 60)),
    ) -> dict:
        user = await _load_user(session, identity)
        progress = await books.get_progress(session, user.id, book_id)
        if progress is None:
            raise HTTPException(status_code=404, detail="Book not found")
        return _serialize_book(progress)

    @app.put("/api/v1/me/library/{book_id}", tags=["library"])
    async def update_book(
        book_id: int,
        payload: BookUpdate,
        identity: Identity = Depends(require_identity),
        session: AsyncSession = Depends(get_session),
        _: None = Depends(rate_limit("library_update", 20)),
    ) -> dict:
        user = await _load_user(session, identity)
        progress = await books.get_progress(session, user.id, book_id)
        if progress is None:
            raise HTTPException(status_code=404, detail="Book not found")
        values: dict = {}
        if payload.title is not None:
            title = books_service.normalize_title(payload.title)
            if title is None:
                raise HTTPException(status_code=422, detail="Invalid book title")
            values["title"] = title
        if payload.author is not None:
            author = books_service.normalize_author(payload.author)
            if author is None:
                raise HTTPException(status_code=422, detail="Invalid book author")
            values["author"] = author
        if payload.note is not None:
            if len(payload.note) > MAX_BOOK_NOTE_LENGTH:
                raise HTTPException(status_code=422, detail="Note too long")
            values["note"] = payload.note
        if payload.total_pages is not None and progress.book.total_pages is None:
            if progress.pages_read > payload.total_pages:
                raise HTTPException(status_code=409, detail="Pages read exceed total")
            values["total_pages"] = payload.total_pages
            values["status"] = "reading"
            values["page_count_set_at"] = datetime.now(timezone.utc)
        if values:
            await session.execute(
                update(UserBook)
                .where(UserBook.id == book_id, UserBook.user_id == user.id)
                .values(**values)
            )
            await session.commit()
        progress = await books.get_progress(session, user.id, book_id)
        return _serialize_book(progress)

    @app.post("/api/v1/me/library/{book_id}/archive", status_code=204, tags=["library"])
    async def archive_book(
        book_id: int,
        identity: Identity = Depends(require_identity),
        session: AsyncSession = Depends(get_session),
        _: None = Depends(rate_limit("library_archive", 20)),
    ) -> None:
        user = await _load_user(session, identity)
        if not await books.archive(session, user.id, book_id):
            await session.rollback()
            raise HTTPException(status_code=404, detail="Book not found")
        await session.commit()

    @app.post("/api/v1/me/library/{book_id}/restore", status_code=204, tags=["library"])
    async def restore_book(
        book_id: int,
        identity: Identity = Depends(require_identity),
        session: AsyncSession = Depends(get_session),
        _: None = Depends(rate_limit("library_restore", 20)),
    ) -> None:
        user = await _load_user(session, identity)
        if not await books.restore(session, user.id, book_id):
            await session.rollback()
            raise HTTPException(status_code=404, detail="Book not found")
        await session.commit()

    @app.post("/api/v1/me/library/{book_id}/pages", tags=["library"])
    async def log_book_pages(
        book_id: int,
        payload: PageLogCreate,
        identity: Identity = Depends(require_identity),
        session: AsyncSession = Depends(get_session),
        _: None = Depends(rate_limit("pages", 30)),
    ) -> dict:
        user = await _load_user(session, identity)
        day = payload.day or local_today(user.timezone)
        digest = hashlib.sha256(
            f"{book_id}:{day.isoformat()}:{payload.idempotency_key}".encode()
        ).hexdigest()
        source_message_id = int(digest[:15], 16)
        result = await books.log_pages(
            session, user.id, book_id, day, payload.pages_read, source_message_id
        )
        if result.status == "missing":
            await session.rollback()
            raise HTTPException(status_code=404, detail="Book not found")
        if result.status == "over":
            await session.rollback()
            raise HTTPException(status_code=409, detail="Pages exceed total")
        if result.status == "pages_missing":
            await session.rollback()
            raise HTTPException(status_code=409, detail="Set total pages first")
        if result.status not in {"ok", "duplicate"}:
            await session.rollback()
            raise HTTPException(status_code=409, detail=f"Cannot log pages: {result.status}")
        registration = None
        if result.status == "ok":
            registration = await register_reading(session, user, day)
        await session.commit()
        streak = registration.streak if registration is not None else None
        return {
            "status": result.status,
            "source_message_id": source_message_id,
            "progress": _serialize_book(result.progress) if result.progress else None,
            "streak": streak,
            "badges": list(registration.badges) if registration is not None else [],
        }

    @app.get("/api/v1/me/catalog/search", tags=["catalog"])
    async def catalog_search(
        q: str,
        offset: int = 0,
        limit: int = 20,
        identity: Identity = Depends(require_identity),
        session: AsyncSession = Depends(get_session),
        _: None = Depends(rate_limit("catalog", 30)),
    ) -> dict:
        await _load_user(session, identity)
        client: MeilisearchClient | None = app.state.catalog_search_client
        try:
            hits, has_next = await book_catalog.search(
                session, q, offset=max(offset, 0), limit=max(1, min(limit, 50)), meilisearch=client
            )
        except MeilisearchUnavailable as exc:
            raise HTTPException(
                status_code=503, detail="Search is temporarily unavailable"
            ) from exc
        return {
            "results": [
                {
                    "message_id": hit.message_id,
                    "file_name": hit.file_name,
                    "caption_preview": hit.caption_preview,
                    "media_type": hit.media_type,
                    "mime_type": hit.mime_type,
                    "file_size": hit.file_size,
                }
                for hit in hits
            ],
            "has_next": has_next,
        }

    @app.post("/api/v1/me/catalog/add/{message_id}", status_code=201, tags=["catalog"])
    async def catalog_add(
        message_id: int,
        identity: Identity = Depends(require_identity),
        session: AsyncSession = Depends(get_session),
        _: None = Depends(rate_limit("catalog_add", 20)),
    ) -> dict:
        user = await _load_user(session, identity)
        entry = await book_catalog.get_entry(session, message_id)
        if entry is None:
            raise HTTPException(status_code=404, detail="Catalog entry not found")
        title = books_service.normalize_title(entry.file_name or entry.caption_preview or "")
        if title is None:
            title = f"کتاب {message_id}"
        result, book = await books.add(
            session, user.id, title, None, None, catalog_message_id=message_id
        )
        await session.commit()
        progress = await books.get_progress(session, user.id, book.id)
        payload = _serialize_book(progress)
        payload["created"] = result == "ok"
        return payload

    @app.get("/api/v1/me/insights/card", tags=["insights"])
    async def weekly_card(
        identity: Identity = Depends(require_identity),
        session: AsyncSession = Depends(get_session),
    ) -> Response:
        user = await _load_user(session, identity)
        allowed, limit_error = insights.check_production_limit(user.id, "weekly_card")
        if not allowed:
            raise HTTPException(status_code=429, detail=limit_error)
        days = await readings.get_days(session, user.id)
        frozen = await streak_freezes.used_days(session, user.id)
        today = local_today(user.timezone)
        name = user.display_name or user.username or ""
        data, error = await insights.generate_weekly_card_image(
            user.id, days, frozen, today, name
        )
        if data is None:
            raise HTTPException(status_code=500, detail=error or "Image generation failed")
        return Response(content=data, media_type="image/png")

    @app.get("/api/v1/me/mesbak/profile", tags=["mesbak"])
    async def mesbak_profile(
        identity: Identity = Depends(require_identity),
        session: AsyncSession = Depends(get_session),
        _: None = Depends(rate_limit("mesbak", 60)),
    ) -> dict:
        user = await _load_user(session, identity)
        profile = await mesbak.get_profile(session, user.id, local_today(user.timezone))
        if profile is None:
            return {"enabled": False}
        return {
            "enabled": profile.enabled,
            "daily_goal": profile.daily_goal,
            "next_daily_goal": profile.next_daily_goal,
            "league_opt_in": profile.league_opt_in,
        }

    @app.post("/api/v1/me/mesbak/profile", tags=["mesbak"])
    async def mesbak_configure(
        payload: MesbakConfigure,
        identity: Identity = Depends(require_identity),
        session: AsyncSession = Depends(get_session),
        _: None = Depends(rate_limit("mesbak_configure", 20)),
    ) -> dict:
        user = await _load_user(session, identity)
        try:
            profile = await mesbak.configure(
                session, user.id, payload.daily_goal, payload.times, local_today(user.timezone)
            )
        except ValueError as exc:
            await session.rollback()
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        await session.commit()
        return {"enabled": profile.enabled, "daily_goal": profile.daily_goal}

    @app.get("/api/v1/me/mesbak/entries", tags=["mesbak"])
    async def mesbak_entries(
        day: date | None = None,
        identity: Identity = Depends(require_identity),
        session: AsyncSession = Depends(get_session),
        _: None = Depends(rate_limit("mesbak", 60)),
    ) -> dict:
        user = await _load_user(session, identity)
        target = day or local_today(user.timezone)
        slots = sorted(await mesbak.entries_for_day(session, user.id, target))
        return {"day": target.isoformat(), "slots": slots}

    @app.post("/api/v1/me/mesbak/entries", tags=["mesbak"])
    async def mesbak_record(
        payload: MesbakEntryCreate,
        identity: Identity = Depends(require_identity),
        session: AsyncSession = Depends(get_session),
        _: None = Depends(rate_limit("mesbak_entries", 30)),
    ) -> dict:
        user = await _load_user(session, identity)
        target = payload.day or local_today(user.timezone)
        result = await mesbak.record_occurrence(session, user.id, target, payload.slot)
        if result.status == "inactive":
            await session.rollback()
            raise HTTPException(status_code=409, detail="Mesbak is not active")
        if result.status == "invalid_slot":
            await session.rollback()
            raise HTTPException(status_code=422, detail="Invalid slot for goal")
        await session.commit()
        return {
            "status": result.status,
            "completed_count": result.completed_count,
            "daily_goal": result.daily_goal,
            "day_complete": result.day_complete,
        }

    @app.get("/api/v1/me/mesbak/stats", tags=["mesbak"])
    async def mesbak_stats(
        identity: Identity = Depends(require_identity),
        session: AsyncSession = Depends(get_session),
        _: None = Depends(rate_limit("mesbak", 60)),
    ) -> dict:
        user = await _load_user(session, identity)
        completed = sorted(await mesbak.completed_day_set(session, user.id))
        return {
            "completed_days": [d.isoformat() for d in completed],
            "completed_count": len(completed),
            "badges": await mesbak.list_badges(session, user.id),
        }

    @app.get("/api/v1/me/mesbak/reminders", tags=["mesbak"])
    async def mesbak_reminders(
        identity: Identity = Depends(require_identity),
        session: AsyncSession = Depends(get_session),
        _: None = Depends(rate_limit("mesbak", 60)),
    ) -> list[dict]:
        user = await _load_user(session, identity)
        records = await mesbak.list_reminders(session, user.id)
        return [{"slot": r.slot, "time": r.remind_at.isoformat()} for r in records]

    @app.post("/api/v1/me/mesbak/reminders", tags=["mesbak"])
    async def mesbak_set_reminder(
        payload: MesbakReminderSet,
        identity: Identity = Depends(require_identity),
        session: AsyncSession = Depends(get_session),
        _: None = Depends(rate_limit("mesbak_reminders", 20)),
    ) -> dict:
        user = await _load_user(session, identity)
        result = await mesbak.set_reminder_time(session, user.id, payload.slot, payload.time)
        if result == "inactive":
            await session.rollback()
            raise HTTPException(status_code=409, detail="Mesbak is not active")
        if result == "duplicate":
            await session.rollback()
            raise HTTPException(status_code=409, detail="Reminder time already used")
        await session.commit()
        return {"slot": payload.slot, "time": payload.time.isoformat()}

    @app.delete(
        "/api/v1/me/mesbak/reminders/{slot}", status_code=204, tags=["mesbak"]
    )
    async def mesbak_delete_reminder(
        slot: int,
        identity: Identity = Depends(require_identity),
        session: AsyncSession = Depends(get_session),
        _: None = Depends(rate_limit("mesbak_reminders", 20)),
    ) -> None:
        user = await _load_user(session, identity)
        await session.execute(
            delete(MesbakReminder).where(
                MesbakReminder.user_id == user.id, MesbakReminder.slot == slot
            )
        )
        await session.commit()

    @app.get("/api/v1/me/buddies", tags=["buddies"])
    async def list_buddies(
        identity: Identity = Depends(require_identity),
        session: AsyncSession = Depends(get_session),
        _: None = Depends(rate_limit("buddies", 60)),
    ) -> list[dict]:
        user = await _load_user(session, identity)
        pairs = await buddy.active_buddy_users(session, user.id)
        return [
            {"pair_id": pair.id, "display_name": other.display_name, "pair_type": pair.pair_type}
            for pair, other in pairs
        ]

    @app.delete("/api/v1/me/buddies/{pair_id}", status_code=204, tags=["buddies"])
    async def end_buddy(
        pair_id: int,
        identity: Identity = Depends(require_identity),
        session: AsyncSession = Depends(get_session),
        _: None = Depends(rate_limit("buddies", 20)),
    ) -> None:
        user = await _load_user(session, identity)
        found = await buddy.active_pair_for_user(session, user.id, pair_id)
        if found is None:
            await session.rollback()
            raise HTTPException(status_code=404, detail="Buddy pair not found")
        pair, _other = found
        await buddy.end_pair(session, pair, user.id)
        await session.commit()

    @app.get("/api/v1/me/support/tickets", tags=["support"])
    async def list_support_tickets(
        offset: int = 0,
        limit: int = 20,
        identity: Identity = Depends(require_identity),
        session: AsyncSession = Depends(get_session),
        _: None = Depends(rate_limit("support", 60)),
    ) -> list[dict]:
        user = await _load_user(session, identity)
        result = await session.scalars(
            select(SupportTicket)
            .where(SupportTicket.user_id == user.id)
            .order_by(SupportTicket.updated_at.desc(), SupportTicket.id.desc())
            .offset(max(offset, 0))
            .limit(max(1, min(limit, 50)))
        )
        return [
            {
                "id": t.id,
                "status": t.status,
                "category": t.category,
                "created_at": t.created_at.isoformat() if t.created_at else None,
                "updated_at": t.updated_at.isoformat() if t.updated_at else None,
            }
            for t in result
        ]

    @app.post("/api/v1/me/support/tickets", status_code=201, tags=["support"])
    async def create_support_ticket(
        payload: SupportTicketCreate,
        identity: Identity = Depends(require_identity),
        session: AsyncSession = Depends(get_session),
        _: None = Depends(rate_limit("support", 10)),
    ) -> dict:
        user = await _load_user(session, identity)
        ticket = await support.create_ticket(session, user.id, payload.category)
        await session.commit()
        return {
            "id": ticket.id,
            "status": ticket.status,
            "category": ticket.category,
            "created_at": ticket.created_at.isoformat() if ticket.created_at else None,
        }

    @app.get("/api/v1/me/support/tickets/{ticket_id}", tags=["support"])
    async def get_support_ticket(
        ticket_id: int,
        identity: Identity = Depends(require_identity),
        session: AsyncSession = Depends(get_session),
        _: None = Depends(rate_limit("support", 60)),
    ) -> dict:
        user = await _load_user(session, identity)
        ticket = await support.get_ticket(session, ticket_id)
        if ticket is None or ticket.user_id != user.id:
            raise HTTPException(status_code=404, detail="Ticket not found")
        _events, total = await support.list_ticket_messages(session, ticket_id)
        return {
            "id": ticket.id,
            "status": ticket.status,
            "category": ticket.category,
            "message_count": total,
            "created_at": ticket.created_at.isoformat() if ticket.created_at else None,
            "updated_at": ticket.updated_at.isoformat() if ticket.updated_at else None,
        }

    @app.put(
        "/api/v1/me/support/tickets/{ticket_id}/reopen", tags=["support"]
    )
    async def reopen_support_ticket(
        ticket_id: int,
        identity: Identity = Depends(require_identity),
        session: AsyncSession = Depends(get_session),
        _: None = Depends(rate_limit("support", 20)),
    ) -> dict:
        user = await _load_user(session, identity)
        ticket = await support.get_ticket(session, ticket_id)
        if ticket is None or ticket.user_id != user.id:
            raise HTTPException(status_code=404, detail="Ticket not found")
        ticket = await support.reopen_ticket(session, ticket_id, user.id)
        await session.commit()
        return {"id": ticket.id, "status": ticket.status}

    return app
