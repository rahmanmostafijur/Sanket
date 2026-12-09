"""add the deadline reminder setting and the record of reminders sent

Revision ID: 3c8b5d1f6a72
Revises: 1a4e7c2d9b30
Create Date: 2026-12-10 00:20:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "3c8b5d1f6a72"
down_revision: str | Sequence[str] | None = "1a4e7c2d9b30"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "users",
        sa.Column(
            "remind_before_deadline",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )
    op.add_column(
        "users",
        sa.Column("remind_days_before", sa.Integer(), server_default=sa.text("3"), nullable=False),
    )
    op.create_check_constraint(
        op.f("ck_users_remind_days_valid"), "users", "remind_days_before BETWEEN 1 AND 30"
    )
    op.create_table(
        "deadline_reminder",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("job_id", sa.BigInteger(), nullable=False),
        sa.Column("deadline", sa.Date(), nullable=False),
        sa.Column(
            "sent_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False
        ),
        sa.ForeignKeyConstraint(
            ["job_id"],
            ["job.id"],
            name=op.f("fk_deadline_reminder_job_id_job"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_deadline_reminder_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_deadline_reminder")),
        sa.UniqueConstraint("user_id", "job_id", name=op.f("uq_deadline_reminder_user_id_job_id")),
    )
    op.create_index(
        op.f("ix_deadline_reminder_job_id"), "deadline_reminder", ["job_id"], unique=False
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_deadline_reminder_job_id"), table_name="deadline_reminder")
    op.drop_table("deadline_reminder")
    op.drop_constraint(op.f("ck_users_remind_days_valid"), "users", type_="check")
    op.drop_column("users", "remind_days_before")
    op.drop_column("users", "remind_before_deadline")
