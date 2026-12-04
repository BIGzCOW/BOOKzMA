"""performance_indexes

Revision ID: 0032
Revises: 0031
Create Date: 2026-12-04
"""

from alembic import op

revision = "0032"
down_revision = "0031"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Index for streak_freezes queries (used_days, balance)
    op.create_index(
        "ix_streak_freezes_user_habit_kind",
        "streak_freezes",
        ["user_id", "habit", "kind"],
    )
    # Index for PageLog queries (total pages read per user)
    op.create_index(
        "ix_page_logs_user_book_id",
        "page_logs",
        ["user_book_id"],
    )
    # Composite index for library queries with status filter
    op.create_index(
        "ix_user_books_user_status_created",
        "user_books",
        ["user_id", "status", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_user_books_user_status_created", table_name="user_books")
    op.drop_index("ix_page_logs_user_book_id", table_name="page_logs")
    op.drop_index("ix_streak_freezes_user_habit_kind", table_name="streak_freezes")