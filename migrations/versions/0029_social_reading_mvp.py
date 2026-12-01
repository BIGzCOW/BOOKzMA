"""Add opt-in social reading privacy, notes, blocks and reports.

Revision ID: 0029
Revises: 0028
"""

from alembic import op
import sqlalchemy as sa

revision = "0029"
down_revision = "0028"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "reading_privacy_settings",
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("discoverable", sa.Boolean(), server_default="false", nullable=False),
        sa.Column(
            "profile_visibility", sa.String(length=16), server_default="private", nullable=False
        ),
        sa.Column(
            "show_current_books", sa.String(length=16), server_default="none", nullable=False
        ),
        sa.Column(
            "show_finished_books", sa.String(length=16), server_default="none", nullable=False
        ),
        sa.Column("show_progress", sa.String(length=16), server_default="none", nullable=False),
        sa.Column("show_activity", sa.String(length=16), server_default="none", nullable=False),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("user_id"),
        sa.CheckConstraint(
            "profile_visibility IN ('private', 'readers')",
            name="ck_reading_privacy_profile_visibility",
        ),
        sa.CheckConstraint(
            "show_current_books IN ('none', 'titles')", name="ck_reading_privacy_current_books"
        ),
        sa.CheckConstraint(
            "show_finished_books IN ('none', 'titles')", name="ck_reading_privacy_finished_books"
        ),
        sa.CheckConstraint(
            "show_progress IN ('none', 'approximate', 'exact')", name="ck_reading_privacy_progress"
        ),
        sa.CheckConstraint(
            "show_activity IN ('none', 'today', 'week')", name="ck_reading_privacy_activity"
        ),
    )

    op.create_table(
        "reading_notes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.BigInteger(), nullable=False),
        sa.Column("user_book_id", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("page_number", sa.Integer(), nullable=True),
        sa.Column("visibility", sa.String(length=16), server_default="private", nullable=False),
        sa.Column("status", sa.String(length=16), server_default="active", nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_book_id"], ["user_books.id"], ondelete="CASCADE"),
        sa.CheckConstraint(
            "visibility IN ('private', 'readers')", name="ck_reading_note_visibility"
        ),
        sa.CheckConstraint(
            "status IN ('active', 'hidden', 'removed')", name="ck_reading_note_status"
        ),
        sa.CheckConstraint(
            "page_number IS NULL OR page_number BETWEEN 1 AND 100000", name="ck_reading_note_page"
        ),
        sa.CheckConstraint("char_length(text) BETWEEN 1 AND 1500", name="ck_reading_note_text"),
    )
    op.create_index(
        "ix_reading_notes_book_status_created",
        "reading_notes",
        ["user_book_id", "status", "created_at"],
    )
    op.create_index("ix_reading_notes_user_created", "reading_notes", ["user_id", "created_at"])

    op.create_table(
        "social_blocks",
        sa.Column("blocker_id", sa.BigInteger(), nullable=False),
        sa.Column("blocked_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.ForeignKeyConstraint(["blocker_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["blocked_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("blocker_id", "blocked_id"),
        sa.UniqueConstraint("blocker_id", "blocked_id", name="uq_social_block_pair"),
        sa.CheckConstraint("blocker_id <> blocked_id", name="ck_social_block_distinct"),
    )
    op.create_index("ix_social_blocks_blocked", "social_blocks", ["blocked_id"])

    op.create_table(
        "social_reports",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("reporter_id", sa.BigInteger(), nullable=False),
        sa.Column("target_type", sa.String(length=16), nullable=False),
        sa.Column("target_id", sa.BigInteger(), nullable=False),
        sa.Column("reason", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=16), server_default="open", nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reviewed_by", sa.BigInteger(), nullable=True),
        sa.ForeignKeyConstraint(["reporter_id"], ["users.id"], ondelete="CASCADE"),
        sa.UniqueConstraint(
            "reporter_id", "target_type", "target_id", name="uq_social_report_target"
        ),
        sa.CheckConstraint("target_type IN ('profile', 'note')", name="ck_social_report_target"),
        sa.CheckConstraint(
            "status IN ('open', 'reviewed', 'dismissed')", name="ck_social_report_status"
        ),
    )
    op.create_index("ix_social_reports_status_created", "social_reports", ["status", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_social_reports_status_created", table_name="social_reports")
    op.drop_table("social_reports")
    op.drop_index("ix_social_blocks_blocked", table_name="social_blocks")
    op.drop_table("social_blocks")
    op.drop_index("ix_reading_notes_user_created", table_name="reading_notes")
    op.drop_index("ix_reading_notes_book_status_created", table_name="reading_notes")
    op.drop_table("reading_notes")
    op.drop_table("reading_privacy_settings")
