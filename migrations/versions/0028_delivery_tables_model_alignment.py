"""Align weekly/wrapped delivery tables with the SQLAlchemy models.

0027 created both delivery tables with an ``Integer`` ``user_id`` while
``users.id`` (and every other ``user_id`` foreign key in the schema) is a
``BigInteger``.  Real Telegram ids already exceed 2**31, so inserting a delivery
row failed with "integer out of range".  0027 also omitted
``weekly_summary_deliveries.last_error``, which the repository writes when a
prompt attempt fails.

Revision ID: 0028
Revises: 0027
"""

from alembic import op
import sqlalchemy as sa

revision = "0028"
down_revision = "0027"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        "weekly_summary_deliveries",
        "user_id",
        existing_type=sa.Integer(),
        type_=sa.BigInteger(),
        existing_nullable=False,
    )
    op.alter_column(
        "wrapped_deliveries",
        "user_id",
        existing_type=sa.Integer(),
        type_=sa.BigInteger(),
        existing_nullable=False,
    )
    op.add_column(
        "weekly_summary_deliveries",
        sa.Column("last_error", sa.Text(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("weekly_summary_deliveries", "last_error")
    op.alter_column(
        "wrapped_deliveries",
        "user_id",
        existing_type=sa.BigInteger(),
        type_=sa.Integer(),
        existing_nullable=False,
    )
    op.alter_column(
        "weekly_summary_deliveries",
        "user_id",
        existing_type=sa.BigInteger(),
        type_=sa.Integer(),
        existing_nullable=False,
    )
