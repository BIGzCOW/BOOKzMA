"""Add the ready_only librarian detection mode (GL-01).

Revision ID: 0038
Revises: 0037
"""

from alembic import op

revision = "0038"
down_revision = "0037"
branch_labels = None
depends_on = None

_OLD = "detection_mode IN ('command', 'all_messages', 'every_message')"
_NEW = "detection_mode IN ('command', 'all_messages', 'ready_only', 'every_message')"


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
    op.alter_column(
        "librarian_groups",
        "detection_mode",
        server_default="ready_only",
        existing_server_default="command",
    )


def downgrade() -> None:
    op.execute(
        "UPDATE librarian_groups SET detection_mode = 'command' "
        "WHERE detection_mode = 'ready_only'"
    )
    op.alter_column(
        "librarian_groups",
        "detection_mode",
        server_default="command",
        existing_server_default="ready_only",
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
