"""Group librarian (GL-01): lifecycle, group search, callbacks, private config.

Group delivery is link-only: no file is ever copied/sent into a group.
"""

import asyncio
import logging
import re
from datetime import datetime, timedelta, timezone

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.filters import Command, CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import CallbackQuery, ChatMemberUpdated, Message
from sqlalchemy.ext.asyncio import AsyncSession

from BOOKzMA import keyboards, texts
from BOOKzMA.config import Settings
from BOOKzMA.handlers.common import show
from BOOKzMA.repositories import book_catalog
from BOOKzMA.repositories import group_librarian as gl_repo
from BOOKzMA.services import group_librarian as svc
from BOOKzMA.services.catalog_text import (
    catalog_book_title,
    channel_post_url,
    clean_caption,
)
from BOOKzMA.services.meilisearch import MeilisearchClient, MeilisearchError

log = logging.getLogger(__name__)

router = Router()
group_router = Router()
group_router.message.filter(F.chat.type.in_(svc.GROUP_CHAT_TYPES))
group_router.callback_query.filter(F.message.chat.type.in_(svc.GROUP_CHAT_TYPES))
private_router = Router()
private_router.message.filter(F.chat.type == "private")
private_router.callback_query.filter(F.message.chat.type == "private")
router.include_routers(group_router, private_router)

PAGE_SIZE = 6
SUMMARY_PAGE_SIZE = 3
FULL_ITEM_SEPARATOR = "-----"
MAX_OFFSET = 9_999
PAGE_RE = re.compile(r"gl:p:(\d{1,18}):(\d{1,6})")
OPEN_RE = re.compile(r"gl:o:(\d{1,18}):(\d{1,20})")
ALL_RE = re.compile(r"gl:all:(\d{1,18})")
BACK_RE = re.compile(r"gl:back:(\d{1,18})")
TOPIC_RE = re.compile(r"glcfg:topic:(\d{1,18})")
GROUP_SELECT_RE = re.compile(r"glcfg:group:(-?\d{1,20})")
TOPICS_PAGE_RE = re.compile(r"glcfg:topics:(\d{1,4})")
TOPICS_PER_PAGE = 5
GUIDE_DELETE_DELAY_SECONDS = 120
MANY_RESULTS_THRESHOLD = 3000
_pending_deletions: set[asyncio.Task] = set()
_cached_bot_username: str | None = None


class LibrarianConfig(StatesGroup):
    main = State()


CONFIG_FORM_STATES = frozenset(state.state for state in LibrarianConfig.__all_states__)


def _status_value(status: object) -> str:
    return str(getattr(status, "value", status))

async def _safe_answer(callback: CallbackQuery, *args: object, **kwargs: object) -> None:
    """Answer a callback without ever crashing on an aged/expired query."""
    try:
        await callback.answer(*args, **kwargs)
    except (TelegramBadRequest, TelegramAPIError) as error:
        log.warning("librarian callback answer failed (%s)", type(error).__name__)


def _effective_thread(message: Message) -> int | None:
    thread_id = message.message_thread_id
    if thread_id is None and getattr(message, "is_topic_message", False):
        return 1
    return thread_id


def _forum_thread(
    message: Message, snapshot: svc.GroupConfigSnapshot
) -> int | None:
    """Thread id inside a forum group; thread-less forum messages are General (1)."""
    if not snapshot.is_forum:
        return None
    return _effective_thread(message) or 1


def _eligible_sender(message: Message) -> bool:
    user = message.from_user
    return bool(
        user is not None
        and not user.is_bot
        and not message.sender_chat
        and not message.via_bot
        and not getattr(message, "forward_origin", None)
    )


async def _bot_role(bot: Bot, chat_id: int) -> str | None:
    try:
        bot_id = bot.id
    except Exception:
        return None
    try:
        member = await bot.get_chat_member(chat_id, bot_id)
    except Exception:
        return None
    return svc.bot_role_from_status(member.status)


async def _ensure_group(
    session: AsyncSession, bot: Bot, message: Message
) -> svc.GroupConfigSnapshot:
    role = await _bot_role(bot, message.chat.id)
    row = await gl_repo.upsert_group_on_join(
        session,
        chat_id=message.chat.id,
        chat_type=message.chat.type,
        title=message.chat.title,
        is_forum=bool(getattr(message.chat, "is_forum", False)),
        bot_role=role,
    )
    await session.commit()
    svc.invalidate_snapshot(message.chat.id)
    return svc.snapshot_from_row(row)


def _snapshot_kwargs(row: object) -> dict:
    return {
        "title": row.title,
        "enabled": bool(row.enabled),
        "lifecycle_status": str(row.lifecycle_status),
        "detection_mode": str(row.detection_mode),
        "topic_mode": str(row.topic_mode),
        "rate_profile": str(row.rate_profile),
        "results_format": str(getattr(row, "results_format", None) or "full"),
        "bot_role": row.bot_role,
        "is_forum": bool(row.is_forum),
    }


async def _record_usage(session: AsyncSession, chat_id: int, **kwargs: object) -> None:
    try:
        await gl_repo.record_usage(session, chat_id, **kwargs)
        await session.commit()
    except Exception as error:
        try:
            await session.rollback()
        except Exception:
            pass
        log.warning("librarian usage write failed (%s)", type(error).__name__)


async def _record_selection(session: AsyncSession, chat_id: int, message_id: int) -> None:
    try:
        await gl_repo.record_selection(session, chat_id, message_id)
        await session.commit()
    except Exception as error:
        try:
            await session.rollback()
        except Exception:
            pass
        log.warning("librarian selection write failed (%s)", type(error).__name__)


async def _reply(message: Message, text: str, kb=None) -> Message | None:
    try:
        return await message.reply(text, reply_markup=kb)
    except TelegramAPIError as error:
        log.warning("librarian reply failed (%s)", type(error).__name__)
        return None


async def _schedule_guide_delete(
    bot: Bot, chat_id: int, message_id: int, delay: float = GUIDE_DELETE_DELAY_SECONDS
) -> None:
    """Delete a short-lived guide message after ``delay`` seconds.

    Failures (missing delete permission, already gone) are swallowed so a
    guide that cannot be removed never breaks the main flow.
    """

    async def _delete() -> None:
        try:
            await asyncio.sleep(delay)
            await bot.delete_message(chat_id, message_id)
        except (TelegramBadRequest, TelegramAPIError):
            pass

    task = asyncio.create_task(_delete())
    _pending_deletions.add(task)
    task.add_done_callback(lambda t: _pending_deletions.discard(t))


async def _edit(message: Message, text: str, kb=None) -> bool:
    try:
        await message.edit_text(text, reply_markup=kb)
        return True
    except TelegramBadRequest as error:
        if "message is not modified" in str(error):
            return True
        log.warning("librarian edit failed (%s)", type(error).__name__)
        return False
    except TelegramAPIError as error:
        log.warning("librarian edit failed (%s)", type(error).__name__)
        return False


def _is_summary(snapshot: object) -> bool:
    return str(getattr(snapshot, "results_format", None) or "full") == "summary"


def _effective_page_size(snapshot: object) -> int:
    return SUMMARY_PAGE_SIZE if _is_summary(snapshot) else PAGE_SIZE


def _results_text(
    query: str,
    offset: int,
    hits,
    total_hits: int | None = None,
    *,
    page_size: int = PAGE_SIZE,
    summary: bool = False,
) -> str:
    items = [
        (
            hit.file_name or "فایل بدون نام",
            None if summary else hit.caption_preview,
            hit.media_type,
            None if summary else hit.mime_type,
            None if summary else hit.file_size,
        )
        for hit in hits
    ]
    body = texts.catalog_results(
        query,
        offset + 1,
        offset + len(hits),
        items,
        separator=None if summary else FULL_ITEM_SEPARATOR,
    )
    header = ""
    if total_hits is not None:
        pages = max(1, -(-total_hits // page_size))
        current = offset // page_size + 1
        header = (
            f"📊 {texts.fa(total_hits)} نتیجه · "
            f"صفحهٔ {texts.fa(current)} از {texts.fa(pages)}\n\n"
        )
    hint = "" if summary else f"\n\n{texts.GL_OWNER_HINT}"
    return header + body + hint


def _results_kb(hits, session_id: int, offset: int, has_next: bool, page_size: int = PAGE_SIZE):
    return keyboards.group_librarian_results_kb(
        [(hit.message_id, hit.file_name or "فایل بدون نام") for hit in hits],
        session_id,
        offset=offset,
        has_previous=offset > 0,
        has_next=has_next,
        page_size=page_size,
    )


async def _run_search(
    *,
    trigger: Message,
    session: AsyncSession,
    settings: Settings,
    catalog_search: MeilisearchClient | None,
    query: str,
    snapshot: svc.GroupConfigSnapshot,
    mode: str,
    hint_on_block: bool = False,
) -> None:
    chat_id = trigger.chat.id
    user_id = trigger.from_user.id
    profile = svc.rate_profile(snapshot.rate_profile)
    decision = svc.limiter.check_search(chat_id, user_id, profile, query)
    if decision.duplicate:
        log.info(
            "librarian ambient dropped reason=duplicate chat=%s user=%s mode=%s",
            chat_id, user_id, mode,
        )
        if mode == "command" or hint_on_block:
            await _reply(trigger, texts.GL_DUPE_HINT)
        return
    if decision.blocked:
        log.info(
            "librarian ambient dropped reason=rate_blocked chat=%s user=%s mode=%s",
            chat_id, user_id, mode,
        )
        await _record_usage(session, chat_id, blocked_requests=1)
        if (mode == "command" or hint_on_block) and decision.notify:
            await _reply(trigger, texts.GL_RATE_LIMITED)
        return
    thread_id = _forum_thread(trigger, snapshot)
    if thread_id is not None:
        await gl_repo.observe_topic(session, chat_id, thread_id)
    page_size = _effective_page_size(snapshot)
    try:
        result = await book_catalog.search(
            session, query, offset=0, limit=page_size, meilisearch=catalog_search
        )
        hits, has_next = result
        total_hits = getattr(result, "total_hits", None)
    except MeilisearchError as error:
        await session.rollback()
        log.warning(
            "group librarian search failed (%s) chat=%s mode=%s",
            type(error).__name__, chat_id, mode,
        )
        await _record_usage(
            session, chat_id, user_id=user_id, record_user=True, searches=1, errors=1
        )
        if mode == "command":
            await _reply(trigger, texts.CATALOG_SEARCH_FAILED)
        return
    if not hits:
        log.info(
            "librarian ambient dropped reason=no_results chat=%s user=%s mode=%s",
            chat_id, user_id, mode,
        )
        await _record_usage(
            session,
            chat_id,
            user_id=user_id,
            record_user=True,
            searches=1,
            empty_searches=1,
            result_pages=1,
        )
        if mode == "command":
            await _reply(trigger, texts.CATALOG_NO_RESULTS)
        return
    # Many-results suggestion: when the query matches a lot of books, don't
    # dump the whole first page on the user. Instead offer a "show all" button
    # so the user can refine or explicitly request the full list.
    total_hits = getattr(result, "total_hits", None)
    if (
        total_hits is not None
        and total_hits >= MANY_RESULTS_THRESHOLD
        and mode != "all"
    ):
        search_session = await gl_repo.create_session(
            session,
            chat_id=chat_id,
            thread_id=thread_id,
            owner_user_id=user_id,
            query=query,
        )
        await session.commit()
        await _record_usage(
            session,
            chat_id,
            user_id=user_id,
            record_user=True,
            searches=1,
            searches_with_results=1,
            result_pages=1,
        )
        await _reply(
            trigger,
            texts.GL_MANY_RESULTS_HINT,
            keyboards.group_librarian_many_results_kb(search_session.id),
        )
        return
    search_session = await gl_repo.create_session(
        session,
        chat_id=chat_id,
        thread_id=thread_id,
        owner_user_id=user_id,
        query=query,
    )
    await session.commit()
    await _record_usage(
        session,
        chat_id,
        user_id=user_id,
        record_user=True,
        searches=1,
        searches_with_results=1,
        result_pages=1,
    )
    await _reply(
        trigger,
        _results_text(
            query, 0, hits, total_hits, page_size=page_size, summary=_is_summary(snapshot)
        ),
        _results_kb(hits, search_session.id, 0, has_next, page_size=page_size),
    )


async def _topic_blocked(
    session: AsyncSession, snapshot: svc.GroupConfigSnapshot, message: Message
) -> bool:
    if not snapshot.is_forum:
        return False
    thread_id = _forum_thread(message, snapshot)
    topic_row = (
        await gl_repo.get_topic(session, snapshot.chat_id, thread_id)
        if thread_id is not None
        else None
    )
    return not svc.topic_allowed_for(snapshot, thread_id, topic_row)


# ---------------------------------------------------------------------------
# Lifecycle (my_chat_member / chat_member) and forum service messages.
# ---------------------------------------------------------------------------


@router.my_chat_member()
async def on_my_chat_member(
    event: ChatMemberUpdated, session: AsyncSession, bot: Bot
) -> None:
    chat = event.chat
    if chat.type not in svc.GROUP_CHAT_TYPES:
        return
    status = _status_value(event.new_chat_member.status)
    if status in ("left", "kicked"):
        await gl_repo.set_removed(session, chat.id)
        await session.commit()
        svc.invalidate_snapshot(chat.id)
        svc.invalidate_admin_cache(chat.id)
        return
    existing = await gl_repo.get_group(session, chat.id)
    is_new = existing is None
    is_returning = existing is not None and existing.lifecycle_status == "removed"
    await gl_repo.upsert_group_on_join(
        session,
        chat_id=chat.id,
        chat_type=chat.type,
        title=chat.title,
        is_forum=bool(getattr(chat, "is_forum", False)),
        bot_role=svc.bot_role_from_status(status),
    )
    await session.commit()
    svc.invalidate_snapshot(chat.id)
    svc.invalidate_admin_cache(chat.id)
    if is_new:
        welcome_text = texts.GL_WELCOME
        if bool(getattr(chat, "is_forum", False)):
            welcome_text += "\n\n" + texts.GL_WELCOME_FORUM_CAPTURE
    elif is_returning:
        welcome_text = (
            texts.GL_WELCOME_BACK_ACTIVE
            if existing.enabled
            else texts.GL_WELCOME_BACK_DISABLED
        )
    else:
        welcome_text = None
    if welcome_text:
        try:
            await bot.send_message(chat.id, welcome_text)
        except TelegramAPIError as error:
            log.warning("librarian welcome failed (%s)", type(error).__name__)


@router.chat_member()
async def on_chat_member(event: ChatMemberUpdated) -> None:
    if event.chat.type in svc.GROUP_CHAT_TYPES:
        svc.invalidate_admin_cache(event.chat.id)


_FORUM_ATTRS = (
    "forum_topic_created",
    "forum_topic_edited",
    "forum_topic_closed",
    "forum_topic_reopened",
    "general_forum_topic_hidden",
    "general_forum_topic_unhidden",
)


@group_router.message(
    lambda message: any(
        getattr(message, a, None) is not None for a in _FORUM_ATTRS
    )
)
async def on_forum_service(message: Message, session: AsyncSession) -> None:
    thread_id = _effective_thread(message)
    if thread_id is None and (
        message.general_forum_topic_hidden is not None
        or message.general_forum_topic_unhidden is not None
    ):
        thread_id = 1
    if thread_id is None:
        return
    created = message.forum_topic_created
    edited = message.forum_topic_edited
    name = getattr(created or edited, "name", None)
    is_closed = None
    if message.forum_topic_closed is not None:
        is_closed = True
    elif message.forum_topic_reopened is not None:
        is_closed = False
    if await gl_repo.get_group(session, message.chat.id) is None:
        await gl_repo.upsert_group_on_join(
            session,
            chat_id=message.chat.id,
            chat_type=message.chat.type,
            title=message.chat.title,
            is_forum=True,
        )
    await gl_repo.observe_topic(session, message.chat.id, thread_id, name=name, is_closed=is_closed)
    await session.commit()
    svc.invalidate_snapshot(message.chat.id)


@group_router.message(F.migrate_to_chat_id)
async def on_migrate(message: Message, session: AsyncSession) -> None:
    await gl_repo.migrate_group(
        session,
        message.chat.id,
        int(message.migrate_to_chat_id),
        chat_type="supergroup",
        title=message.chat.title,
    )
    await session.commit()
    svc.invalidate_snapshot(message.chat.id)
    svc.invalidate_snapshot(int(message.migrate_to_chat_id))
    svc.invalidate_admin_cache(message.chat.id)


# ---------------------------------------------------------------------------
# Group commands: /search and /bookzma.
# ---------------------------------------------------------------------------


@group_router.message(Command("search"))
async def on_search_command(
    message: Message,
    command: CommandObject,
    session: AsyncSession,
    settings: Settings,
    bot: Bot,
    catalog_search: MeilisearchClient | None = None,
) -> None:
    if not _eligible_sender(message):
        return
    snapshot = await _ensure_group(session, bot, message)
    if not snapshot.effectively_enabled:
        await _reply(message, texts.GL_DISABLED)
        return
    if await _topic_blocked(session, snapshot, message):
        await _reply(message, texts.GL_TOPIC_DISABLED)
        return
    # In "فقط عبارت آماده" mode the /search command is disabled; guide the
    # user to ready phrases instead of running a search.
    if snapshot.detection_mode == "ready_only":
        sent = await _reply(
            message,
            texts.group_librarian_help(
                detection_mode="ready_only", enabled=snapshot.enabled
            ),
        )
        if sent is not None:
            await _schedule_guide_delete(bot, message.chat.id, sent.message_id)
        return
    raw_args = command.args or ""
    if not raw_args.strip():
        sent = await _reply(message, texts.GL_SEARCH_EMPTY_GUIDE)
        if sent is not None:
            await _schedule_guide_delete(bot, message.chat.id, sent.message_id)
        return
    _display, _preview, query = clean_caption(
        raw_args, settings.channel_catalog_channel_username
    )
    if snapshot.detection_mode != "every_message":
        detected = svc.detect_query(raw_args)
        if detected is not None:
            query = detected
    if len(query) < 2:
        await _reply(message, texts.CATALOG_BAD_QUERY)
        return
    await _run_search(
        trigger=message,
        session=session,
        settings=settings,
        catalog_search=catalog_search,
        query=query[:120],
        snapshot=snapshot,
        mode="command",
    )


async def _fetch_bot_username(bot: Bot) -> str:
    global _cached_bot_username
    if _cached_bot_username is None:
        me = await bot.get_me()
        _cached_bot_username = me.username or ""
    return _cached_bot_username


@group_router.message(Command("bookzma"))
async def on_bookzma_command(
    message: Message,
    command: CommandObject,
    session: AsyncSession,
    bot: Bot,
) -> None:
    if not _eligible_sender(message):
        return
    snapshot = await _ensure_group(session, bot, message)
    if not await svc.is_group_admin(bot, snapshot.chat_id, message.from_user.id):
        return  # non-admins get nothing for settings
    await gl_repo.record_group_admin(session, snapshot.chat_id, message.from_user.id)
    await session.commit()
    args = (command.args or "").strip().lower()
    topics = (
        await gl_repo.list_topics(session, snapshot.chat_id) if snapshot.is_forum else []
    )
    if args == "capture":
        thread_id = _forum_thread(message, snapshot)
        if thread_id is None:
            await _reply(message, texts.GL_CAPTURE_HINT)
            return
        existing_topic = await gl_repo.get_topic(session, snapshot.chat_id, thread_id)
        topic_name = existing_topic.name if existing_topic else None
        # Telegram Bot API has no get_forum_topic method, so the real name is
        # only available from forum_topic_created/edited events already stored.
        await gl_repo.observe_topic(
            session, snapshot.chat_id, thread_id, name=topic_name
        )
        await gl_repo.set_topic_override(session, snapshot.chat_id, thread_id, True)
        await session.commit()
        svc.invalidate_snapshot(snapshot.chat_id)
        await _reply(message, texts.GL_CAPTURE_OK)
        return
    text = texts.group_librarian_status(
        **_snapshot_kwargs(snapshot), known_topics=len(topics)
    )
    if snapshot.lifecycle_status == "present":
        payload, token_hash = svc.create_config_link_token()
        await gl_repo.set_config_link(
            session,
            snapshot.chat_id,
            token_hash,
            datetime.now(timezone.utc) + timedelta(seconds=svc.CONFIG_LINK_TTL_SECONDS),
        )
        await session.commit()
        username = await _fetch_bot_username(bot)
        url = f"https://t.me/{username}?start={payload}"
        await _reply(message, text, keyboards.group_librarian_link_kb(url))
        return
    await _reply(message, text)


@group_router.message(Command("help"))
@group_router.message(F.text.func(lambda text: bool(text and text.strip() == "کمک")))
async def on_group_help(
    message: Message, session: AsyncSession, bot: Bot
) -> None:
    """Group-specific help: /help and the standalone word «کمک»."""
    if not _eligible_sender(message):
        return
    snapshot = await _ensure_group(session, bot, message)
    if not snapshot.effectively_enabled:
        sent = await _reply(message, texts.GL_DISABLED)
        if sent is not None:
            await _schedule_guide_delete(bot, message.chat.id, sent.message_id)
        return
    sent = await _reply(
        message,
        texts.group_librarian_help(
            detection_mode=snapshot.detection_mode, enabled=snapshot.enabled
        ),
    )
    if sent is not None:
        await _schedule_guide_delete(bot, message.chat.id, sent.message_id)


async def _all_messages_filter(
    message: Message,
    session: AsyncSession | None = None,
    bot: Bot | None = None,
) -> dict | bool:
    """Select detector hits, or any short text in an every-message topic.

    Replies trigger too: in forum topics most messages are sent as replies,
    and both ambient modes are explicit opt-ins (detector phrases are exact
    request shapes; every-message is per-topic opt-in, rate-limited).

    A reply to our own bot always runs a search with the whole reply text as
    the query, even when it does not match a ready-phrase pattern (command
    mode stays restricted: only /search triggers there).
    """
    if not _eligible_sender(message):
        return False
    query = svc.detect_query(message.text)
    if query is not None:
        log.info(
            "librarian ambient filter hit=detector chat=%s thread=%s",
            message.chat.id, _effective_thread(message),
        )
        return {"librarian_query": query}
    reply_to = message.reply_to_message
    if (
        reply_to is not None
        and reply_to.from_user is not None
        and reply_to.from_user.is_bot
        and bot is not None
        and reply_to.from_user.id == bot.id
    ):
        try:
            snapshot = await svc.get_snapshot(session, message.chat.id)
        except Exception:
            snapshot = None
        if (
            snapshot is not None
            and snapshot.effectively_enabled
            and snapshot.detection_mode in ("all_messages", "ready_only")
        ):
            raw = (message.text or "").strip()
            if raw and not raw.startswith("/"):
                log.info(
                    "librarian ambient filter hit=reply_to_bot chat=%s thread=%s",
                    message.chat.id, _effective_thread(message),
                )
                return {"librarian_query": raw}
    every = svc.every_message_query(message.text)
    if every is None or session is None:
        return False
    try:
        snapshot = await svc.get_snapshot(session, message.chat.id)
        if (
            snapshot is None
            or snapshot.detection_mode != "every_message"
            or not snapshot.effectively_enabled
        ):
            return False
        if not snapshot.is_forum:
            log.info("librarian ambient filter hit=every chat=%s", message.chat.id)
            return {"librarian_query": every}
        thread_id = _forum_thread(message, snapshot)
        topic_row = await gl_repo.get_topic(session, snapshot.chat_id, thread_id)
    except Exception:
        return False
    if topic_row is None:
        log.info(
            "librarian ambient dropped reason=every_topic_missing chat=%s thread=%s",
            message.chat.id, thread_id,
        )
        return False
    if topic_row.enabled_override is False:
        log.info(
            "librarian ambient dropped reason=every_topic_disabled chat=%s thread=%s",
            message.chat.id, thread_id,
        )
        return False
    log.info(
        "librarian ambient filter hit=every chat=%s thread=%s",
        message.chat.id, thread_id,
    )
    return {"librarian_query": every}


@group_router.message(_all_messages_filter)
async def on_all_messages(
    message: Message,
    session: AsyncSession,
    settings: Settings,
    librarian_query: str,
    bot: Bot,
    catalog_search: MeilisearchClient | None = None,
) -> None:
    # A reply is a librarian search only when it targets a message sent by
    # this bot itself; replies to other bots or to members are ignored.
    reply_to = message.reply_to_message
    if reply_to is not None:
        ref_user = reply_to.from_user
        # Only replies to another bot are rejected; replies to members and to
        # this bot are still processed as a potential search.
        if ref_user is not None and ref_user.is_bot and bot is not None and ref_user.id != bot.id:
            return
    snapshot = await svc.get_snapshot(session, message.chat.id)
    if snapshot is None or not snapshot.effectively_enabled:
        log.info(
            "librarian ambient dropped reason=group_off chat=%s x=%s",
            message.chat.id, snapshot is None,
        )
        return
    if snapshot.detection_mode == "command":
        return  # command mode: only /search triggers, never plain text
    if snapshot.detection_mode == "every_message":
        query = svc.every_message_query(message.text)
        if query is None:
            return
        if snapshot.is_forum:
            thread_id = _forum_thread(message, snapshot)
            topic_row = await gl_repo.get_topic(session, snapshot.chat_id, thread_id)
            if topic_row is None:
                log.info(
                    "librarian ambient dropped reason=topic_not_found chat=%s thread=%s",
                    message.chat.id, thread_id,
                )
                return  # every-message only inside a known/selected topic
            if not svc.topic_allowed_for(snapshot, thread_id, topic_row):
                log.info(
                    "librarian ambient dropped reason=topic_blocked chat=%s thread=%s",
                    message.chat.id, thread_id,
                )
                return
    elif snapshot.detection_mode in ("all_messages", "ready_only"):
        query = librarian_query
        if await _topic_blocked(session, snapshot, message):
            log.info(
                "librarian ambient dropped reason=topic_blocked chat=%s thread=%s",
                message.chat.id, _forum_thread(message, snapshot),
            )
            return
    else:
        return
    await _run_search(
        trigger=message,
        session=session,
        settings=settings,
        catalog_search=catalog_search,
        query=query,
        snapshot=snapshot,
        mode="ambient",
        hint_on_block=snapshot.detection_mode in ("all_messages", "ready_only"),
    )


# ---------------------------------------------------------------------------
# Group callbacks: gl:p / gl:o / gl:back (owner-only, DB sessions).
# ---------------------------------------------------------------------------


def _session_expired(row: object) -> bool:
    expires_at = row.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    return expires_at <= datetime.now(timezone.utc)


async def _callback_context(
    callback: CallbackQuery, session: AsyncSession, session_id: int
) -> tuple[object, svc.GroupConfigSnapshot] | None:
    """Validate a gl: callback; every failure path answers exactly once."""
    message = callback.message
    if not isinstance(message, Message):
        await _safe_answer(callback, texts.INVALID_ACTION, show_alert=True)
        return None
    chat_id = message.chat.id
    row = await gl_repo.get_session(session, session_id, chat_id)
    if row is None:
        await _safe_answer(callback, texts.GL_SESSION_EXPIRED, show_alert=True)
        return None
    if _session_expired(row):
        await gl_repo.delete_session(session, row)
        await session.commit()
        await _safe_answer(callback, texts.GL_SESSION_EXPIRED, show_alert=True)
        await _edit(message, texts.GL_SESSION_EXPIRED)
        return None
    if callback.from_user.id != row.owner_user_id:
        await _safe_answer(callback, texts.GL_OWNER_ONLY, show_alert=True)
        return None
    snapshot = await svc.get_snapshot(session, chat_id)
    if snapshot is None or not snapshot.effectively_enabled:
        await _safe_answer(callback, texts.GL_DISABLED, show_alert=True)
        return None
    if row.thread_id is not None and _forum_thread(message, snapshot) != row.thread_id:
        await _safe_answer(callback, texts.INVALID_ACTION, show_alert=True)
        return None
    if await _topic_blocked(session, snapshot, message):
        await _safe_answer(callback, texts.GL_TOPIC_DISABLED, show_alert=True)
        return None
    return row, snapshot


async def _callback_rate_limited(
    callback: CallbackQuery, session: AsyncSession, snapshot: svc.GroupConfigSnapshot
) -> bool:
    decision = svc.limiter.check_callback(
        snapshot.chat_id, callback.from_user.id, svc.rate_profile(snapshot.rate_profile)
    )
    if decision.allowed:
        return False
    await _record_usage(session, snapshot.chat_id, blocked_requests=1)
    if decision.notify:
        await _safe_answer(callback, texts.GL_RATE_LIMITED, show_alert=True)
    else:
        await _safe_answer(callback, )
    return True


async def _render_page(
    callback: CallbackQuery,
    session: AsyncSession,
    settings: Settings,
    catalog_search: MeilisearchClient | None,
    row: object,
    offset: int,
    snapshot: svc.GroupConfigSnapshot | None = None,
) -> None:
    message = callback.message
    page_size = _effective_page_size(snapshot) if snapshot is not None else PAGE_SIZE
    summary = _is_summary(snapshot) if snapshot is not None else False
    try:
        result = await book_catalog.search(
            session, row.query, offset=offset, limit=page_size, meilisearch=catalog_search
        )
        hits, has_next = result
        total_hits = getattr(result, "total_hits", None)
    except MeilisearchError as error:
        await session.rollback()
        log.warning("group librarian page failed (%s)", type(error).__name__)
        await _safe_answer(callback, texts.CATALOG_SEARCH_FAILED, show_alert=True)
        return
    await gl_repo.touch_session_offset(session, row, offset)
    await session.commit()
    if hits:
        text = _results_text(
            row.query, offset, hits, total_hits, page_size=page_size, summary=summary
        )
        kb = _results_kb(hits, row.id, offset, has_next, page_size=page_size)
    else:
        text, kb = texts.CATALOG_NO_RESULTS, None
    if await _edit(message, text, kb):
        await _safe_answer(callback, )
    else:
        await _safe_answer(callback, texts.GL_MESSAGE_GONE, show_alert=True)
    await _record_usage(session, row.chat_id, result_pages=1)


@group_router.callback_query(F.data.startswith("gl:p:"))
async def on_gl_page(
    callback: CallbackQuery,
    session: AsyncSession,
    settings: Settings,
    catalog_search: MeilisearchClient | None = None,
) -> None:
    match = PAGE_RE.fullmatch(callback.data or "")
    if match is None or int(match[2]) > MAX_OFFSET:
        await _safe_answer(callback, texts.INVALID_ACTION, show_alert=True)
        return
    context = await _callback_context(callback, session, int(match[1]))
    if context is None:
        return
    row, snapshot = context
    if await _callback_rate_limited(callback, session, snapshot):
        return
    await _render_page(
        callback, session, settings, catalog_search, row, int(match[2]), snapshot=snapshot
    )


@group_router.callback_query(F.data.startswith("gl:o:"))
async def on_gl_open(
    callback: CallbackQuery,
    session: AsyncSession,
    settings: Settings,
) -> None:
    match = OPEN_RE.fullmatch(callback.data or "")
    if match is None:
        await _safe_answer(callback, texts.INVALID_ACTION, show_alert=True)
        return
    context = await _callback_context(callback, session, int(match[1]))
    if context is None:
        return
    row, snapshot = context
    if await _callback_rate_limited(callback, session, snapshot):
        return
    entry = await book_catalog.get_entry(session, int(match[2]))
    if entry is None:
        await _safe_answer(callback, texts.CATALOG_BOOK_MISSING, show_alert=True)
        return
    text = texts.catalog_result(
        entry.file_name or "فایل بدون نام",
        entry.caption_preview,
        entry.file_size,
        entry.mime_type,
    )
    kb = keyboards.group_librarian_detail_kb(
        channel_post_url(settings.channel_catalog_channel_username, entry.message_id),
        row.id,
    )
    if await _edit(callback.message, text, kb):
        await _safe_answer(callback, )
    else:
        await _safe_answer(callback, texts.GL_MESSAGE_GONE, show_alert=True)
        return
    await _record_selection(session, row.chat_id, entry.message_id)


@group_router.callback_query(F.data.startswith("gl:back:"))
async def on_gl_back(
    callback: CallbackQuery,
    session: AsyncSession,
    settings: Settings,
    catalog_search: MeilisearchClient | None = None,
) -> None:
    match = BACK_RE.fullmatch(callback.data or "")
    if match is None:
        await _safe_answer(callback, texts.INVALID_ACTION, show_alert=True)
        return
    context = await _callback_context(callback, session, int(match[1]))
    if context is None:
        return
    row, snapshot = context
    if await _callback_rate_limited(callback, session, snapshot):
        return
    await _render_page(
        callback, session, settings, catalog_search, row, int(row.last_offset), snapshot=snapshot
    )


@group_router.callback_query(F.data.startswith("gl:all:"), flags={"book_form_input": True})
async def on_gl_all(
    callback: CallbackQuery,
    session: AsyncSession,
    settings: Settings,
    catalog_search: MeilisearchClient | None = None,
) -> None:
    """Show full results after a many-results suggestion was dismissed."""
    match = ALL_RE.fullmatch(callback.data or "")
    if match is None:
        await _safe_answer(callback, texts.INVALID_ACTION, show_alert=True)
        return
    context = await _callback_context(callback, session, int(match[1]))
    if context is None:
        return
    row, snapshot = context
    if await _callback_rate_limited(callback, session, snapshot):
        return
    await _render_page(
        callback, session, settings, catalog_search, row, 0, snapshot=snapshot
    )


@group_router.callback_query(F.data.startswith("gl:"))
async def on_gl_unknown(callback: CallbackQuery) -> None:
    await _safe_answer(callback, texts.INVALID_ACTION, show_alert=True)


# ---------------------------------------------------------------------------
# Private config: glcfg_ deep link + glcfg: FSM callbacks (private only).
# ---------------------------------------------------------------------------


async def _render_config(event, session: AsyncSession, row: object) -> None:
    topics = await gl_repo.list_topics(session, row.chat_id) if row.is_forum else []
    text = texts.group_librarian_config(
        **_snapshot_kwargs(row), known_topics=len(topics)
    )
    kb = keyboards.group_librarian_config_kb(
        enabled=bool(row.enabled),
        detection_mode=str(row.detection_mode),
        rate_profile=str(row.rate_profile),
        topic_mode=str(row.topic_mode),
        is_forum=bool(row.is_forum),
        results_format=str(getattr(row, "results_format", None) or "full"),
    )
    await show(event, text, kb)


async def handle_config_deeplink(
    message: Message, session: AsyncSession, state: FSMContext, bot: Bot, payload: str
) -> bool:
    """Consume a ``glcfg_`` deep link in private chat; True when handled."""
    if message.chat.type != "private" or message.from_user is None:
        return False
    token_hash = svc.config_link_hash(payload)
    if token_hash is None:
        await message.answer(texts.GL_CONFIG_LINK_EXPIRED)
        return True
    row = await gl_repo.get_group_by_config_link_hash(session, token_hash)
    if (
        row is None
        or row.config_link_expires_at is None
        or _session_expired(type("R", (), {"expires_at": row.config_link_expires_at})())
        or row.lifecycle_status != "present"
    ):
        await message.answer(texts.GL_CONFIG_LINK_EXPIRED)
        return True
    if not await svc.is_group_admin(bot, row.chat_id, message.from_user.id):
        await message.answer(texts.GL_NOT_ADMIN)
        return True
    await gl_repo.consume_config_link(session, row.chat_id)
    await gl_repo.record_group_admin(session, row.chat_id, message.from_user.id)
    await session.commit()
    await state.set_state(LibrarianConfig.main)
    await state.update_data(librarian_group_id=row.chat_id)
    await _render_config(message, session, row)
    return True


async def _config_context(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession, bot: Bot
) -> object | None:
    data = await state.get_data()
    group_id = data.get("librarian_group_id")
    if not isinstance(group_id, int):
        await _safe_answer(callback, texts.GL_CONFIG_LINK_EXPIRED, show_alert=True)
        return None
    row = await gl_repo.get_group(session, group_id)
    if row is None or row.lifecycle_status != "present":
        await _safe_answer(callback, texts.GL_CONFIG_LINK_EXPIRED, show_alert=True)
        return None
    if not await svc.is_group_admin(bot, group_id, callback.from_user.id):
        await _safe_answer(callback, texts.GL_NOT_ADMIN, show_alert=True)
        return None
    return row


async def _config_mutate(
    callback: CallbackQuery,
    state: FSMContext,
    session: AsyncSession,
    bot: Bot,
    **fields: object,
) -> None:
    row = await _config_context(callback, state, session, bot)
    if row is None:
        return
    await gl_repo.update_settings(session, row.chat_id, **fields)
    await gl_repo.record_group_admin(session, row.chat_id, callback.from_user.id)
    chat_id = row.chat_id
    await session.commit()
    svc.invalidate_snapshot(chat_id)
    session.expire_all()
    fresh = await gl_repo.get_group(session, chat_id)
    await _safe_answer(callback, )
    await _render_config(callback, session, fresh or row)


@private_router.callback_query(F.data == "glcfg:toggle", flags={"book_form_input": True})
async def on_config_toggle(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession, bot: Bot
) -> None:
    row = await _config_context(callback, state, session, bot)
    if row is None:
        return
    await _config_mutate(
        callback, state, session, bot, enabled=not bool(row.enabled)
    )


@private_router.callback_query(
    F.data.startswith("glcfg:detect:"), flags={"book_form_input": True}
)
async def on_config_detect(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession, bot: Bot
) -> None:
    mode = (callback.data or "").removeprefix("glcfg:detect:")
    if mode not in ("command", "all_messages", "ready_only", "every_message"):
        await _safe_answer(callback, texts.INVALID_ACTION, show_alert=True)
        return
    await _config_mutate(callback, state, session, bot, detection_mode=mode)


@private_router.callback_query(
    F.data.startswith("glcfg:rate:"), flags={"book_form_input": True}
)
async def on_config_rate(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession, bot: Bot
) -> None:
    profile = (callback.data or "").removeprefix("glcfg:rate:")
    if profile not in svc.RATE_PROFILES:
        await _safe_answer(callback, texts.INVALID_ACTION, show_alert=True)
        return
    await _config_mutate(callback, state, session, bot, rate_profile=profile)


@private_router.callback_query(
    F.data.startswith("glcfg:fmt:"), flags={"book_form_input": True}
)
async def on_config_results_format(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession, bot: Bot
) -> None:
    fmt = (callback.data or "").removeprefix("glcfg:fmt:")
    if fmt not in ("full", "summary"):
        await _safe_answer(callback, texts.INVALID_ACTION, show_alert=True)
        return
    await _config_mutate(callback, state, session, bot, results_format=fmt)


@private_router.callback_query(
    F.data.startswith("glcfg:topicmode:"), flags={"book_form_input": True}
)
async def on_config_topic_mode(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession, bot: Bot
) -> None:
    mode = (callback.data or "").removeprefix("glcfg:topicmode:")
    if mode not in ("all", "selected", "excluding"):
        await _safe_answer(callback, texts.INVALID_ACTION, show_alert=True)
        return
    await _config_mutate(callback, state, session, bot, topic_mode=mode)


async def _render_topics(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession, row: object, page: int
) -> None:
    topic_rows = await gl_repo.list_topics(session, row.chat_id)
    all_tuples = [
        (t.thread_id, t.name, t.enabled_override, bool(t.is_closed)) for t in topic_rows
    ]
    if getattr(row, "is_forum", False) and all(t[0] != 1 for t in all_tuples):
        all_tuples.insert(0, (1, None, None, False))  # General is always listed
    total_pages = max(1, (len(all_tuples) + TOPICS_PER_PAGE - 1) // TOPICS_PER_PAGE)
    page = min(max(page, 0), total_pages - 1)
    await state.update_data(librarian_topics_page=page)
    tuples = all_tuples[page * TOPICS_PER_PAGE : (page + 1) * TOPICS_PER_PAGE]
    await _safe_answer(callback, )
    await show(
        callback,
        texts.group_librarian_topics(tuples),
        keyboards.group_librarian_topics_kb(tuples, page=page, total_pages=total_pages),
    )


@private_router.callback_query(
    F.data.startswith("glcfg:topics:"), flags={"book_form_input": True}
)
async def on_config_topics(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession, bot: Bot
) -> None:
    match = TOPICS_PAGE_RE.fullmatch(callback.data or "")
    if match is None:
        await _safe_answer(callback, texts.INVALID_ACTION, show_alert=True)
        return
    row = await _config_context(callback, state, session, bot)
    if row is None:
        return
    await _render_topics(callback, state, session, row, int(match[1]))


@private_router.callback_query(
    F.data.startswith("glcfg:topic:"), flags={"book_form_input": True}
)
async def on_config_topic_toggle(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession, bot: Bot
) -> None:
    match = TOPIC_RE.fullmatch(callback.data or "")
    if match is None:
        await _safe_answer(callback, texts.INVALID_ACTION, show_alert=True)
        return
    row = await _config_context(callback, state, session, bot)
    if row is None:
        return
    topic = await gl_repo.get_topic(session, row.chat_id, int(match[1]))
    if topic is None:
        # Synthesized General row: toggling it creates the topic first.
        await gl_repo.observe_topic(session, row.chat_id, int(match[1]))
        current_override = None
        topic_thread_id = int(match[1])
    else:
        current_override = topic.enabled_override
        topic_thread_id = topic.thread_id
    next_override = False if current_override is True else (
        None if current_override is False else True
    )
    await gl_repo.set_topic_override(session, row.chat_id, topic_thread_id, next_override)
    chat_id = row.chat_id
    await session.commit()
    session.expire_all()
    fresh_row = await gl_repo.get_group(session, chat_id)
    data = await state.get_data()
    page = data.get("librarian_topics_page", 0)
    await _render_topics(
        callback, state, session, fresh_row or row,
        page if isinstance(page, int) else 0,
    )


@private_router.callback_query(F.data == "glcfg:stats", flags={"book_form_input": True})
async def on_config_stats(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession, bot: Bot
) -> None:
    row = await _config_context(callback, state, session, bot)
    if row is None:
        return
    from datetime import date as _date

    stats = await gl_repo.group_stats(session, row.chat_id, _date.today())
    popular = await gl_repo.top_books(session, row.chat_id, limit=5)
    top = [
        (catalog_book_title(name, None, None, message_id), selections)
        for message_id, name, selections in popular
    ]
    await _safe_answer(callback, )
    await show(
        callback, texts.group_librarian_stats(stats, top), keyboards.group_librarian_stats_kb()
    )


@private_router.callback_query(F.data == "glcfg:home", flags={"book_form_input": True})
async def on_config_home(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession, bot: Bot
) -> None:
    row = await _config_context(callback, state, session, bot)
    if row is None:
        return
    await _safe_answer(callback, )
    await _render_config(callback, session, row)


@private_router.message(F.text == keyboards.LIBRARIAN_MY_GROUPS_LABEL)
async def on_my_groups_text(
    message: Message, session: AsyncSession, bot: Bot
) -> None:
    if message.from_user is None:
        return
    rows = await gl_repo.list_admin_groups(session, message.from_user.id)
    groups = []
    for row in rows:
        if await svc.is_group_admin(bot, row.chat_id, message.from_user.id):
            groups.append((row.chat_id, row.title, bool(row.enabled)))
    if not groups:
        await message.answer(
            "📚 گروه فعالی که ادمینش باشی پیدا نشد. "
            "ربات را به گروهت اضافه کن و در گروه /bookzma بزن."
        )
        return
    await message.answer(
        "📚 کتابدار گروه‌های تو — یکی را برای تنظیمات انتخاب کن:",
        reply_markup=keyboards.group_librarian_my_groups_kb(groups),
    )


@private_router.callback_query(
    F.data.startswith("glcfg:group:"), flags={"book_form_input": True}
)
async def on_config_group_select(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession, bot: Bot
) -> None:
    match = GROUP_SELECT_RE.fullmatch(callback.data or "")
    if match is None:
        await _safe_answer(callback, texts.INVALID_ACTION, show_alert=True)
        return
    chat_id = int(match[1])
    row = await gl_repo.get_group(session, chat_id)
    if row is None or row.lifecycle_status != "present":
        await _safe_answer(callback, texts.GL_CONFIG_LINK_EXPIRED, show_alert=True)
        return
    if not await svc.is_group_admin(bot, chat_id, callback.from_user.id):
        await _safe_answer(callback, texts.GL_NOT_ADMIN, show_alert=True)
        return
    await gl_repo.record_group_admin(session, chat_id, callback.from_user.id)
    await session.commit()
    await state.set_state(LibrarianConfig.main)
    await state.update_data(librarian_group_id=chat_id)
    await _safe_answer(callback)
    await _render_config(callback, session, row)


@private_router.callback_query(F.data.startswith("glcfg:"), flags={"book_form_input": True})
async def on_config_unknown(callback: CallbackQuery) -> None:
    await _safe_answer(callback, texts.INVALID_ACTION, show_alert=True)
