import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.base import BaseSession
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramAPIError
from aiogram.fsm.storage.memory import SimpleEventIsolation
from aiogram.types import (
    BotCommand,
    BotCommandScopeAllGroupChats,
    BotCommandScopeChat,
    MenuButtonCommands,
)

from BOOKzMA.config import Settings
from BOOKzMA.handlers import get_router
from BOOKzMA.middlewares.db import DbSessionMiddleware
from BOOKzMA.middlewares.membership import MembershipMiddleware
from BOOKzMA.middlewares.rate_limit import RateLimitMiddleware
from BOOKzMA.services.scheduler import reminder_loop, weekly_summary_loop, auto_close_loop
from BOOKzMA.services.mesbak_scheduler import mesbak_reminder_loop
from BOOKzMA.services.broadcast import broadcast_loop
from BOOKzMA.services.risk_alert import risk_alert_loop
from BOOKzMA.services.book_catalog_sync import book_catalog_sync_loop
from BOOKzMA.services.meilisearch import MeilisearchClient
from BOOKzMA.logging_config import setup_logging

log = logging.getLogger(__name__)

COMMANDS = [
    BotCommand(command="start", description="منوی اصلی و استریک"),
    BotCommand(command="help", description="راهنمای کامل ربات"),
]
ADMIN_COMMANDS = [
    *COMMANDS,
    BotCommand(command="admin", description="مدیریت ربات"),
]
GROUP_COMMANDS = [
    BotCommand(command="search", description="جست‌وجوی کتاب در گروه"),
    BotCommand(command="bookzma", description="تنظیمات کتابدار گروه"),
]


async def start_bot(
    settings: Settings,
    session_pool,
    bot_session: BaseSession | None = None,
    catalog_search_client: MeilisearchClient | None = None,
) -> tuple[Bot, list[asyncio.Task]]:
    setup_logging(settings.log_level if hasattr(settings, "log_level") else "INFO")
    bot = Bot(
        token=settings.bot_token.get_secret_value(),
        session=bot_session,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )

    # Read FSM state only after the previous update for this user/chat finishes.
    dp = Dispatcher(events_isolation=SimpleEventIsolation())
    membership = MembershipMiddleware(settings.admin_ids)
    rate_limit = RateLimitMiddleware(
        settings.rate_limit_max_updates,
        settings.rate_limit_window_seconds,
        settings.admin_ids,
    )
    dp.update.outer_middleware(DbSessionMiddleware(session_pool))
    # لایمیت ارزان‌ترین گیت است و باید قبل از بقیه اجرا شود؛ روی آپدیتِ مسدودشده
    # نه هندلر اجرا می‌شود نه session باز می‌شود.
    dp.message.outer_middleware(rate_limit)
    dp.callback_query.outer_middleware(rate_limit)
    dp.inline_query.outer_middleware(rate_limit)
    dp.message.outer_middleware(membership)
    dp.callback_query.outer_middleware(membership)
    dp.workflow_data["settings"] = settings
    dp.workflow_data["catalog_search"] = catalog_search_client
    dp.include_router(get_router())

    reminders_task = asyncio.create_task(reminder_loop(bot, session_pool))
    weekly_task = asyncio.create_task(weekly_summary_loop(bot, session_pool))
    mesbak_task = asyncio.create_task(mesbak_reminder_loop(bot, session_pool))
    auto_close_task = asyncio.create_task(auto_close_loop(bot, session_pool))
    broadcast_task = asyncio.create_task(broadcast_loop(bot, session_pool))
    risk_alert_task = asyncio.create_task(risk_alert_loop(bot, session_pool))
    tasks = [
        reminders_task,
        weekly_task,
        mesbak_task,
        auto_close_task,
        broadcast_task,
        risk_alert_task,
    ]
    catalog_path = settings.channel_catalog_db_path
    if catalog_path is not None:
        if catalog_path.is_file():
            tasks.append(
                asyncio.create_task(
                    book_catalog_sync_loop(
                        session_pool,
                        catalog_path,
                        settings.channel_catalog_channel_username,
                        settings.channel_catalog_sync_hour_utc,
                        meilisearch=catalog_search_client,
                    )
                )
            )
        else:
            log.warning("book catalog sync disabled: configured SQLite file is unavailable")
    try:
        await bot.set_my_commands(COMMANDS)
        for admin_id in settings.admin_ids:
            await bot.set_my_commands(ADMIN_COMMANDS, scope=BotCommandScopeChat(chat_id=admin_id))
        try:
            await bot.set_my_commands(
                GROUP_COMMANDS, scope=BotCommandScopeAllGroupChats()
            )
        except Exception as exc:
            log.warning("group set_my_commands failed (%s), continuing", type(exc).__name__)
        await bot.set_chat_menu_button(menu_button=MenuButtonCommands())
    except TelegramAPIError as exc:
        log.warning("set_my_commands failed (%s), continuing", type(exc).__name__)
    polling_task = asyncio.create_task(dp.start_polling(bot, handle_signals=False))
    log.info("Telegram polling task started")
    tasks.append(polling_task)
    return bot, tasks
