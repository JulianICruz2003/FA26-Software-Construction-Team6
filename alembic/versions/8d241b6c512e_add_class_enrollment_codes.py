"""Add generated enrollment codes to classes."""

import sqlalchemy as sa
from alembic import op

revision = "8d241b6c512e"
down_revision = "913287f840d3"
branch_labels = None
depends_on = None


def upgrade():
    # The volatile default generates a distinct code for each existing row.
    op.add_column(
        "classes",
        sa.Column(
            "enrollment_code",
            sa.Uuid(),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
    )
    op.create_unique_constraint("uq_classes_enrollment_code", "classes", ["enrollment_code"])


def downgrade():
    op.drop_constraint("uq_classes_enrollment_code", "classes", type_="unique")
    op.drop_column("classes", "enrollment_code")
