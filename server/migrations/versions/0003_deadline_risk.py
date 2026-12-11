"""Persist deadline snapshots and project-specific neural networks."""

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"


def upgrade():
    op.create_table(
        "risk_samples",
        sa.Column("task_id", sa.Integer, sa.ForeignKey("tasks.id"), primary_key=True),
        sa.Column("due", sa.Date, primary_key=True),
        sa.Column("captured", sa.DateTime(timezone=True), nullable=False),
        sa.Column("features", sa.JSON, nullable=False),
        sa.Column("late", sa.Boolean),
    )
    op.create_index("ix_risk_samples_due", "risk_samples", ["due"])
    op.create_table(
        "risk_models",
        sa.Column("project_id", sa.Integer, sa.ForeignKey("projects.id"), primary_key=True),
        sa.Column("samples", sa.Integer, nullable=False),
        sa.Column("weights", sa.JSON),
        sa.Column("evaluation", sa.JSON),
    )


def downgrade():
    op.drop_table("risk_models")
    op.drop_table("risk_samples")
