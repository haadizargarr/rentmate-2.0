"""Add workspace multi-tenancy models, foreign keys, and default seed data

Revision ID: n2o3p4q5r6s7
Revises: m1n2o3p4q5r6
Create Date: 2026-11-19 20:00:00.000000

"""

from collections.abc import Sequence
import uuid
import bcrypt
import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "n2o3p4q5r6s7"
down_revision: str | None = "m1n2o3p4q5r6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def hash_pw(password: str) -> str:
    pw_bytes = password.encode("utf-8")
    return bcrypt.hashpw(pw_bytes, bcrypt.gensalt(rounds=12)).decode("utf-8")


def upgrade() -> None:
    # 1. Create workspaces table
    op.create_table(
        "workspaces",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("slug", sa.String(length=160), nullable=False),
        sa.Column(
            "owner_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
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
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_workspaces_slug", "workspaces", ["slug"], unique=True)
    op.create_index("ix_workspaces_owner_id", "workspaces", ["owner_id"])

    # 2. Create workspace_memberships table
    op.create_table(
        "workspace_memberships",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "workspace_id",
            sa.Uuid(),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "role_name",
            sa.String(length=64),
            server_default="property_owner",
            nullable=False,
        ),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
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
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("workspace_id", "user_id", name="uq_workspace_membership_user"),
    )
    op.create_index("ix_workspace_memberships_workspace_id", "workspace_memberships", ["workspace_id"])
    op.create_index("ix_workspace_memberships_user_id", "workspace_memberships", ["user_id"])
    op.create_index(
        "ix_workspace_memberships_workspace_user",
        "workspace_memberships",
        ["workspace_id", "user_id"],
    )

    # 3. Create support_sessions table
    op.create_table(
        "support_sessions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "admin_user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "workspace_id",
            sa.Uuid(),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("is_read_only", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_support_sessions_admin_workspace",
        "support_sessions",
        ["admin_user_id", "workspace_id"],
    )
    op.create_index(
        "ix_support_sessions_active_expiry",
        "support_sessions",
        ["is_active", "expires_at"],
    )

    # 4. Add nullable workspace_id column to existing entity tables
    op.add_column(
        "properties",
        sa.Column(
            "workspace_id",
            sa.Uuid(),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=True,
        ),
    )
    op.add_column(
        "tenants",
        sa.Column(
            "workspace_id",
            sa.Uuid(),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=True,
        ),
    )
    op.add_column(
        "households",
        sa.Column(
            "workspace_id",
            sa.Uuid(),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=True,
        ),
    )
    op.add_column(
        "documents",
        sa.Column(
            "workspace_id",
            sa.Uuid(),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=True,
        ),
    )
    op.add_column(
        "user_invitations",
        sa.Column(
            "workspace_id",
            sa.Uuid(),
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=True,
        ),
    )
    op.add_column(
        "rbac_audit_logs",
        sa.Column(
            "workspace_id",
            sa.Uuid(),
            sa.ForeignKey("workspaces.id", ondelete="SET NULL"),
            nullable=True,
        ),
    )

    # 5. Data Migration: seed default workspace & backfill existing records
    conn = op.get_bind()

    # Find owner
    owner_row = conn.execute(
        sa.text("SELECT id FROM users WHERE email = 'owner@example.com'")
    ).fetchone()
    if not owner_row:
        owner_row = conn.execute(
            sa.text("SELECT id FROM users ORDER BY created_at LIMIT 1")
        ).fetchone()

    default_ws_id = None
    if owner_row:
        owner_id = owner_row[0]
        default_ws_id = uuid.uuid4()
        conn.execute(
            sa.text(
                """
                INSERT INTO workspaces (id, name, slug, owner_id, is_active, created_at, updated_at)
                VALUES (:id, 'Acme Living', 'acme-living', :owner_id, true, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                """
            ),
            {"id": default_ws_id, "owner_id": owner_id},
        )

        # Backfill workspace_id on properties, tenants, households, documents, user_invitations, rbac_audit_logs
        conn.execute(
            sa.text("UPDATE properties SET workspace_id = :ws_id WHERE workspace_id IS NULL"),
            {"ws_id": default_ws_id},
        )
        conn.execute(
            sa.text("UPDATE tenants SET workspace_id = :ws_id WHERE workspace_id IS NULL"),
            {"ws_id": default_ws_id},
        )
        conn.execute(
            sa.text("UPDATE households SET workspace_id = :ws_id WHERE workspace_id IS NULL"),
            {"ws_id": default_ws_id},
        )
        conn.execute(
            sa.text("UPDATE documents SET workspace_id = :ws_id WHERE workspace_id IS NULL"),
            {"ws_id": default_ws_id},
        )
        conn.execute(
            sa.text("UPDATE user_invitations SET workspace_id = :ws_id WHERE workspace_id IS NULL"),
            {"ws_id": default_ws_id},
        )
        conn.execute(
            sa.text("UPDATE rbac_audit_logs SET workspace_id = :ws_id WHERE workspace_id IS NULL"),
            {"ws_id": default_ws_id},
        )

        # Create workspace memberships for all existing users in rentmate_dev
        user_rows = conn.execute(
            sa.text(
                """
                SELECT DISTINCT u.id, u.email,
                       COALESCE(
                           (SELECT r.name FROM user_roles ur JOIN roles r ON r.id = ur.role_id
                            WHERE ur.user_id = u.id AND r.name != 'admin' LIMIT 1),
                           'tenant'
                       ) as primary_role
                FROM users u
                """
            )
        ).fetchall()

        for u_id, u_email, p_role in user_rows:
            conn.execute(
                sa.text(
                    """
                    INSERT INTO workspace_memberships (id, workspace_id, user_id, role_name, is_active, created_at, updated_at)
                    VALUES (:id, :ws_id, :u_id, :role_name, true, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                    ON CONFLICT (workspace_id, user_id) DO NOTHING
                    """
                ),
                {
                    "id": uuid.uuid4(),
                    "ws_id": default_ws_id,
                    "u_id": u_id,
                    "role_name": p_role,
                },
            )

        # Platform Super Admin Separation:
        # 1. Create dedicated superadmin@rentmate.com if not exists
        superadmin_row = conn.execute(
            sa.text("SELECT id FROM users WHERE email = 'superadmin@rentmate.com'")
        ).fetchone()

        admin_role = conn.execute(
            sa.text("SELECT id FROM roles WHERE name = 'admin'")
        ).fetchone()

        if not admin_role:
            admin_role_id = uuid.uuid4()
            conn.execute(
                sa.text(
                    """
                    INSERT INTO roles (id, name, display_name, category, is_system, is_protected, is_active, description, created_at, updated_at)
                    VALUES (:id, 'admin', 'Platform Super Admin', 'SYSTEM', true, true, true, 'Full platform administration authority', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                    """
                ),
                {"id": admin_role_id},
            )
        else:
            admin_role_id = admin_role[0]

        if not superadmin_row:
            superadmin_id = uuid.uuid4()
            superadmin_pw_hash = hash_pw("SuperAdminPass123!")
            conn.execute(
                sa.text(
                    """
                    INSERT INTO users (id, email, password_hash, full_name, is_active, is_verified, status, created_at, updated_at)
                    VALUES (:id, 'superadmin@rentmate.com', :pw_hash, 'Platform Super Admin', true, true, 'ACTIVE', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                    """
                ),
                {"id": superadmin_id, "pw_hash": superadmin_pw_hash},
            )
            # Assign admin role to superadmin
            conn.execute(
                sa.text(
                    """
                    INSERT INTO user_roles (id, user_id, role_id, created_at, updated_at)
                    VALUES (:id, :u_id, :r_id, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                    """
                ),
                {"id": uuid.uuid4(), "u_id": superadmin_id, "r_id": admin_role_id},
            )

        # 2. Strip 'admin' role from owner@example.com so owner cannot act as platform superadmin
        if admin_role_id and owner_row:
            conn.execute(
                sa.text(
                    """
                    DELETE FROM user_roles
                    WHERE user_id = :owner_id AND role_id = :admin_role_id
                    """
                ),
                {"owner_id": owner_id, "admin_role_id": admin_role_id},
            )

    # 6. Alter columns to NOT NULL if default workspace was seeded
    if default_ws_id is not None:
        op.alter_column("properties", "workspace_id", nullable=False)
        op.alter_column("tenants", "workspace_id", nullable=False)
        op.alter_column("households", "workspace_id", nullable=False)
        op.alter_column("documents", "workspace_id", nullable=False)

    # 7. Create indexes on workspace_id
    op.create_index("ix_properties_workspace_id", "properties", ["workspace_id"])
    op.create_index("ix_properties_workspace_status", "properties", ["workspace_id", "status"])
    op.create_index("ix_tenants_workspace_id", "tenants", ["workspace_id"])
    op.create_index("ix_tenants_workspace_status", "tenants", ["workspace_id", "status"])
    op.create_index("ix_households_workspace_id", "households", ["workspace_id"])
    op.create_index("ix_documents_workspace_id", "documents", ["workspace_id"])
    op.create_index("ix_user_invitations_workspace_id", "user_invitations", ["workspace_id"])
    op.create_index("ix_rbac_audit_logs_workspace_id", "rbac_audit_logs", ["workspace_id"])


def downgrade() -> None:
    op.drop_index("ix_rbac_audit_logs_workspace_id", table_name="rbac_audit_logs")
    op.drop_index("ix_user_invitations_workspace_id", table_name="user_invitations")
    op.drop_index("ix_documents_workspace_id", table_name="documents")
    op.drop_index("ix_households_workspace_id", table_name="households")
    op.drop_index("ix_tenants_workspace_status", table_name="tenants")
    op.drop_index("ix_tenants_workspace_id", table_name="tenants")
    op.drop_index("ix_properties_workspace_status", table_name="properties")
    op.drop_index("ix_properties_workspace_id", table_name="properties")

    op.drop_column("rbac_audit_logs", "workspace_id")
    op.drop_column("user_invitations", "workspace_id")
    op.drop_column("documents", "workspace_id")
    op.drop_column("households", "workspace_id")
    op.drop_column("tenants", "workspace_id")
    op.drop_column("properties", "workspace_id")

    op.drop_table("support_sessions")
    op.drop_table("workspace_memberships")
    op.drop_table("workspaces")
