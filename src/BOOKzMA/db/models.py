from datetime import date, datetime, time

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    Computed,
    ForeignKey,
    Integer,
    Index,
    CheckConstraint,
    String,
    Text,
    Time,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column

from BOOKzMA.constants import DEFAULT_TIMEZONE
from BOOKzMA.db.base import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    display_name: Mapped[str | None] = mapped_column(String(128))
    username: Mapped[str | None] = mapped_column(String(64))
    broadcast_unavailable: Mapped[bool] = mapped_column(default=False, server_default="false")
    timezone: Mapped[str] = mapped_column(
        String(64), default=DEFAULT_TIMEZONE, server_default=DEFAULT_TIMEZONE
    )
    leaderboard_opt_out: Mapped[bool] = mapped_column(default=False, server_default="false")
    weekly_summary_opt_out: Mapped[bool] = mapped_column(default=False, server_default="false")
    first_read_date: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    onboarded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # comeback streak (S-07): دورهٔ بازگشت فعال و پاداش جمع‌شده
    broken_streak_days: Mapped[int | None] = mapped_column(Integer)
    comeback_bonus_days: Mapped[int] = mapped_column(default=0, server_default="0")
    comeback_base_day: Mapped[date | None] = mapped_column(Date)


class ReadingLog(Base):
    __tablename__ = "reading_logs"
    __table_args__ = (Index("ix_reading_logs_day", "day"),)

    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class UserBook(Base):
    __tablename__ = "user_books"
    __table_args__ = (
        CheckConstraint(
            "total_pages IS NULL OR total_pages BETWEEN 1 AND 100000",
            name="ck_user_book_total_pages",
        ),
        CheckConstraint(
            "status IN ('planned', 'reading', 'finished', 'archived')",
            name="ck_user_book_status",
        ),
        UniqueConstraint("user_id", "catalog_message_id", name="uq_user_book_catalog_message"),
        Index("ix_user_books_user_status", "user_id", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"))
    title: Mapped[str] = mapped_column(String(200))
    author: Mapped[str | None] = mapped_column(String(200))
    note: Mapped[str | None] = mapped_column(Text)
    total_pages: Mapped[int | None] = mapped_column(Integer, nullable=True)
    catalog_message_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("book_catalog_entries.message_id", ondelete="SET NULL")
    )
    status: Mapped[str] = mapped_column(String(16), default="reading", server_default="reading")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    restored_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    page_count_set_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SupportTicket(Base):
    __tablename__ = "support_tickets"
    __table_args__ = (
        CheckConstraint(
            "status IN ('open', 'resolved', 'closed')", name="ck_support_ticket_status"
        ),
        Index("ix_support_tickets_user_status", "user_id", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(String(16), default="open", server_default="open")
    category: Mapped[str | None] = mapped_column(String(32), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class SupportEvent(Base):
    __tablename__ = "support_events"
    __table_args__ = (
        CheckConstraint(
            "kind IN ('user_message', 'admin_reply', 'status_change')",
            name="ck_support_event_kind",
        ),
        Index("ix_support_events_created_at", "created_at"),
        Index("ix_support_events_ticket_id", "ticket_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    ticket_id: Mapped[int] = mapped_column(ForeignKey("support_tickets.id", ondelete="CASCADE"))
    actor_id: Mapped[int] = mapped_column(BigInteger)
    kind: Mapped[str] = mapped_column(String(24))
    source_message_id: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class SupportBlock(Base):
    __tablename__ = "support_blocks"

    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    admin_id: Mapped[int] = mapped_column(BigInteger)
    blocked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class BookCatalogEntry(Base):
    __tablename__ = "book_catalog_entries"
    __table_args__ = (
        UniqueConstraint("source_row_id", name="uq_book_catalog_source_row"),
        Index("ix_book_catalog_file_name_message_id", "file_name", "message_id"),
        Index("ix_book_catalog_search_vector", "search_vector", postgresql_using="gin"),
    )

    message_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    source_row_id: Mapped[int] = mapped_column(BigInteger)
    file_name: Mapped[str | None] = mapped_column(Text)
    caption_preview: Mapped[str | None] = mapped_column(String(512))
    caption_search: Mapped[str] = mapped_column(Text, default="", server_default="")
    search_text: Mapped[str] = mapped_column(Text, default="", server_default="")
    media_type: Mapped[str | None] = mapped_column(String(32))
    mime_type: Mapped[str | None] = mapped_column(String(255))
    file_size: Mapped[int | None] = mapped_column(BigInteger)
    posted_at: Mapped[str | None] = mapped_column(String(64))
    bot_file_id: Mapped[str | None] = mapped_column(String(512))
    document_hash: Mapped[str | None] = mapped_column(String(64))
    search_vector: Mapped[str] = mapped_column(
        TSVECTOR,
        Computed(
            "to_tsvector('simple'::regconfig, coalesce(search_text, ''))",
            persisted=True,
        ),
    )


class BookCatalogSyncState(Base):
    __tablename__ = "book_catalog_sync_state"

    key: Mapped[str] = mapped_column(String(32), primary_key=True)
    source_row_id: Mapped[int] = mapped_column(BigInteger, default=0, server_default="0")
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(String(255))


class CatalogUsageDay(Base):
    __tablename__ = "catalog_usage_days"
    __table_args__ = (
        CheckConstraint(
            "searches >= 0 AND result_pages >= 0 AND results_shown >= 0 "
            "AND empty_searches >= 0 AND downloads_succeeded >= 0 AND downloads_failed >= 0 "
            "AND inline_searches >= 0 AND inline_results_shown >= 0 AND inline_empty_searches >= 0",
            name="ck_catalog_usage_day_nonnegative",
        ),
    )

    day: Mapped[date] = mapped_column(Date, primary_key=True)
    searches: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    result_pages: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    results_shown: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    empty_searches: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    downloads_succeeded: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    downloads_failed: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    inline_searches: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    inline_results_shown: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    inline_empty_searches: Mapped[int] = mapped_column(Integer, default=0, server_default="0")


class BookCatalogIndexOutbox(Base):
    __tablename__ = "book_catalog_index_outbox"
    __table_args__ = (
        UniqueConstraint("message_id", name="uq_book_catalog_outbox_message"),
        CheckConstraint("operation IN ('upsert', 'delete')", name="ck_book_catalog_outbox_op"),
        Index("ix_book_catalog_outbox_created", "created_at", "id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    message_id: Mapped[int] = mapped_column(BigInteger)
    operation: Mapped[str] = mapped_column(String(8))
    document: Mapped[dict | None] = mapped_column(JSONB)
    revision: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    last_error: Mapped[str | None] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PageLog(Base):
    __tablename__ = "page_logs"
    __table_args__ = (
        CheckConstraint("pages_read BETWEEN 1 AND 100000", name="ck_page_log_pages_read"),
        UniqueConstraint(
            "user_book_id",
            "source_message_id",
            name="uq_page_log_book_source_message",
        ),
        Index("ix_page_logs_day", "day"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_book_id: Mapped[int] = mapped_column(ForeignKey("user_books.id", ondelete="CASCADE"))
    day: Mapped[date] = mapped_column(Date)
    pages_read: Mapped[int] = mapped_column(Integer)
    source_message_id: Mapped[int] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class FreezeGiftOperation(Base):
    __tablename__ = "freeze_gift_operations"
    __table_args__ = (
        CheckConstraint("habit IN ('reading', 'mesbak')", name="ck_freeze_gift_habit"),
        CheckConstraint("audience IN ('all', 'mesbak')", name="ck_freeze_gift_audience"),
        CheckConstraint("requested_amount BETWEEN 1 AND 1000", name="ck_freeze_gift_amount"),
        CheckConstraint(
            "status IN ('pending', 'completed', 'cancelled')", name="ck_freeze_gift_status"
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    admin_id: Mapped[int] = mapped_column(BigInteger)
    habit: Mapped[str] = mapped_column(String(16))
    audience: Mapped[str] = mapped_column(String(16))
    requested_amount: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(16), default="pending", server_default="pending")
    preview_recipients: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    preview_units: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    preview_capped: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    preview_skipped: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    credited_recipients: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    credited_units: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    capped_recipients: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    skipped_recipients: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class FreezeGiftRecipient(Base):
    __tablename__ = "freeze_gift_recipients"
    __table_args__ = (
        CheckConstraint("preview_units >= 0", name="ck_freeze_gift_preview_units"),
        CheckConstraint("credited_units >= 0", name="ck_freeze_gift_credited_units"),
        CheckConstraint(
            "status IN ('pending', 'credited', 'capped', 'skipped')",
            name="ck_freeze_gift_recipient_status",
        ),
        Index("ix_freeze_gift_recipients_user", "user_id"),
    )

    operation_id: Mapped[int] = mapped_column(
        ForeignKey("freeze_gift_operations.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    preview_units: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    credited_units: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    status: Mapped[str] = mapped_column(String(16), default="pending", server_default="pending")


class StreakFreeze(Base):
    __tablename__ = "streak_freezes"
    __table_args__ = (
        CheckConstraint("kind IN ('earned', 'used', 'gifted')", name="ck_streak_freeze_kind"),
        CheckConstraint("habit IN ('reading', 'mesbak')", name="ck_streak_freeze_habit"),
        CheckConstraint("quantity > 0", name="ck_streak_freeze_quantity"),
        CheckConstraint(
            "(kind = 'gifted' AND operation_id IS NOT NULL) OR "
            "(kind IN ('earned', 'used') AND operation_id IS NULL)",
            name="ck_streak_freeze_operation",
        ),
        Index(
            "uq_streak_freeze_real_day",
            "user_id",
            "habit",
            "kind",
            "day",
            unique=True,
            postgresql_where=text("kind IN ('earned', 'used')"),
        ),
        UniqueConstraint("operation_id", "user_id", name="uq_streak_freeze_operation_user"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"))
    habit: Mapped[str] = mapped_column(String(16), default="reading", server_default="reading")
    kind: Mapped[str] = mapped_column(String(8))
    quantity: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    day: Mapped[date] = mapped_column(Date)
    operation_id: Mapped[int | None] = mapped_column(
        ForeignKey("freeze_gift_operations.id", ondelete="CASCADE")
    )


class ActivityDay(Base):
    __tablename__ = "activity_days"
    __table_args__ = (Index("ix_activity_days_day", "day"),)

    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    day: Mapped[date] = mapped_column(Date, primary_key=True)


class StreakAlert(Base):
    """dedup روزانهٔ هشدار «استریک در خطر» (S-08)."""

    __tablename__ = "streak_alerts"
    __table_args__ = (Index("ix_streak_alerts_day", "day"),)

    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    day: Mapped[date] = mapped_column(Date, primary_key=True)


class Badge(Base):
    """نشان دستاورد (G-01)؛ اهدا ایدمپوتنت با unique (user_id, code)."""

    __tablename__ = "badges"
    __table_args__ = (UniqueConstraint("user_id", "code", name="uq_badge_user_code"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"))
    code: Mapped[str] = mapped_column(String(32))
    awarded_day: Mapped[date] = mapped_column(Date)


class BuddyQueue(Base):
    """صف انتظار جفت‌شدن رفیق مطالعه (C-06)."""

    __tablename__ = "buddy_queue"

    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class BuddyInvite(Base):
    """One-time, expiring deep-link invitation to a known study buddy."""

    __tablename__ = "buddy_invites"
    __table_args__ = (Index("ix_buddy_invites_inviter_id", "inviter_id"),)

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    inviter_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class BuddyPair(Base):
    """Buddy relationship; a user may have many active pairs, but each pair is unique."""

    __tablename__ = "buddy_pairs"
    __table_args__ = (
        CheckConstraint("status IN ('active', 'ended')", name="ck_buddy_pair_status"),
        CheckConstraint("user_a <> user_b", name="ck_buddy_pair_distinct"),
        Index(
            "uq_buddy_pair_active_pair",
            "user_a",
            "user_b",
            unique=True,
            postgresql_where=text("status = 'active'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_a: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"))
    user_b: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(String(16), default="active", server_default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ended_by: Mapped[int | None] = mapped_column(BigInteger)
    last_nudge_on: Mapped[date | None] = mapped_column(Date)


class BroadcastCampaign(Base):
    __tablename__ = "broadcast_campaigns"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'sending', 'completed', 'cancelled')",
            name="ck_broadcast_campaign_status",
        ),
        CheckConstraint("audience IN ('all', 'mesbak')", name="ck_broadcast_campaign_audience"),
        CheckConstraint(
            "media_type IS NULL OR media_type IN ('photo', 'video')",
            name="ck_broadcast_campaign_media_type",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    admin_id: Mapped[int] = mapped_column(BigInteger)
    text: Mapped[str] = mapped_column(String(4096))
    status: Mapped[str] = mapped_column(String(16), default="pending", server_default="pending")
    audience: Mapped[str] = mapped_column(String(16), default="all", server_default="all")
    media_type: Mapped[str | None] = mapped_column(String(8))
    media_file_id: Mapped[str | None] = mapped_column(String(512))
    button_label: Mapped[str | None] = mapped_column(String(64))
    button_url: Mapped[str | None] = mapped_column(String(2048))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class BroadcastDelivery(Base):
    __tablename__ = "broadcast_deliveries"
    __table_args__ = (
        UniqueConstraint("campaign_id", "user_id", name="uq_broadcast_delivery_campaign_user"),
        Index("ix_broadcast_delivery_campaign_status", "campaign_id", "status"),
        CheckConstraint(
            "status IN ('pending', 'sending', 'sent', 'failed', 'cancelled')",
            name="ck_broadcast_delivery_status",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    campaign_id: Mapped[int] = mapped_column(
        ForeignKey("broadcast_campaigns.id", ondelete="CASCADE")
    )
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(String(16), default="pending", server_default="pending")
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    last_error: Mapped[str | None] = mapped_column(String(128))
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class DeletedAccount(Base):
    """سنگ‌قبر حساب حذف‌شده؛ بدون FK تا از حذف ردیف users جان سالم ببرد."""

    __tablename__ = "deleted_accounts"

    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    deleted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    reason: Mapped[str | None] = mapped_column(String(32))


class Reminder(Base):
    __tablename__ = "reminders"
    __table_args__ = (UniqueConstraint("user_id", "remind_at", name="uq_reminder_user_time"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"))
    remind_at: Mapped[time] = mapped_column(Time)
    last_sent_on: Mapped[date | None] = mapped_column(Date)
    attempt_date: Mapped[date | None] = mapped_column(Date)
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    retry_after_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class MesbakProfile(Base):
    __tablename__ = "mesbak_profiles"
    __table_args__ = (
        CheckConstraint("daily_goal BETWEEN 1 AND 5", name="ck_mesbak_profile_daily_goal"),
        CheckConstraint(
            "next_daily_goal IS NULL OR next_daily_goal BETWEEN 1 AND 5",
            name="ck_mesbak_profile_next_goal",
        ),
    )

    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    enabled: Mapped[bool] = mapped_column(default=False, server_default="false")
    league_opt_in: Mapped[bool] = mapped_column(default=False, server_default="false")
    daily_goal: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    next_daily_goal: Mapped[int | None] = mapped_column(Integer)
    goal_effective_on: Mapped[date | None] = mapped_column(Date)
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MesbakEntry(Base):
    __tablename__ = "mesbak_entries"
    __table_args__ = (
        CheckConstraint("slot BETWEEN 1 AND 5", name="ck_mesbak_entry_slot"),
        CheckConstraint("daily_goal BETWEEN 1 AND 5", name="ck_mesbak_entry_goal"),
        CheckConstraint("slot <= daily_goal", name="ck_mesbak_entry_slot_goal"),
        Index("ix_mesbak_entries_day", "day"),
    )

    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    slot: Mapped[int] = mapped_column(Integer, primary_key=True)
    daily_goal: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MesbakReminder(Base):
    __tablename__ = "mesbak_reminders"
    __table_args__ = (
        CheckConstraint("slot BETWEEN 1 AND 5", name="ck_mesbak_reminder_slot"),
        UniqueConstraint("user_id", "remind_at", name="uq_mesbak_reminder_user_time"),
    )

    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("mesbak_profiles.user_id", ondelete="CASCADE"), primary_key=True
    )
    slot: Mapped[int] = mapped_column(Integer, primary_key=True)
    remind_at: Mapped[time] = mapped_column(Time)
    last_sent_on: Mapped[date | None] = mapped_column(Date)
    attempt_date: Mapped[date | None] = mapped_column(Date)
    attempt_count: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    retry_after_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ReminderMessage(Base):
    __tablename__ = "reminder_messages"
    __table_args__ = (
        CheckConstraint("habit IN ('reading', 'mesbak')", name="ck_reminder_message_habit"),
        CheckConstraint("schedule_id > 0", name="ck_reminder_message_schedule_id"),
        Index("ix_reminder_messages_owner_day", "user_id", "habit", "local_day"),
        Index(
            "ix_reminder_messages_pending",
            "retry_after_until",
            postgresql_where=text("cleanup_pending"),
        ),
        UniqueConstraint("user_id", "message_id", name="uq_reminder_message_user_message"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"))
    habit: Mapped[str] = mapped_column(String(16))
    schedule_id: Mapped[int] = mapped_column(Integer)
    local_day: Mapped[date] = mapped_column(Date)
    message_id: Mapped[int] = mapped_column(BigInteger)
    cleanup_pending: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    retry_after_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MesbakBadge(Base):
    __tablename__ = "mesbak_badges"
    __table_args__ = (UniqueConstraint("user_id", "code", name="uq_mesbak_badge_user_code"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"))
    code: Mapped[str] = mapped_column(String(32))
    awarded_day: Mapped[date] = mapped_column(Date)


class MesbakChallenge(Base):
    __tablename__ = "mesbak_challenges"
    __table_args__ = (
        CheckConstraint("duration IN (7, 30)", name="ck_mesbak_challenge_duration"),
        CheckConstraint(
            "status IN ('active', 'completed', 'cancelled')",
            name="ck_mesbak_challenge_status",
        ),
        Index(
            "uq_mesbak_challenge_active_user",
            "user_id",
            unique=True,
            postgresql_where=text("status = 'active'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"))
    duration: Mapped[int] = mapped_column(Integer)
    starts_on: Mapped[date] = mapped_column(Date)
    ends_on: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(16), default="active", server_default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MesbakBuddyInvite(Base):
    __tablename__ = "mesbak_buddy_invites"
    __table_args__ = (Index("ix_mesbak_buddy_invites_inviter", "inviter_id"),)

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    inviter_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class MesbakBuddyPair(Base):
    __tablename__ = "mesbak_buddy_pairs"
    __table_args__ = (
        CheckConstraint("user_a < user_b", name="ck_mesbak_buddy_pair_order"),
        CheckConstraint("pair_type IN ('invite', 'random')", name="ck_mesbak_buddy_pair_type"),
        CheckConstraint("status IN ('active', 'ended')", name="ck_mesbak_buddy_pair_status"),
        Index(
            "uq_mesbak_buddy_pair_active",
            "user_a",
            "user_b",
            unique=True,
            postgresql_where=text("status = 'active'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_a: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"))
    user_b: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"))
    pair_type: Mapped[str] = mapped_column(String(16), default="invite", server_default="invite")
    status: Mapped[str] = mapped_column(String(16), default="active", server_default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_nudge_on: Mapped[date | None] = mapped_column(Date)


class MesbakBuddyQueue(Base):
    __tablename__ = "mesbak_buddy_queue"
    __table_args__ = (Index("ix_mesbak_buddy_queue_joined", "joined_at", "user_id"),)

    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("mesbak_profiles.user_id", ondelete="CASCADE"), primary_key=True
    )
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class WeeklySummaryDelivery(Base):
    """Idempotent weekly summary delivery tracking (Phase 2)."""

    __tablename__ = "weekly_summary_deliveries"
    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'prompted', 'sent', 'failed')",
            name="ck_weekly_delivery_status",
        ),
    )

    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    week_start: Mapped[date] = mapped_column(Date, primary_key=True)
    prompted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(16), default="pending", server_default="pending")
    last_error: Mapped[str | None] = mapped_column(Text)


class WrappedDelivery(Base):
    """Per-user, per-year Wrapped delivery tracking (Phase 4)."""

    __tablename__ = "wrapped_deliveries"
    __table_args__ = (
        UniqueConstraint("user_id", "year", name="uq_wrapped_user_year"),
        CheckConstraint(
            "status IN ('pending', 'generating', 'generated', 'sending', 'sent', 'failed')",
            name="ck_wrapped_delivery_status",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"))
    year: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(16), default="pending", server_default="pending")
    attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)
    generated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class InsightUsageDay(Base):
    """Daily aggregated KPIs for insight cards (Phase 6)."""

    __tablename__ = "insight_usage_days"
    __table_args__ = (
        CheckConstraint(
            "generated >= 0 AND delivered >= 0 AND failed >= 0 AND prompts_sent >= 0",
            name="ck_insight_usage_day_nonnegative",
        ),
    )

    day: Mapped[date] = mapped_column(Date, primary_key=True)
    kind: Mapped[str] = mapped_column(String(32), primary_key=True)
    generated: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    delivered: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    failed: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    prompts_sent: Mapped[int] = mapped_column(Integer, default=0, server_default="0")


class ReadingPrivacySettings(Base):
    """Opt-in social-reading privacy settings; private defaults are enforced by queries."""

    __tablename__ = "reading_privacy_settings"
    __table_args__ = (
        CheckConstraint(
            "profile_visibility IN ('private', 'readers')",
            name="ck_reading_privacy_profile_visibility",
        ),
        CheckConstraint(
            "show_current_books IN ('none', 'titles')", name="ck_reading_privacy_current_books"
        ),
        CheckConstraint(
            "show_finished_books IN ('none', 'titles')", name="ck_reading_privacy_finished_books"
        ),
        CheckConstraint(
            "show_progress IN ('none', 'approximate', 'exact')", name="ck_reading_privacy_progress"
        ),
        CheckConstraint(
            "show_activity IN ('none', 'today', 'week')", name="ck_reading_privacy_activity"
        ),
    )

    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    discoverable: Mapped[bool] = mapped_column(default=False, server_default="false")
    profile_visibility: Mapped[str] = mapped_column(
        String(16), default="private", server_default="private"
    )
    show_current_books: Mapped[str] = mapped_column(
        String(16), default="none", server_default="none"
    )
    show_finished_books: Mapped[str] = mapped_column(
        String(16), default="none", server_default="none"
    )
    show_progress: Mapped[str] = mapped_column(String(16), default="none", server_default="none")
    show_activity: Mapped[str] = mapped_column(String(16), default="none", server_default="none")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class ReadingNote(Base):
    """Page-level reading experience, separate from the existing private book note."""

    __tablename__ = "reading_notes"
    __table_args__ = (
        CheckConstraint("visibility IN ('private', 'readers')", name="ck_reading_note_visibility"),
        CheckConstraint("status IN ('active', 'hidden', 'removed')", name="ck_reading_note_status"),
        CheckConstraint(
            "page_number IS NULL OR page_number BETWEEN 1 AND 100000", name="ck_reading_note_page"
        ),
        CheckConstraint("char_length(text) BETWEEN 1 AND 1500", name="ck_reading_note_text"),
        Index("ix_reading_notes_book_status_created", "user_book_id", "status", "created_at"),
        Index("ix_reading_notes_user_created", "user_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"))
    user_book_id: Mapped[int] = mapped_column(ForeignKey("user_books.id", ondelete="CASCADE"))
    page_number: Mapped[int | None] = mapped_column(Integer)
    text: Mapped[str] = mapped_column(Text)
    visibility: Mapped[str] = mapped_column(String(16), default="private", server_default="private")
    status: Mapped[str] = mapped_column(String(16), default="active", server_default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class SocialBlock(Base):
    """Directed social block for profiles and reading notes."""

    __tablename__ = "social_blocks"
    __table_args__ = (
        CheckConstraint("blocker_id <> blocked_id", name="ck_social_block_distinct"),
        UniqueConstraint("blocker_id", "blocked_id", name="uq_social_block_pair"),
        Index("ix_social_blocks_blocked", "blocked_id"),
    )

    blocker_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    blocked_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class SocialReport(Base):
    """Moderation report without storing reported note text or profile data."""

    __tablename__ = "social_reports"
    __table_args__ = (
        CheckConstraint("target_type IN ('profile', 'note')", name="ck_social_report_target"),
        CheckConstraint(
            "status IN ('open', 'reviewed', 'dismissed')", name="ck_social_report_status"
        ),
        Index("ix_social_reports_status_created", "status", "created_at"),
        UniqueConstraint("reporter_id", "target_type", "target_id", name="uq_social_report_target"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    reporter_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"))
    target_type: Mapped[str] = mapped_column(String(16))
    target_id: Mapped[int] = mapped_column(BigInteger)
    reason: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(16), default="open", server_default="open")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reviewed_by: Mapped[int | None] = mapped_column(BigInteger)


class LibrarianGroup(Base):
    """کتابدار گروه تلگرام؛ تنظیمات هر گروه (GL-01). ثبت‌شدن با فعال‌بودن فرق دارد."""

    __tablename__ = "librarian_groups"
    __table_args__ = (
        CheckConstraint(
            "chat_type IN ('group', 'supergroup')", name="ck_librarian_group_chat_type"
        ),
        CheckConstraint(
            "lifecycle_status IN ('present', 'removed')", name="ck_librarian_group_lifecycle"
        ),
        CheckConstraint(
            "bot_role IS NULL OR bot_role IN ('creator', 'administrator', 'member', 'restricted')",
            name="ck_librarian_group_bot_role",
        ),
        CheckConstraint(
            "detection_mode IN ('command', 'all_messages', 'ready_only', 'every_message')",
            name="ck_librarian_group_detection_mode",
        ),
        CheckConstraint(
            "topic_mode IN ('all', 'selected', 'excluding')", name="ck_librarian_group_topic_mode"
        ),
        CheckConstraint(
            "rate_profile IN ('calm', 'standard', 'open')", name="ck_librarian_group_rate_profile"
        ),
        CheckConstraint(
            "results_format IN ('full', 'summary')", name="ck_librarian_group_results_format"
        ),
    )

    chat_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    chat_type: Mapped[str] = mapped_column(String(16))
    title: Mapped[str | None] = mapped_column(String(255))
    is_forum: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    lifecycle_status: Mapped[str] = mapped_column(
        String(16), default="present", server_default="present"
    )
    bot_role: Mapped[str | None] = mapped_column(String(16))
    enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    detection_mode: Mapped[str] = mapped_column(
        String(16), default="ready_only", server_default="ready_only"
    )
    topic_mode: Mapped[str] = mapped_column(
        String(16), default="all", server_default="all"
    )
    rate_profile: Mapped[str] = mapped_column(
        String(16), default="standard", server_default="standard"
    )
    results_format: Mapped[str] = mapped_column(
        String(16), default="full", server_default="full"
    )
    config_link_hash: Mapped[str | None] = mapped_column(String(64))
    config_link_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class LibrarianGroupAdmin(Base):
    """کاربری که در یک گروه کتابدار، ادمین گروه بودنش تأیید شده (برای منوی «بیشتر»)."""

    __tablename__ = "librarian_group_admins"

    chat_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("librarian_groups.chat_id", ondelete="CASCADE", onupdate="CASCADE"),
        primary_key=True,
    )
    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class LibrarianGroupTopic(Base):
    """تاپیک‌های شناخته‌شدهٔ گروه؛ override فقط وقتی پر است سیاست را عوض می‌کند."""

    __tablename__ = "librarian_group_topics"

    chat_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("librarian_groups.chat_id", ondelete="CASCADE", onupdate="CASCADE"),
        primary_key=True,
    )
    thread_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    name: Mapped[str | None] = mapped_column(String(255))
    enabled_override: Mapped[bool | None] = mapped_column(Boolean)
    is_closed: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class LibrarianSearchSession(Base):
    """نشست جست‌وجوی گروه؛ ردیف داخلی ۳۰ دقیقه‌ای برای صفحه‌بندی مالک‌محور."""

    __tablename__ = "librarian_search_sessions"
    __table_args__ = (Index("ix_librarian_sessions_expires_at", "expires_at"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    chat_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("librarian_groups.chat_id", ondelete="CASCADE", onupdate="CASCADE"),
    )
    thread_id: Mapped[int | None] = mapped_column(BigInteger)
    owner_user_id: Mapped[int] = mapped_column(BigInteger)
    query: Mapped[str] = mapped_column(String(120))
    last_offset: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class LibrarianUsageDay(Base):
    """تجمیع روزانهٔ آمار کتابدار گروه؛ invariant: searches = with_results + empty + errors."""

    __tablename__ = "librarian_usage_days"
    __table_args__ = (
        CheckConstraint(
            "searches >= 0 AND searches_with_results >= 0 AND empty_searches >= 0 "
            "AND errors >= 0 AND result_pages >= 0 AND book_selections >= 0 "
            "AND blocked_requests >= 0",
            name="ck_librarian_usage_day_nonnegative",
        ),
        Index("ix_librarian_usage_days_day", "day"),
    )

    chat_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("librarian_groups.chat_id", ondelete="CASCADE", onupdate="CASCADE"),
        primary_key=True,
    )
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    searches: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    searches_with_results: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    empty_searches: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    errors: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    result_pages: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    book_selections: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    blocked_requests: Mapped[int] = mapped_column(Integer, default=0, server_default="0")


class LibrarianUsageUser(Base):
    """ردیف وجودی کاربر فعال کتابدار به‌ازای گروه/روز؛ متن جست‌وجو نگه داشته نمی‌شود."""

    __tablename__ = "librarian_usage_users"

    chat_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("librarian_groups.chat_id", ondelete="CASCADE", onupdate="CASCADE"),
        primary_key=True,
    )
    user_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)


class LibrarianPopularBook(Base):
    """محبوب‌ترین کتاب‌های انتخاب‌شده در هر گروه؛ بر پایهٔ انتخاب، نه متن جست‌وجو."""

    __tablename__ = "librarian_popular_books"
    __table_args__ = (
        CheckConstraint("selections >= 0", name="ck_librarian_popular_selections"),
    )

    chat_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("librarian_groups.chat_id", ondelete="CASCADE", onupdate="CASCADE"),
        primary_key=True,
    )
    catalog_message_id: Mapped[int] = mapped_column(
        BigInteger,
        ForeignKey("book_catalog_entries.message_id", ondelete="CASCADE"),
        primary_key=True,
    )
    selections: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    last_selected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
