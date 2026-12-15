"""Restore the all_messages librarian detection mode (GL-01).

Revision ID: 0036
Revises: 0035
"""

from alembic import op

revision = "0036"
down_revision = "0035"
branch_labels = None
depends_on = None

_OLD = "detection_mode IN ('command', 'every_message')"
_NEW = "detection_mode IN ('command', 'all_messages', 'every_message')"


def upgrade() -> None:
    op.execute(
        "ALTER TABLE librarian_groups "
        "DROP CONSTRAINT ck_librarian_group_detection_mode"
    )
    op.execute(
        "ALTER TABLE librarian_groups "
        "ADD CONSTRAINT ck_librarian_group_detection_mode "
        f"CHECK ({_NEW})"
    )


def downgrade() -> None:
    op.execute(
        "UPDATE librarian_groups SET detection_mode = 'command' "
        "WHERE detection_mode = 'all_messages'"
    )
    op.execute(
        "ALTER TABLE librarian_groups "
        "DROP CONSTRAINT ck_librarian_group_detection_mode"
    )
    op.execute(
        "ALTER TABLE librarian_groups "
        "ADD CONSTRAINT ck_librarian_group_detection_mode "
        f"CHECK ({_OLD})"
    )
