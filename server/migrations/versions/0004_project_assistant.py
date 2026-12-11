"""Store assistant connection settings and pending proposals."""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"


def upgrade():
    op.create_table(
        "assistant_settings",
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), primary_key=True),
        sa.Column("endpoint", sa.String, nullable=False),
        sa.Column("model", sa.String, nullable=False),
        sa.Column("encrypted_key", sa.String, nullable=False),
    )
    op.create_table(
        "assistant_proposals",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("project_id", sa.Integer, sa.ForeignKey("projects.id"), nullable=False),
        sa.Column("expires", sa.DateTime(timezone=True), nullable=False),
        sa.Column("action", sa.JSON, nullable=False),
        sa.Column("result_id", sa.Integer, sa.ForeignKey("tasks.id")),
    )
    op.create_index("ix_assistant_proposals_expires", "assistant_proposals", ["expires"])


def downgrade():
    op.drop_table("assistant_proposals")
    op.drop_table("assistant_settings")
