"""Store structured task changes in the activity log."""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"


def upgrade():
    op.add_column("activities", sa.Column("task_change", sa.JSON(), nullable=True))


def downgrade():
    op.drop_column("activities", "task_change")
