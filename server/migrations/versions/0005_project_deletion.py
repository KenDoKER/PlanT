"""Delete project data atomically and retain Google event IDs for cleanup."""

from alembic import op

revision = "0005"
down_revision = "0004"

PROJECT_CHILDREN = (
    ("tasks", "project_id", "projects"),
    ("activities", "task_id", "tasks"),
    ("notices", "task_id", "tasks"),
    ("risk_samples", "task_id", "tasks"),
    ("risk_models", "project_id", "projects"),
    ("assistant_proposals", "project_id", "projects"),
    ("assistant_proposals", "result_id", "tasks"),
)


def set_cascades(ondelete):
    for table, column, parent in PROJECT_CHILDREN:
        name = f"{table}_{column}_fkey"
        op.drop_constraint(name, table, type_="foreignkey")
        op.create_foreign_key(name, table, parent, [column], ["id"], ondelete=ondelete)


def upgrade():
    set_cascades("CASCADE")
    op.drop_constraint("calendar_events_task_id_fkey", "calendar_events", type_="foreignkey")


def downgrade():
    op.execute("DELETE FROM calendar_events WHERE task_id NOT IN (SELECT id FROM tasks)")
    op.create_foreign_key(
        "calendar_events_task_id_fkey", "calendar_events", "tasks", ["task_id"], ["id"]
    )
    set_cascades(None)
