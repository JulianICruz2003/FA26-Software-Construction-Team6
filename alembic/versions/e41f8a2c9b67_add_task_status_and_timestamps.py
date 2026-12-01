"""Add task workflow status and assignment and completion timestamps."""

from alembic import op
import sqlalchemy as sa


revision = "e41f8a2c9b67"
down_revision = "dc75a260bc17"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "tasks",
        sa.Column(
            "status",
            sa.String(length=20),
            server_default=sa.text("'To Do'"),
            nullable=False,
        ),
    )
    op.add_column("tasks", sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("tasks", sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True))
    op.create_check_constraint(
        "ck_tasks_status",
        "tasks",
        "status IN ('To Do', 'In Progress', 'Completed')",
    )
    # Existing completed tasks keep their state under the new workflow.
    op.execute("UPDATE tasks SET status = 'Completed' WHERE is_complete")


def downgrade() -> None:
    op.drop_constraint("ck_tasks_status", "tasks", type_="check")
    op.drop_column("tasks", "completed_at")
    op.drop_column("tasks", "assigned_at")
    op.drop_column("tasks", "status")
