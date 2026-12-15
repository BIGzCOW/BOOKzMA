"""Add librarian results_format setting (GL-01 follow-up).

Revision ID: 0037
Revises: 0036
"""

from alembic import op
import sqlalchemy as sa

revision = "0037"
down_revision = "0036"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "librarian_groups",
        sa.Column("results_format", sa.String(16), nullable=False, server_default="full"),
    )
    op.create_check_constraint(
        "ck_librarian_group_results_format",
        "librarian_groups",
        "results_format IN ('full', 'summary')",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_librarian_group_results_format", "librarian_groups", type_="check"
    )
    op.drop_column("librarian_groups", "results_format")
