"""merge saved searches and job match progress

Revision ID: 9b3f1e6a4c27
Revises: 5e2a9c4d7b18, 7cdd1be5f9c6
Create Date: 2026-12-10 02:30:00.000000

"""

from collections.abc import Sequence

# revision identifiers, used by Alembic.
revision: str = "9b3f1e6a4c27"
down_revision: str | Sequence[str] | None = ("5e2a9c4d7b18", "7cdd1be5f9c6")
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Join the two migration lines; no schema change."""


def downgrade() -> None:
    """Nothing to undo."""
