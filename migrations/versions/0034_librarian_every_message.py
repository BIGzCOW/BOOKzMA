"""Add the every_message librarian detection mode (GL-01).

Revision ID: 0034
Revises: 0033
"""

from alembic import op

revision = "0034"
down_revision = "0033"
branch_labels = None
depends_on = None

_OLD = "detection_mode IN ('command', 'all_messages')"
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
        "WHERE detection_mode NOT IN ('command', 'all_messages')"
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
