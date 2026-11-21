"""Add scheduler and reminder tables

Revision ID: h6i7j8k9l0m1
Revises: g5h6i7j8k9l0
Create Date: 2026-10-11 23:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "h6i7j8k9l0m1"
down_revision: str | None = "g5h6i7j8k9l0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. scheduled_job_executions
    op.create_table(
        "scheduled_job_executions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("job_name", sa.String(length=100), nullable=False),
        sa.Column(
            "status",
            sa.String(length=32),
            server_default="RUNNING",
            nullable=False,
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("locked_by", sa.String(length=255), nullable=True),
        sa.Column(
            "records_checked",
            sa.Integer(),
            server_default="0",
            nullable=False,
        ),
        sa.Column(
            "reminders_sent",
            sa.Integer(),
            server_default="0",
            nullable=False,
        ),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("details", sa.JSON(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_scheduled_job_executions"),
    )

    op.create_index(
        "ix_scheduled_job_executions_job_name",
        "scheduled_job_executions",
        ["job_name"],
        unique=False,
    )
    op.create_index(
        "ix_scheduled_job_name_status",
        "scheduled_job_executions",
        ["job_name", "status"],
        unique=False,
    )
    op.create_index(
        "ix_scheduled_job_locked_until",
        "scheduled_job_executions",
        ["job_name", "locked_until"],
        unique=False,
    )

    # 2. scheduled_reminder_logs
    op.create_table(
        "scheduled_reminder_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("reminder_type", sa.String(length=64), nullable=False),
        sa.Column("entity_type", sa.String(length=64), nullable=False),
        sa.Column("entity_id", sa.Uuid(), nullable=False),
        sa.Column("recipient_user_id", sa.Uuid(), nullable=False),
        sa.Column("window_or_bucket", sa.String(length=64), nullable=False),
        sa.Column("deduplication_key", sa.String(length=255), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("details", sa.JSON(), nullable=True),
        sa.ForeignKeyConstraint(
            ["recipient_user_id"],
            ["users.id"],
            name="fk_scheduled_reminder_recipient_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_scheduled_reminder_logs"),
        sa.UniqueConstraint("deduplication_key", name="uq_scheduled_reminder_dedup_key"),
    )

    op.create_index(
        "ix_scheduled_reminder_logs_reminder_type",
        "scheduled_reminder_logs",
        ["reminder_type"],
        unique=False,
    )
    op.create_index(
        "ix_scheduled_reminder_logs_entity_id",
        "scheduled_reminder_logs",
        ["entity_id"],
        unique=False,
    )
    op.create_index(
        "ix_scheduled_reminder_logs_dedup_key",
        "scheduled_reminder_logs",
        ["deduplication_key"],
        unique=False,
    )
    op.create_index(
        "ix_scheduled_reminder_recipient",
        "scheduled_reminder_logs",
        ["recipient_user_id"],
        unique=False,
    )
    op.create_index(
        "ix_scheduled_reminder_entity",
        "scheduled_reminder_logs",
        ["entity_type", "entity_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_scheduled_reminder_entity", table_name="scheduled_reminder_logs")
    op.drop_index("ix_scheduled_reminder_recipient", table_name="scheduled_reminder_logs")
    op.drop_index("ix_scheduled_reminder_logs_dedup_key", table_name="scheduled_reminder_logs")
    op.drop_index("ix_scheduled_reminder_logs_entity_id", table_name="scheduled_reminder_logs")
    op.drop_index("ix_scheduled_reminder_logs_reminder_type", table_name="scheduled_reminder_logs")
    op.drop_table("scheduled_reminder_logs")

    op.drop_index("ix_scheduled_job_locked_until", table_name="scheduled_job_executions")
    op.drop_index("ix_scheduled_job_name_status", table_name="scheduled_job_executions")
    op.drop_index("ix_scheduled_job_executions_job_name", table_name="scheduled_job_executions")
    op.drop_table("scheduled_job_executions")
