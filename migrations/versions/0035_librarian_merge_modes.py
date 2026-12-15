"""Merge the all_messages librarian mode into command mode (GL-01).

Revision ID: 0035
Revises: 0034
"""

from alembic import op

revision = "0035"
down_revision = "0034"
branch_labels = None
depends_on = None

_OLD = "detection_mode IN ('command', 'all_messages', 'every_message')"
_NEW = "detection_mode IN ('command', 'every_message')"


def upgrade() -> None:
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
        f"CHECK ({_NEW})"
    )


def downgrade() -> None:
    op.execute(
        "ALTER TABLE librarian_groups "
        "DROP CONSTRAINT ck_librarian_group_detection_mode"
    )
    op.execute(
        "ALTER TABLE librarian_groups "
        "ADD CONSTRAINT ck_librarian_group_detection_mode "
        f"CHECK ({_OLD})"
    )
