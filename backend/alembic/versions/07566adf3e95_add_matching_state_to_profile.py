"""add matching state to profile

Revision ID: 07566adf3e95
Revises: a7d3c91b5e02
Create Date: 2026-11-29 13:30:32.988315

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "07566adf3e95"
down_revision: str | Sequence[str] | None = "a7d3c91b5e02"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("profile", sa.Column("matched_content_hash", sa.Text(), nullable=True))
    op.add_column(
        "profile",
        sa.Column("matched_with_embeddings", sa.Boolean(), server_default="false", nullable=False),
    )
    # Profiles that were embedded have already been matched once (by the previous scorer
    # version, until `python -m sanket.matching rematch` runs): do not show them as preparing.
    op.execute(
        "UPDATE profile SET matched_content_hash = content_hash, matched_with_embeddings = true "
        "WHERE embedding_status = 'ready'"
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column("profile", "matched_with_embeddings")
    op.drop_column("profile", "matched_content_hash")
