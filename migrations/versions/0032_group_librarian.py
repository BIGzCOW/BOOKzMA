"""Group librarian tables (GL-01): groups, topics, sessions, daily usage.

Revision ID: 0032
Revises: 0031
"""

from alembic import op
import sqlalchemy as sa

revision = "0032"
down_revision = "0031"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "librarian_groups",
        sa.Column("chat_id", sa.BigInteger(), primary_key=True),
        sa.Column("chat_type", sa.String(16), nullable=False),
        sa.Column("title", sa.String(255), nullable=True),
        sa.Column("is_forum", sa.Boolean(), server_default="false", nullable=False),
        sa.Column(
            "lifecycle_status", sa.String(16), server_default="present", nullable=False
        ),
        sa.Column("bot_role", sa.String(16), nullable=True),
        sa.Column("enabled", sa.Boolean(), server_default="false", nullable=False),
        sa.Column(
            "detection_mode", sa.String(16), server_default="command", nullable=False
        ),
        sa.Column("topic_mode", sa.String(16), server_default="all", nullable=False),
        sa.Column(
            "rate_profile", sa.String(16), server_default="standard", nullable=False
        ),
        sa.Column("config_link_hash", sa.String(64), nullable=True),
        sa.Column("config_link_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "chat_type IN ('group', 'supergroup')", name="ck_librarian_group_chat_type"
        ),
        sa.CheckConstraint(
            "lifecycle_status IN ('present', 'removed')", name="ck_librarian_group_lifecycle"
        ),
        sa.CheckConstraint(
            "bot_role IS NULL OR bot_role IN ('creator', 'administrator', 'member', 'restricted')",
            name="ck_librarian_group_bot_role",
        ),
        sa.CheckConstraint(
            "detection_mode IN ('command', 'all_messages')",
            name="ck_librarian_group_detection_mode",
        ),
        sa.CheckConstraint(
            "topic_mode IN ('all', 'selected', 'excluding')",
            name="ck_librarian_group_topic_mode",
        ),
        sa.CheckConstraint(
            "rate_profile IN ('calm', 'standard', 'open')",
            name="ck_librarian_group_rate_profile",
        ),
    )
    op.create_table(
        "librarian_group_topics",
        sa.Column(
            "chat_id",
            sa.BigInteger(),
            sa.ForeignKey(
                "librarian_groups.chat_id", ondelete="CASCADE", onupdate="CASCADE"
            ),
            primary_key=True,
        ),
        sa.Column("thread_id", sa.BigInteger(), primary_key=True),
        sa.Column("name", sa.String(255), nullable=True),
        sa.Column("enabled_override", sa.Boolean(), nullable=True),
        sa.Column("is_closed", sa.Boolean(), server_default="false", nullable=False),
        sa.Column(
            "first_seen_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "last_seen_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_table(
        "librarian_search_sessions",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column(
            "chat_id",
            sa.BigInteger(),
            sa.ForeignKey(
                "librarian_groups.chat_id", ondelete="CASCADE", onupdate="CASCADE"
            ),
            nullable=False,
        ),
        sa.Column("thread_id", sa.BigInteger(), nullable=True),
        sa.Column("owner_user_id", sa.BigInteger(), nullable=False),
        sa.Column("query", sa.String(120), nullable=False),
        sa.Column("last_offset", sa.Integer(), server_default="0", nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_librarian_sessions_expires_at", "librarian_search_sessions", ["expires_at"]
    )
    op.create_table(
        "librarian_usage_days",
        sa.Column(
            "chat_id",
            sa.BigInteger(),
            sa.ForeignKey(
                "librarian_groups.chat_id", ondelete="CASCADE", onupdate="CASCADE"
            ),
            primary_key=True,
        ),
        sa.Column("day", sa.Date(), primary_key=True),
        sa.Column("searches", sa.Integer(), server_default="0", nullable=False),
        sa.Column(
            "searches_with_results", sa.Integer(), server_default="0", nullable=False
        ),
        sa.Column("empty_searches", sa.Integer(), server_default="0", nullable=False),
        sa.Column("errors", sa.Integer(), server_default="0", nullable=False),
        sa.Column("result_pages", sa.Integer(), server_default="0", nullable=False),
        sa.Column("book_selections", sa.Integer(), server_default="0", nullable=False),
        sa.Column("blocked_requests", sa.Integer(), server_default="0", nullable=False),
        sa.CheckConstraint(
            "searches >= 0 AND searches_with_results >= 0 AND empty_searches >= 0 "
            "AND errors >= 0 AND result_pages >= 0 AND book_selections >= 0 "
            "AND blocked_requests >= 0",
            name="ck_librarian_usage_day_nonnegative",
        ),
    )
    op.create_index("ix_librarian_usage_days_day", "librarian_usage_days", ["day"])
    op.create_table(
        "librarian_usage_users",
        sa.Column(
            "chat_id",
            sa.BigInteger(),
            sa.ForeignKey(
                "librarian_groups.chat_id", ondelete="CASCADE", onupdate="CASCADE"
            ),
            primary_key=True,
        ),
        sa.Column("user_id", sa.BigInteger(), primary_key=True),
        sa.Column("day", sa.Date(), primary_key=True),
    )
    op.create_table(
        "librarian_popular_books",
        sa.Column(
            "chat_id",
            sa.BigInteger(),
            sa.ForeignKey(
                "librarian_groups.chat_id", ondelete="CASCADE", onupdate="CASCADE"
            ),
            primary_key=True,
        ),
        sa.Column(
            "catalog_message_id",
            sa.BigInteger(),
            sa.ForeignKey("book_catalog_entries.message_id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("selections", sa.Integer(), server_default="0", nullable=False),
        sa.Column("last_selected_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "selections >= 0", name="ck_librarian_popular_selections"
        ),
    )


def downgrade() -> None:
    op.drop_table("librarian_popular_books")
    op.drop_table("librarian_usage_users")
    op.drop_table("librarian_usage_days")
    op.drop_table("librarian_search_sessions")
    op.drop_table("librarian_group_topics")
    op.drop_table("librarian_groups")
