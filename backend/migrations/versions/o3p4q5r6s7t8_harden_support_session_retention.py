"""Harden support session retention and sync timestamps.

Revision ID: o3p4q5r6s7t8
Revises: n2o3p4q5r6s7
Create Date: 2026-11-19 23:15:00.000000
"""

from alembic import op
import sqlalchemy as sa


revision = "o3p4q5r6s7t8"
down_revision = "n2o3p4q5r6s7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # 1. Add created_at and updated_at to support_sessions to match BaseModel
    op.add_column(
        "support_sessions",
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
    )
    op.add_column(
        "support_sessions",
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
    )

    # 2. Harden support_sessions foreign keys to RESTRICT instead of CASCADE (P16.8-02)
    # This prevents deletion of workspaces or admin users from destroying support audit trails.
    op.drop_constraint(
        "support_sessions_admin_user_id_fkey",
        "support_sessions",
        type_="foreignkey",
    )
    op.create_foreign_key(
        "support_sessions_admin_user_id_fkey",
        "support_sessions",
        "users",
        ["admin_user_id"],
        ["id"],
        ondelete="RESTRICT",
    )

    op.drop_constraint(
        "support_sessions_workspace_id_fkey",
        "support_sessions",
        type_="foreignkey",
    )
    op.create_foreign_key(
        "support_sessions_workspace_id_fkey",
        "support_sessions",
        "workspaces",
        ["workspace_id"],
        ["id"],
        ondelete="RESTRICT",
    )


def downgrade() -> None:
    op.drop_constraint(
        "support_sessions_workspace_id_fkey",
        "support_sessions",
        type_="foreignkey",
    )
    op.create_foreign_key(
        "support_sessions_workspace_id_fkey",
        "support_sessions",
        "workspaces",
        ["workspace_id"],
        ["id"],
        ondelete="CASCADE",
    )

    op.drop_constraint(
        "support_sessions_admin_user_id_fkey",
        "support_sessions",
        type_="foreignkey",
    )
    op.create_foreign_key(
        "support_sessions_admin_user_id_fkey",
        "support_sessions",
        "users",
        ["admin_user_id"],
        ["id"],
        ondelete="CASCADE",
    )

    op.drop_column("support_sessions", "updated_at")
    op.drop_column("support_sessions", "created_at")
