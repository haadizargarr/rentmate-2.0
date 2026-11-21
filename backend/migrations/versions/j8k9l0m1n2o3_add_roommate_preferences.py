"""Add roommate_preferences table

Revision ID: j8k9l0m1n2o3
Revises: i7j8k9l0m1n2
Create Date: 2026-11-13 19:30:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "j8k9l0m1n2o3"
down_revision: str | None = "i7j8k9l0m1n2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "roommate_preferences",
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
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("cleanliness", sa.String(length=200), nullable=True),
        sa.Column("sleep_schedule", sa.String(length=200), nullable=True),
        sa.Column("noise_tolerance", sa.String(length=200), nullable=True),
        sa.Column("social_activity", sa.String(length=200), nullable=True),
        sa.Column("guests_expectation", sa.String(length=200), nullable=True),
        sa.Column("smoking_preference", sa.String(length=200), nullable=True),
        sa.Column("pet_preference", sa.String(length=200), nullable=True),
        sa.Column("shared_space", sa.String(length=200), nullable=True),
        sa.Column("furnishing_expectation", sa.String(length=200), nullable=True),
        sa.Column("living_arrangements", sa.String(length=200), nullable=True),
        sa.Column("budget", sa.Numeric(precision=12, scale=2), nullable=True),
        sa.Column("expense_expectations", sa.String(length=200), nullable=True),
        sa.Column("rent_payment_expectations", sa.String(length=200), nullable=True),
        sa.Column(
            "consent_given",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", name="uq_roommate_preferences_user_id"),
    )
    op.create_index(
        "ix_roommate_preferences_user_id",
        "roommate_preferences",
        ["user_id"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("ix_roommate_preferences_user_id", table_name="roommate_preferences")
    op.drop_table("roommate_preferences")

