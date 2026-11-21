"""Add granular RBAC permissions, overrides, delegation policies, and audit logs

Revision ID: m1n2o3p4q5r6
Revises: l0m1n2o3p4q5
Create Date: 2026-11-18 20:42:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "m1n2o3p4q5r6"
down_revision: str | None = "l0m1n2o3p4q5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. Extend existing roles table with metadata & protection flags (additive only)
    op.add_column("roles", sa.Column("display_name", sa.String(length=120), nullable=True))
    op.add_column(
        "roles",
        sa.Column("category", sa.String(length=32), server_default="CUSTOM", nullable=False),
    )
    op.add_column(
        "roles",
        sa.Column("is_system", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )
    op.add_column(
        "roles",
        sa.Column("is_protected", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )
    op.add_column(
        "roles",
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
    )
    op.add_column(
        "roles",
        sa.Column(
            "can_be_delegated", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
    )
    op.add_column(
        "roles",
        sa.Column(
            "owner_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )
    op.create_index(op.f("ix_roles_owner_id"), "roles", ["owner_id"], unique=False)

    # 2. permissions
    op.create_table(
        "permissions",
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
        sa.Column("code", sa.String(length=100), nullable=False),
        sa.Column("module", sa.String(length=64), nullable=False),
        sa.Column("action", sa.String(length=32), nullable=False),
        sa.Column("label", sa.String(length=160), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.Column(
            "is_tenant_applicable", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column(
            "is_delegatable_by_default",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("is_protected", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_permissions")),
    )
    op.create_index(op.f("ix_permissions_code"), "permissions", ["code"], unique=True)
    op.create_index(op.f("ix_permissions_module"), "permissions", ["module"], unique=False)

    # 3. role_permissions
    op.create_table(
        "role_permissions",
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
            "role_id",
            sa.Uuid(),
            sa.ForeignKey("roles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "permission_id",
            sa.Uuid(),
            sa.ForeignKey("permissions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_role_permissions")),
        sa.UniqueConstraint("role_id", "permission_id", name="uq_role_permission"),
    )
    op.create_index(
        op.f("ix_role_permissions_role_id"), "role_permissions", ["role_id"], unique=False
    )
    op.create_index(
        op.f("ix_role_permissions_permission_id"),
        "role_permissions",
        ["permission_id"],
        unique=False,
    )

    # 4. user_permission_overrides
    op.create_table(
        "user_permission_overrides",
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
        sa.Column(
            "permission_id",
            sa.Uuid(),
            sa.ForeignKey("permissions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("effect", sa.String(length=16), nullable=False),
        sa.Column(
            "property_id",
            sa.Uuid(),
            sa.ForeignKey("properties.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "granted_by_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("reason", sa.String(length=255), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_permission_overrides")),
        sa.UniqueConstraint("user_id", "permission_id", name="uq_user_permission_override"),
    )
    op.create_index(
        op.f("ix_user_permission_overrides_user_id"),
        "user_permission_overrides",
        ["user_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_user_permission_overrides_permission_id"),
        "user_permission_overrides",
        ["permission_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_user_permission_overrides_property_id"),
        "user_permission_overrides",
        ["property_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_user_permission_overrides_granted_by_id"),
        "user_permission_overrides",
        ["granted_by_id"],
        unique=False,
    )

    # 5. manager_delegation_policies
    op.create_table(
        "manager_delegation_policies",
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
            "owner_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "permission_id",
            sa.Uuid(),
            sa.ForeignKey("permissions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "can_manager_manage", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_manager_delegation_policies")),
        sa.UniqueConstraint("owner_id", "permission_id", name="uq_owner_delegation_policy"),
    )
    op.create_index(
        op.f("ix_manager_delegation_policies_owner_id"),
        "manager_delegation_policies",
        ["owner_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_manager_delegation_policies_permission_id"),
        "manager_delegation_policies",
        ["permission_id"],
        unique=False,
    )

    # 6. rbac_audit_logs
    op.create_table(
        "rbac_audit_logs",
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
            "actor_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("actor_email", sa.String(length=255), nullable=False),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("target_type", sa.String(length=32), nullable=False),
        sa.Column("target_id", sa.String(length=64), nullable=True),
        sa.Column("target_label", sa.String(length=255), nullable=True),
        sa.Column(
            "property_id",
            sa.Uuid(),
            sa.ForeignKey("properties.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("previous_value", sa.JSON(), nullable=True),
        sa.Column("new_value", sa.JSON(), nullable=True),
        sa.Column("reason", sa.String(length=500), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_rbac_audit_logs")),
    )
    op.create_index(
        op.f("ix_rbac_audit_logs_actor_id"), "rbac_audit_logs", ["actor_id"], unique=False
    )
    op.create_index(
        op.f("ix_rbac_audit_logs_actor_email"), "rbac_audit_logs", ["actor_email"], unique=False
    )
    op.create_index(
        op.f("ix_rbac_audit_logs_action"), "rbac_audit_logs", ["action"], unique=False
    )
    op.create_index(
        op.f("ix_rbac_audit_logs_target_type"), "rbac_audit_logs", ["target_type"], unique=False
    )
    op.create_index(
        op.f("ix_rbac_audit_logs_target_id"), "rbac_audit_logs", ["target_id"], unique=False
    )
    op.create_index(
        op.f("ix_rbac_audit_logs_property_id"), "rbac_audit_logs", ["property_id"], unique=False
    )


def downgrade() -> None:
    op.drop_table("rbac_audit_logs")
    op.drop_table("manager_delegation_policies")
    op.drop_table("user_permission_overrides")
    op.drop_table("role_permissions")
    op.drop_table("permissions")
    op.drop_index(op.f("ix_roles_owner_id"), table_name="roles")
    op.drop_column("roles", "owner_id")
    op.drop_column("roles", "can_be_delegated")
    op.drop_column("roles", "is_active")
    op.drop_column("roles", "is_protected")
    op.drop_column("roles", "is_system")
    op.drop_column("roles", "category")
    op.drop_column("roles", "display_name")
