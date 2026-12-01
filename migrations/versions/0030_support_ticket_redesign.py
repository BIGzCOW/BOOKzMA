"""Support ticket redesign: category, closed_at, resolved status, status_change kind.

Revision ID: 0030
Revises: 0029
"""

from alembic import op
import sqlalchemy as sa

revision = "0030"
down_revision = "0029"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "support_tickets",
        sa.Column("category", sa.String(length=32), nullable=True),
    )
    op.add_column(
        "support_tickets",
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.drop_constraint("ck_support_ticket_status", "support_tickets")
    op.create_check_constraint(
        "ck_support_ticket_status",
        "support_tickets",
        "status IN ('open', 'resolved', 'closed')",
    )
    op.drop_constraint("ck_support_event_kind", "support_events")
    op.create_check_constraint(
        "ck_support_event_kind",
        "support_events",
        "kind IN ('user_message', 'admin_reply', 'status_change')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_support_event_kind", "support_events")
    op.create_check_constraint(
        "ck_support_event_kind",
        "support_events",
        "kind IN ('user_message', 'admin_reply')",
    )
    op.drop_constraint("ck_support_ticket_status", "support_tickets")
    op.create_check_constraint(
        "ck_support_ticket_status",
        "support_tickets",
        "status IN ('open', 'closed')",
    )
    op.drop_column("support_tickets", "closed_at")
    op.drop_column("support_tickets", "category")
