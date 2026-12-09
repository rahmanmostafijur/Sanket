"""add the application tracker columns to saved_job

Revision ID: 1a4e7c2d9b30
Revises: f0673a641e95
Create Date: 2026-12-09 23:40:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "1a4e7c2d9b30"
down_revision: str | Sequence[str] | None = "f0673a641e95"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "saved_job",
        sa.Column(
            "status", sa.String(length=20), server_default=sa.text("'saved'"), nullable=False
        ),
    )
    op.add_column("saved_job", sa.Column("applied_on", sa.Date(), nullable=True))
    op.add_column("saved_job", sa.Column("note", sa.String(length=300), nullable=True))
    op.create_check_constraint(
        op.f("ck_saved_job_status_valid"),
        "saved_job",
        "status IN ('saved', 'applied', 'interviewing', 'offer', 'rejected')",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(op.f("ck_saved_job_status_valid"), "saved_job", type_="check")
    op.drop_column("saved_job", "note")
    op.drop_column("saved_job", "applied_on")
    op.drop_column("saved_job", "status")
