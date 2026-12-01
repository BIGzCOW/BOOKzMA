"""Store Telegram message references for support transcript replay.

Revision ID: 0031
Revises: 0030
"""

from alembic import op
import sqlalchemy as sa

revision = "0031"
down_revision = "0030"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "support_events",
        sa.Column("source_message_id", sa.BigInteger(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("support_events", "source_message_id")
