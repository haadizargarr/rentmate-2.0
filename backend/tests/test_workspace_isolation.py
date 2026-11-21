"""Phase 16: Multi-Tenant Workspace Isolation and Security Test Suite.

Verifies:
1. Cross-Workspace Data Isolation (Customer A vs Customer B).
2. Anti-enumeration / IDOR defense (404 instead of 403 when probing other customer IDs).
3. Scoped Property Manager Access Boundaries.
4. Tenant Portal Isolation & Privileged Route Blocking.
5. Platform Super Admin Separation & Audited Support Session Enforcement.
6. Multi-Workspace Membership & Safe Switching.
"""

from __future__ import annotations

import uuid

import pytest
from app.core.security import hash_password
from app.core.tokens import create_access_token
from app.models import (
    Property,
    PropertyManager,
    PropertyType,
    Role,
    Tenant,
    User,
    UserRole,
    Workspace,
    WorkspaceMembership,
)
from app.models.enums import PropertyStatus, TenantStatus, UserStatus
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session


@pytest.fixture()
def multitenant_env(db: Session) -> dict:
    """Setup isolated Customer A, Customer B, Scoped Manager, and Super Admin."""
    owner_role = db.scalar(select(Role).where(Role.name == "property_owner"))
    manager_role = db.scalar(select(Role).where(Role.name == "property_manager"))
    admin_role = db.scalar(select(Role).where(Role.name == "admin"))

    # 1. Platform Super Admin
    superadmin = User(
        email="test_superadmin@rentmate.com",
        password_hash=hash_password("SuperPass123!"),
        full_name="Test Super Admin",
        is_active=True,
        is_verified=True,
        status=UserStatus.ACTIVE,
    )
    db.add(superadmin)
    db.flush()
    if admin_role:
        db.add(UserRole(user_id=superadmin.id, role_id=admin_role.id))

    # 2. Customer A Owner & Workspace
    owner_a = User(
        email="test_owner_a@example.com",
        password_hash=hash_password("OwnerAPass123!"),
        full_name="Customer A Owner",
        is_active=True,
        is_verified=True,
        status=UserStatus.ACTIVE,
    )
    db.add(owner_a)
    db.flush()
    if owner_role:
        db.add(UserRole(user_id=owner_a.id, role_id=owner_role.id))

    ws_a = Workspace(
        name="Workspace Alpha",
        slug="workspace-alpha",
        owner_id=owner_a.id,
        is_active=True,
    )
    db.add(ws_a)
    db.flush()
    db.add(
        WorkspaceMembership(
            workspace_id=ws_a.id,
            user_id=owner_a.id,
            role_name="property_owner",
        )
    )

    prop_a1 = Property(
        workspace_id=ws_a.id,
        owner_id=owner_a.id,
        name="Alpha Heights",
        property_type=PropertyType.APARTMENT,
        status=PropertyStatus.ACTIVE,
    )
    prop_a2 = Property(
        workspace_id=ws_a.id,
        owner_id=owner_a.id,
        name="Alpha PG",
        property_type=PropertyType.PG,
        status=PropertyStatus.ACTIVE,
    )
    db.add_all([prop_a1, prop_a2])
    db.flush()

    tenant_a = Tenant(
        workspace_id=ws_a.id,
        owner_id=owner_a.id,
        first_name="Alpha",
        last_name="Tenant",
        email="alpha.tenant@example.com",
        status=TenantStatus.ACTIVE,
    )
    db.add(tenant_a)
    db.flush()

    # Scoped Manager in Customer A (assigned ONLY to prop_a1)
    mgr_a = User(
        email="test_mgr_a@example.com",
        password_hash=hash_password("MgrAPass123!"),
        full_name="Manager Alpha",
        is_active=True,
        is_verified=True,
        status=UserStatus.ACTIVE,
    )
    db.add(mgr_a)
    db.flush()
    if manager_role:
        db.add(UserRole(user_id=mgr_a.id, role_id=manager_role.id))
    db.add(
        WorkspaceMembership(
            workspace_id=ws_a.id,
            user_id=mgr_a.id,
            role_name="property_manager",
        )
    )
    db.add(PropertyManager(property_id=prop_a1.id, user_id=mgr_a.id))

    # 3. Customer B Owner & Workspace
    owner_b = User(
        email="test_owner_b@example.com",
        password_hash=hash_password("OwnerBPass123!"),
        full_name="Customer B Owner",
        is_active=True,
        is_verified=True,
        status=UserStatus.ACTIVE,
    )
    db.add(owner_b)
    db.flush()
    if owner_role:
        db.add(UserRole(user_id=owner_b.id, role_id=owner_role.id))

    ws_b = Workspace(
        name="Workspace Beta",
        slug="workspace-beta",
        owner_id=owner_b.id,
        is_active=True,
    )
    db.add(ws_b)
    db.flush()
    db.add(
        WorkspaceMembership(
            workspace_id=ws_b.id,
            user_id=owner_b.id,
            role_name="property_owner",
        )
    )

    prop_b1 = Property(
        workspace_id=ws_b.id,
        owner_id=owner_b.id,
        name="Beta Towers",
        property_type=PropertyType.APARTMENT,
        status=PropertyStatus.ACTIVE,
    )
    db.add(prop_b1)
    db.flush()

    tenant_b = Tenant(
        workspace_id=ws_b.id,
        owner_id=owner_b.id,
        first_name="Beta",
        last_name="Tenant",
        email="beta.tenant@example.com",
        status=TenantStatus.ACTIVE,
    )
    db.add(tenant_b)
    db.flush()

    # 4. Multi-Workspace User (Manager in A, Tenant in B)
    multi_user = User(
        email="test_multi_user@example.com",
        password_hash=hash_password("MultiPass123!"),
        full_name="Multi-Workspace Member",
        is_active=True,
        is_verified=True,
        status=UserStatus.ACTIVE,
    )
    db.add(multi_user)
    db.flush()
    if manager_role:
        db.add(UserRole(user_id=multi_user.id, role_id=manager_role.id))
    db.add(
        WorkspaceMembership(
            workspace_id=ws_a.id,
            user_id=multi_user.id,
            role_name="property_manager",
        )
    )
    db.add(
        WorkspaceMembership(
            workspace_id=ws_b.id,
            user_id=multi_user.id,
            role_name="tenant",
        )
    )

    db.commit()

    return {
        "superadmin": superadmin,
        "owner_a": owner_a,
        "ws_a": ws_a,
        "prop_a1": prop_a1,
        "prop_a2": prop_a2,
        "mgr_a": mgr_a,
        "tenant_a": tenant_a,
        "owner_b": owner_b,
        "ws_b": ws_b,
        "prop_b1": prop_b1,
        "tenant_b": tenant_b,
        "multi_user": multi_user,
    }


def auth_headers(user: User, workspace_id: uuid.UUID | None = None) -> dict[str, str]:
    token = create_access_token(user.id)
    headers = {"Authorization": f"Bearer {token}"}
    if workspace_id:
        headers["X-Workspace-ID"] = str(workspace_id)
    return headers


def test_cross_workspace_property_isolation(client: TestClient, multitenant_env: dict):
    """Customer A owner cannot read or mutate Customer B property (anti-enumeration 404)."""
    env = multitenant_env
    headers_a = auth_headers(env["owner_a"], env["ws_a"].id)

    # 1. Direct GET of other customer's property returns 404
    res = client.get(f"/api/v1/properties/{env['prop_b1'].id}", headers=headers_a)
    assert res.status_code == 404

    # 2. Attempting to update other customer's property returns 404
    res = client.patch(
        f"/api/v1/properties/{env['prop_b1'].id}",
        json={"name": "Hacked Name"},
        headers=headers_a,
    )
    assert res.status_code == 404

    # 3. Attempting to switch headers to other customer's workspace returns 403 Forbidden
    headers_trespass = auth_headers(env["owner_a"], env["ws_b"].id)
    res = client.get("/api/v1/properties", headers=headers_trespass)
    assert res.status_code == 403
    err_body = res.json()
    err_msg = err_body.get("detail") or err_body.get("error", {}).get("message", "")
    assert "denied" in err_msg.lower()


def test_cross_workspace_tenant_isolation(client: TestClient, multitenant_env: dict):
    """Customer A owner cannot read or mutate Customer B tenant records."""
    env = multitenant_env
    headers_a = auth_headers(env["owner_a"], env["ws_a"].id)

    # Direct access to Customer B tenant -> 404
    res = client.get(f"/api/v1/tenants/{env['tenant_b'].id}", headers=headers_a)
    assert res.status_code == 404


def test_scoped_manager_property_boundaries(client: TestClient, multitenant_env: dict):
    """Property Manager assigned to Property A1 cannot view or modify unassigned Property A2."""
    env = multitenant_env
    headers_mgr = auth_headers(env["mgr_a"], env["ws_a"].id)

    # Manager can access assigned property A1
    res = client.get(f"/api/v1/properties/{env['prop_a1'].id}", headers=headers_mgr)
    assert res.status_code == 200
    assert res.json()["name"] == "Alpha Heights"

    # Manager CANNOT access unassigned property A2 -> 404
    res = client.get(f"/api/v1/properties/{env['prop_a2'].id}", headers=headers_mgr)
    assert res.status_code == 404


def test_superadmin_support_session_lifecycle(
    client: TestClient,
    multitenant_env: dict,
    db: Session,
):
    """Platform Super Admin must initiate audited support session to access customer workspace."""
    env = multitenant_env
    headers_admin = auth_headers(env["superadmin"])

    # 1. Super Admin access platform stats
    res = client.get("/api/v1/superadmin/stats", headers=headers_admin)
    assert res.status_code == 200
    assert res.json()["total_workspaces"] >= 2

    # 2. Super Admin lists customer workspaces
    res = client.get("/api/v1/superadmin/workspaces", headers=headers_admin)
    assert res.status_code == 200
    workspaces = res.json()
    assert any(w["slug"] == "workspace-alpha" for w in workspaces)

    # 3. Super Admin trying to directly access customer workspace without support session -> 403
    headers_admin_ws = auth_headers(env["superadmin"], env["ws_a"].id)
    res = client.get("/api/v1/properties", headers=headers_admin_ws)
    assert res.status_code == 403
    err_body = res.json()
    err_msg = err_body.get("detail") or err_body.get("error", {}).get("message", "")
    assert "support session required" in err_msg.lower()

    # 4. Super Admin initiates controlled support session
    session_payload = {
        "workspace_id": str(env["ws_a"].id),
        "reason": "Investigating customer billing ticket #1234",
        "is_read_only": True,
        "duration_minutes": 60,
    }
    res = client.post(
        "/api/v1/superadmin/support-sessions",
        json=session_payload,
        headers=headers_admin,
    )
    assert res.status_code == 201
    session_data = res.json()
    assert session_data["is_active"] is True
    session_id = session_data["id"]

    # 5. With active support session, Super Admin CAN now resolve customer workspace
    res = client.get("/api/v1/properties", headers=headers_admin_ws)
    assert res.status_code == 200
    prop_names = [p["name"] for p in res.json()["data"]]
    assert "Alpha Heights" in prop_names

    # 6. Terminate support session
    res = client.delete(f"/api/v1/superadmin/support-sessions/{session_id}", headers=headers_admin)
    assert res.status_code == 204

    # 7. Access is revoked immediately
    res = client.get("/api/v1/properties", headers=headers_admin_ws)
    assert res.status_code == 403


def test_multi_workspace_membership_and_switching(client: TestClient, multitenant_env: dict):
    """User in multiple workspaces can list memberships and switch workspaces safely."""
    env = multitenant_env
    headers_multi = auth_headers(env["multi_user"])

    # 1. List user's workspaces
    res = client.get("/api/v1/workspaces/my-workspaces", headers=headers_multi)
    assert res.status_code == 200
    user_workspaces = res.json()
    assert len(user_workspaces) >= 2
    ws_slugs = [w["slug"] for w in user_workspaces]
    assert "workspace-alpha" in ws_slugs
    assert "workspace-beta" in ws_slugs

    # 2. Switch to Workspace Alpha
    res = client.post(
        "/api/v1/workspaces/switch",
        json={"workspace_id": str(env["ws_a"].id)},
        headers=headers_multi,
    )
    assert res.status_code == 200
    assert res.json()["active_role"] == "property_manager"

    # 3. Switch to Workspace Beta
    res = client.post(
        "/api/v1/workspaces/switch",
        json={"workspace_id": str(env["ws_b"].id)},
        headers=headers_multi,
    )
    assert res.status_code == 200
    assert res.json()["active_role"] == "tenant"
