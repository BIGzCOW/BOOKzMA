"""Group librarian domain logic (GL-01): detector, limiter, caches, predicates.

Pure and Telegram-free except for the admin-status cache, which takes a
``bot`` object with ``get_chat_member``. Process-local state follows D-04.
"""

import hashlib
import logging
import re
import secrets
import time
from collections import deque
from dataclasses import dataclass

from BOOKzMA.services.catalog_text import normalize_catalog_text

log = logging.getLogger(__name__)

GROUP_CHAT_TYPES = frozenset({"group", "supergroup"})
ADMIN_STATUSES = frozenset({"creator", "administrator"})
BOT_ROLE_BY_STATUS = {
    "creator": "creator",
    "administrator": "administrator",
    "member": "member",
    "restricted": "restricted",
}
CONFIG_LINK_PREFIX = "glcfg_"
_CONFIG_LINK_PATTERN = re.compile(r"glcfg_[A-Za-z0-9_-]{32}\Z")
CONFIG_LINK_TTL_SECONDS = 600
SNAPSHOT_TTL_SECONDS = 60
ADMIN_CACHE_TTL_SECONDS = 60
SESSION_TTL_MINUTES = 30
_TRACKED_LIMIT = 4096
MAX_DETECTOR_WORDS = 12

# ---------------------------------------------------------------------------
# Request detector (all-messages mode): explicit intent only, pure function.
# ---------------------------------------------------------------------------

_GREETING_RE = re.compile(r"^(?:سلام|دوستان|لطفا|ببخشید|آیا)\s+")
_REJECT_MARKERS = ("http://", "https://", "t.me", "@")

# Words that, when they are the whole extracted query, carry no search intent.
_GENERIC_QUERIES = frozenset(
    {
        "کتاب",
        "کتابی",
        "کتاب‌ها",
        "کتابها",
        "کتابهای",
        "کتاب های",
        "کتب",
        "کسی",
        "رمان",
        "داستان",
        "نسخه",
        "نسخه‌ای",
    }
)

# Leading book/article words to strip from a captured candidate (longest first).
_LEADING_BOOK_PHRASES = (
    "کتابی به اسم",
    "کتابی با نام",
    "نسخه فارسی",
    "نسخه‌ای از",
    "نسخه از",
    "کتاب‌های",
    "کتابها",
    "کتاب های",
    "ها",
    "های",
    "کتابی",
    "کتاب",
    "کتب",
    "رمان",
    "داستان",
    "نسخه",
)

# Trailing request/question markers to strip from a captured candidate.
_TRAILING_MARKER_RE = re.compile(
    r"\s+(?:رو|را)\s+(?:کسی\s+)?"
    r"(?:داره|دارید|دارین|دارند|موجوده|موجود|پیدا\s*میشه|می\s*خوام|میخوام|هست|خبر\s*دار)"
    r"\s*$",
    re.IGNORECASE,
)

# Negative signal: a past-tense reading statement, not a search request.
_NEGATIVE_STATEMENT_RE = re.compile(
    r"\b(خوندم|خواندیم|خوانده‌ام|خوندی|خوانده‌ای|خواند|خوانده)\b"
)

_PATTERNS = (
    # کسی کتاب <title> رو داره / دارید / دارین / دارند
    re.compile(r"^کسی\s+کتاب\s+(.+?)\s+(?:رو|را)\s+(?:داره|دارید|دارند|دارند)\s*$"),
    # کسی <title> رو داره / دارید / دارین / دارند
    re.compile(r"^کسی\s+(.+?)\s+(?:رو|را)\s+(?:داره|دارند|دارند)\s*$"),
    # آیا کسی <title> رو داره
    re.compile(r"^آیا\s+(?:کسی\s+)?(.+?)\s+(?:رو|را)\s+(?:داره|دارند|دارند)\s*$"),
    # <title> رو سراغ دارید / دارین / داری
    re.compile(r"^(.+?)\s+(?:رو|را)\s+سراغ\s+(?:دارید|دارند|داری)\s*$"),
    # کسی از کتاب <title> خبر داره / دارند
    re.compile(r"^کسی\s+از\s+(?:کتاب\s+)?(.+?)\s+خبر\s+(?:داره|دارند)\s*$"),
    # کتاب <title> موجوده / پیدا میشه / هست
    re.compile(r"^کتاب\s+(.+?)\s+(?:موجوده|موجود|پیدا\s*میشه|پیدا\s*شد|هست)\s*$"),
    # دنبال کتاب <title> می‌گردم / هستم
    re.compile(r"^دنبال\s+کتاب\s+(.+?)\s+(?:می\s*گردم|هستم)\s*$"),
    # دنبال کتاب <title> (بدون فعل انتهایی)
    re.compile(r"^دنبال\s+کتاب\s+(.+?)\s*$"),
    # دنبال <title> هستم / می‌گردم
    re.compile(r"^دنبال\s+(.+?)\s+(?:می\s*گردم|هستم)\s*$"),
    # کسی نسخه‌ای از کتاب <title> داره   (ZWNJ -> space after normalization)
    re.compile(r"^کسی\s+نسخه\s+ای\s+(?:از\s+)?کتاب\s+(.+?)\s+داره\s*$"),
    # نسخه‌ای از <title> دارید؟
    re.compile(r"^نسخه\s+ای\s+از\s+(.+?)\s+دارید\s*$"),
    # نسخه فارسی <title> رو می‌خوام
    re.compile(r"^نسخه\s+فارسی\s+(.+?)\s+رو\s+می\s*خوام\s*$"),
    # کتاب <title> رو می‌خوام
    re.compile(r"^کتاب\s+(.+?)\s+رو\s+می\s*خوام\s*$"),
    # <title> رو می‌خوام
    re.compile(r"^(.+?)\s+رو\s+می\s*خوام\s*$"),
    # میخوام کتاب <title>
    re.compile(r"^می\s*خوام\s+کتاب\s+(.+?)(?:\s+رو\s+بخونم)?\s*$"),
    # برای کتاب <title> دنبال فایل می‌گردم
    re.compile(r"^برای\s+کتاب\s+(.+?)\s+دنبال\s+فایل\s+می\s*گردم\s*$"),
    # کتابی به اسم / با نام <title>
    re.compile(r"^کتابی\s+(?:به\s+اسم|با\s+نام)\s+(.+?)\s*$"),
    # direct: <book-word> <title> (last resort; book-word incl. plural comes first)
    re.compile(
        r"^(?:کتاب‌های|کتابهای|کتاب‌ها|کتاب های|کتابی?(?:ها)?|کتب|رمان|داستان)\s+(.+?)\s*$"
    ),
    # generic: <title> رو کسی داره / دارید / دارین / دارند
    re.compile(
        r"^(.+?)\s+(?:رو|را)\s+(?:کسی\s+)?(?:داره|دارید|دارند|دارند)\s*$"
    ),
    # English requests
    re.compile(r"^(?:does anyone have|looking for)\s+(.+?)\s*$", re.IGNORECASE),
)


def _clean_detected_query(candidate: str) -> str | None:
    """Strip leading book-words and trailing markers from a captured candidate."""
    candidate = candidate.strip(" ؟!،.:")
    for phrase in _LEADING_BOOK_PHRASES:
        if candidate == phrase:
            return None
        if candidate.startswith(phrase + " "):
            candidate = candidate[len(phrase) :].strip(" ؟!،.:")
            break
    candidate = _TRAILING_MARKER_RE.sub("", candidate).strip(" ؟!،.:")
    candidate = re.sub(r"\s+", " ", candidate).strip()
    if len(candidate) < 2 or candidate in _GENERIC_QUERIES:
        return None
    return candidate[:120]


def detect_query(text: str | None) -> str | None:
    """Return the normalized book query an all-messages text asks for, or None.

    Cheap pure checks run first so the reject path allocates nothing big:
    no DB, no Telegram objects.
    """
    if not text or "\n" in text or "\r" in text:
        return None
    stripped = text.strip()
    if not stripped or stripped.startswith("/"):
        return None
    lowered = stripped.lower()
    if any(marker in lowered for marker in _REJECT_MARKERS):
        return None
    normalized = normalize_catalog_text(stripped).strip(" ؟!،.")
    if not normalized or len(normalized) > 120:
        return None
    if len(normalized.split()) > MAX_DETECTOR_WORDS:
        return None
    # A past-tense reading statement is not a search request.
    if _NEGATIVE_STATEMENT_RE.search(normalized):
        return None
    candidate = normalized
    for _ in range(3):
        stripped_candidate = _GREETING_RE.sub("", candidate).strip()
        if stripped_candidate == candidate:
            break
        candidate = stripped_candidate
    for pattern in _PATTERNS:
        match = pattern.match(candidate)
        if match is None:
            continue
        query = _clean_detected_query(match.group(1))
        if query is not None:
            return query
    return None


def librarian_command(text: str | None) -> str | None:
    """Return ``search``/``bookzma`` for librarian command texts, else None."""
    if not text:
        return None
    command = text.split(maxsplit=1)[0].split("@", maxsplit=1)[0]
    if command in ("/search", "/bookzma"):
        return command[1:]
    return None


EVERY_MESSAGE_MAX_CHARS = 80


def every_message_query(text: str | None) -> str | None:
    """Query for every-message mode: short plain texts only, else None."""
    if not text or "\n" in text or "\r" in text:
        return None
    stripped = text.strip()
    if not stripped or stripped.startswith("/"):
        return None
    lowered = stripped.lower()
    if any(marker in lowered for marker in _REJECT_MARKERS):
        return None
    normalized = normalize_catalog_text(stripped).strip(" ؟?!،.")
    if len(normalized) < 2 or len(normalized) > EVERY_MESSAGE_MAX_CHARS:
        return None
    return normalized[:120]


def is_librarian_event(event: object) -> bool:
    """DB-free membership-exemption predicate for message/callback updates.

    Channel membership is only enforced in private chats: every
    group/supergroup event is exempt (librarian searches in any detection
    mode, ambient messages, and service messages such as member joins),
    plus the private ``glcfg:`` configuration callbacks.
    """
    callback_data = getattr(event, "data", None)
    if callback_data and str(callback_data).startswith("glcfg:"):
        return True
    chat = getattr(event, "chat", None)
    if chat is None:
        chat = getattr(getattr(event, "message", None), "chat", None)
    return getattr(chat, "type", None) in GROUP_CHAT_TYPES


# ---------------------------------------------------------------------------
# Config-link tokens (buddy-invite pattern: SHA-256 of the payload stored).
# ---------------------------------------------------------------------------


def create_config_link_token() -> tuple[str, str]:
    payload = f"{CONFIG_LINK_PREFIX}{secrets.token_urlsafe(24)}"
    return payload, hashlib.sha256(payload.encode()).hexdigest()


def config_link_hash(payload: str | None) -> str | None:
    if payload is None or _CONFIG_LINK_PATTERN.fullmatch(payload) is None:
        return None
    return hashlib.sha256(payload.encode()).hexdigest()


# ---------------------------------------------------------------------------
# Effective-enabled / topic predicates (single source of truth).
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class GroupConfigSnapshot:
    chat_id: int
    chat_type: str
    title: str | None
    is_forum: bool
    lifecycle_status: str
    bot_role: str | None
    enabled: bool
    detection_mode: str
    topic_mode: str
    rate_profile: str
    results_format: str = "full"

    @property
    def effectively_enabled(self) -> bool:
        return self.enabled and self.lifecycle_status == "present"


def snapshot_from_row(row: object) -> GroupConfigSnapshot:
    return GroupConfigSnapshot(
        chat_id=int(row.chat_id),
        chat_type=str(row.chat_type),
        title=row.title,
        is_forum=bool(row.is_forum),
        lifecycle_status=str(row.lifecycle_status),
        bot_role=row.bot_role,
        enabled=bool(row.enabled),
        detection_mode=str(row.detection_mode),
        topic_mode=str(row.topic_mode),
        rate_profile=str(row.rate_profile),
        results_format=str(getattr(row, "results_format", None) or "full"),
    )


def is_topic_allowed(
    *,
    is_forum: bool,
    thread_id: int | None,
    topic_mode: str,
    enabled_override: bool | None,
) -> bool:
    if not is_forum or thread_id is None:
        return True
    if enabled_override is not None:
        return enabled_override
    return topic_mode != "selected"


def topic_allowed_for(
    snapshot: GroupConfigSnapshot, thread_id: int | None, topic_row: object | None
) -> bool:
    override = getattr(topic_row, "enabled_override", None) if topic_row else None
    return is_topic_allowed(
        is_forum=snapshot.is_forum,
        thread_id=thread_id,
        topic_mode=snapshot.topic_mode,
        enabled_override=override,
    )


def bot_role_from_status(status: object) -> str | None:
    value = getattr(status, "value", status)
    return BOT_ROLE_BY_STATUS.get(str(value))


# ---------------------------------------------------------------------------
# In-process caches: config snapshots + Telegram admin status (60 s each).
# ---------------------------------------------------------------------------

_snapshot_cache: dict[int, tuple[GroupConfigSnapshot, float]] = {}
_admin_cache: dict[tuple[int, int], tuple[bool, float]] = {}


def invalidate_snapshot(chat_id: int | None = None) -> None:
    if chat_id is None:
        _snapshot_cache.clear()
    else:
        _snapshot_cache.pop(chat_id, None)


def invalidate_admin_cache(chat_id: int | None = None) -> None:
    if chat_id is None:
        _admin_cache.clear()
        return
    for key in [key for key in _admin_cache if key[0] == chat_id]:
        _admin_cache.pop(key, None)


def evict_user_admin_cache(user_id: int) -> None:
    for key in [key for key in _admin_cache if key[1] == user_id]:
        _admin_cache.pop(key, None)


def _bounded(cache: dict) -> None:
    if len(cache) >= _TRACKED_LIMIT:
        now = time.monotonic()
        stale = [key for key, (_, expiry) in cache.items() if expiry <= now]
        for key in stale:
            cache.pop(key, None)
        if len(cache) >= _TRACKED_LIMIT:
            cache.clear()


async def get_snapshot(session: object, chat_id: int) -> GroupConfigSnapshot | None:
    cached = _snapshot_cache.get(chat_id)
    if cached is not None and cached[1] > time.monotonic():
        return cached[0]
    from BOOKzMA.repositories import group_librarian as repo

    row = await repo.get_group(session, chat_id)
    if row is None:
        _snapshot_cache.pop(chat_id, None)
        return None
    snapshot = snapshot_from_row(row)
    _bounded(_snapshot_cache)
    _snapshot_cache[chat_id] = (snapshot, time.monotonic() + SNAPSHOT_TTL_SECONDS)
    return snapshot


async def is_group_admin(bot: object, chat_id: int, user_id: int) -> bool:
    """Creator/administrator of that group (cached 60 s; chat_member invalidates)."""
    key = (chat_id, user_id)
    cached = _admin_cache.get(key)
    if cached is not None and cached[1] > time.monotonic():
        return cached[0]
    try:
        member = await bot.get_chat_member(chat_id, user_id)
    except Exception as error:
        log.warning("group admin check failed (%s)", type(error).__name__)
        return False
    status = getattr(member, "status", None)
    value = getattr(status, "value", status)
    allowed = str(value) in ADMIN_STATUSES
    _bounded(_admin_cache)
    _admin_cache[key] = (allowed, time.monotonic() + ADMIN_CACHE_TTL_SECONDS)
    return allowed


# ---------------------------------------------------------------------------
# Anti-spam limiter: sliding windows + identical-query dedupe (per profile).
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class RateProfile:
    user_searches_per_minute: int
    group_searches_per_minute: int
    user_callbacks_per_minute: int
    dedupe_window_seconds: int


RATE_PROFILES: dict[str, RateProfile] = {
    "calm": RateProfile(3, 10, 10, 120),
    "standard": RateProfile(6, 30, 20, 60),
    "open": RateProfile(10, 40, 30, 45),
}


def rate_profile(name: str | None) -> RateProfile:
    return RATE_PROFILES.get(name or "", RATE_PROFILES["standard"])


@dataclass(frozen=True)
class LimiterDecision:
    allowed: bool
    blocked: bool = False
    duplicate: bool = False
    notify: bool = False


class LibrarianLimiter:
    """Synchronous check-and-record; no awaits between check and record."""

    def __init__(self) -> None:
        self._search_hits: dict[tuple[int, int], deque[float]] = {}
        self._group_hits: dict[int, deque[float]] = {}
        self._callback_hits: dict[tuple[int, int], deque[float]] = {}
        self._dedupe: dict[tuple[int, int, str], float] = {}
        self._notified_until: dict[tuple[int, int], float] = {}

    def reset(self) -> None:
        self._search_hits.clear()
        self._group_hits.clear()
        self._callback_hits.clear()
        self._dedupe.clear()
        self._notified_until.clear()

    def _window(self, hits: deque[float], now: float, seconds: float) -> None:
        cutoff = now - seconds
        while hits and hits[0] <= cutoff:
            hits.popleft()

    def _cleanup(self, now: float) -> None:
        for store in (self._search_hits, self._callback_hits):
            stale = [k for k, hits in store.items() if not hits or hits[-1] <= now - 60]
            for key in stale:
                store.pop(key, None)
        stale_groups = [
            k for k, hits in self._group_hits.items() if not hits or hits[-1] <= now - 60
        ]
        for key in stale_groups:
            self._group_hits.pop(key, None)
        for key in [k for k, ts in self._dedupe.items() if ts <= now - 120]:
            self._dedupe.pop(key, None)

    def check_search(
        self, chat_id: int, user_id: int, profile: RateProfile, query: str
    ) -> LimiterDecision:
        now = time.monotonic()
        if len(self._search_hits) >= _TRACKED_LIMIT:
            self._cleanup(now)
        dedupe_key = (chat_id, user_id, normalize_catalog_text(query))
        last = self._dedupe.get(dedupe_key)
        if last is not None and now - last < profile.dedupe_window_seconds:
            return LimiterDecision(allowed=False, duplicate=True)
        user_hits = self._search_hits.setdefault((chat_id, user_id), deque())
        self._window(user_hits, now, 60)
        group_hits = self._group_hits.setdefault(chat_id, deque())
        self._window(group_hits, now, 60)
        if (
            len(user_hits) >= profile.user_searches_per_minute
            or len(group_hits) >= profile.group_searches_per_minute
        ):
            notify = self._notified_until.get((chat_id, user_id), 0) <= now
            if notify:
                self._notified_until[(chat_id, user_id)] = now + 60
            return LimiterDecision(allowed=False, blocked=True, notify=notify)
        user_hits.append(now)
        group_hits.append(now)
        self._dedupe[dedupe_key] = now
        return LimiterDecision(allowed=True)

    def check_callback(
        self, chat_id: int, user_id: int, profile: RateProfile
    ) -> LimiterDecision:
        now = time.monotonic()
        if len(self._callback_hits) >= _TRACKED_LIMIT:
            self._cleanup(now)
        hits = self._callback_hits.setdefault((chat_id, user_id), deque())
        self._window(hits, now, 60)
        if len(hits) >= profile.user_callbacks_per_minute:
            notify = self._notified_until.get((chat_id, user_id), 0) <= now
            if notify:
                self._notified_until[(chat_id, user_id)] = now + 60
            return LimiterDecision(allowed=False, blocked=True, notify=notify)
        hits.append(now)
        return LimiterDecision(allowed=True)


limiter = LibrarianLimiter()
