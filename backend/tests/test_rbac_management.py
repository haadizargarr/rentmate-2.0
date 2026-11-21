"""Comprehensive RBAC, Role Management, Dynamic Permission Propagation,
Delegated Property Manager Authority, Per-User Overrides, and Audit Log tests.

Covers all 20 mandatory RBAC & Security acceptance scenarios.
"""

from __future__ import annotations

import io
from datetime import date, timedelta
from decimal import Decimal

from app.core.security import hash_password
from app.models import (
    Property,
    PropertyManager,
    RentCharge,
    Role,
    RoleName,
    Tenancy,
    Tenant,
    Unit,
    User,
)
from app.models.enums import (
    RentChargeStatus,
    TenancyStatus,
    TenantStatus,
    UserStatus,
)
from app.services.auth_service import issue_token
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session


def _headers(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {issue_token(user)}"}


def _create_user_with_role(
    db: Session,
    email: str,
    full_name: str,
    role_name: str,
    *,
    property_to_manage: Property | None = None,
) -> User:
    role = db.scalar(select(Role).where(Role.name == role_name))
    assert role is not None, f"Role {role_name} not seeded"
    user = User(
        email=email,
        password_hash=hash_password("TestPass123!"),
        full_name=full_name,
        is_active=True,
        is_verified=True,
        status=UserStatus.ACTIVE,
    )
    user.roles.append(role)
    db.add(user)
    db.flush()
    if property_to_manage is not None:
        db.add(PropertyManager(property_id=property_to_manage.id, user_id=user.id))
    db.commit()
    db.refresh(user)
    return user


def _create_tenancy_and_charge(
    db: Session,
    owner: User,
    prop: Property,
    tenant_email: str,
    tenant_name: str,
) -> tuple[Tenant, Tenancy, RentCharge]:
    unit = Unit(
        property_id=prop.id,
        number=f"U-{tenant_email[:6]}",
        name=f"Unit {tenant_email[:6]}",
    )
    db.add(unit)
    db.flush()

    parts = tenant_name.split(" ", 1)
    tenant = Tenant(
        owner_id=owner.id,
        first_name=parts[0],
        last_name=parts[1] if len(parts) > 1 else "User",
        email=tenant_email,
        status=TenantStatus.ACTIVE,
    )
    db.add(tenant)
    db.flush()

    today = date.today()
    tenancy = Tenancy(
        property_id=prop.id,
        unit_id=unit.id,
        tenant_id=tenant.id,
        start_date=today - timedelta(days=30),
        monthly_rent=Decimal("15000.00"),
        security_deposit=Decimal("30000.00"),
        status=TenancyStatus.ACTIVE,
    )
    db.add(tenancy)
    db.flush()

    charge = RentCharge(
        tenancy_id=tenancy.id,
        tenant_id=tenant.id,
        property_id=prop.id,
        billing_period_start=today.replace(day=1),
        billing_period_end=today.replace(day=28),
        due_date=today + timedelta(days=5),
        amount=Decimal("15000.00"),
        paid_amount=Decimal("0.00"),
        status=RentChargeStatus.PENDING,
        description="Monthly Rent",
    )
    db.add(charge)
    db.commit()
    db.refresh(tenant)
    db.refresh(tenancy)
    db.refresh(charge)
    return tenant, tenancy, charge


# ---------------------------------------------------------------------------
# Scenarios 1, 2, 3: Owner full access, Custom role CRUD & Duplicate
# ---------------------------------------------------------------------------


def test_owner_accesses_all_rbac_modules_and_crud_custom_role(
    client: TestClient,
    owner_with_property: tuple[User, Property],
) -> None:
    owner, _ = owner_with_property
    headers = _headers(owner)

    # Scenario 1: Owner accesses permissions catalogue (all 29 modules), roles, delegation, audit
    perms_resp = client.get("/api/v1/rbac/permissions", headers=headers)
    assert perms_resp.status_code == 200
    groups = perms_resp.json()
    assert len(groups) == 29

    roles_resp = client.get("/api/v1/rbac/roles", headers=headers)
    assert roles_resp.status_code == 200
    role_names = {r["name"] for r in roles_resp.json()}
    assert {
        "admin",
        "property_owner",
        "senior_property_manager",
        "property_manager",
        "tenant",
        "limited_tenant",
        "roommate",
    }.issubset(role_names)

    # Scenario 2: Create custom role "Property Finance Manager"
    create_resp = client.post(
        "/api/v1/rbac/roles",
        headers=headers,
        json={
            "display_name": "Property Finance Manager",
            "description": "Manages rent charges and payment recording",
            "category": "CUSTOM",
            "permission_codes": [
                "dashboard.view",
                "properties.view",
                "rent_charges.view",
                "payments.view",
                "payments.create",
            ],
            "reason": "Initial finance role setup",
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    created = create_resp.json()
    role_id = created["id"]
    assert created["display_name"] == "Property Finance Manager"
    assert "payments.create" in created["permission_codes"]
    assert created["is_system"] is False

    # Scenario 3a: Edit custom role metadata
    edit_resp = client.patch(
        f"/api/v1/rbac/roles/{role_id}",
        headers=headers,
        json={
            "display_name": "Property Finance Lead",
            "description": "Updated finance lead description",
        },
    )
    assert edit_resp.status_code == 200
    assert edit_resp.json()["display_name"] == "Property Finance Lead"

    # Scenario 3b: Duplicate custom role
    dup_resp = client.post(
        f"/api/v1/rbac/roles/{role_id}/duplicate",
        headers=headers,
        json={"display_name": "Property Finance Auditor"},
    )
    assert dup_resp.status_code == 201
    duplicated = dup_resp.json()
    assert duplicated["display_name"] == "Property Finance Auditor"
    assert set(duplicated["permission_codes"]) == set(created["permission_codes"])

    # Unused duplicate can be deleted
    del_resp = client.delete(f"/api/v1/rbac/roles/{duplicated['id']}", headers=headers)
    assert del_resp.status_code == 200


# ---------------------------------------------------------------------------
# Scenarios 4, 5, 6, 7, 8, 9: Dynamic Role Propagation across 3 Users + Reassign
# ---------------------------------------------------------------------------


def test_dynamic_permission_propagation_across_three_assigned_users(
    client: TestClient,
    db: Session,
    owner_with_property: tuple[User, Property],
) -> None:
    """Defining Acceptance Test:
    Editing a role's permissions IMMEDIATELY propagates to all 3 assigned users
    without editing any user individually.
    """
    owner, prop = owner_with_property
    owner_headers = _headers(owner)

    _, tenancy, charge = _create_tenancy_and_charge(
        db, owner, prop, "autoqa_2026_fin_t@example.com", "Finance Tenant"
    )

    # Create custom role with rent_charges.view + payments.view + payments.create
    role_resp = client.post(
        "/api/v1/rbac/roles",
        headers=owner_headers,
        json={
            "display_name": "Property Finance Manager",
            "category": "CUSTOM",
            "permission_codes": [
                "rent_charges.view",
                "payments.view",
                "payments.create",
            ],
        },
    )
    assert role_resp.status_code == 201
    fin_role_id = role_resp.json()["id"]

    # Create 3 existing users and assign them to the custom role + property scope
    users: list[User] = []
    for idx in range(1, 4):
        u = _create_user_with_role(
            db,
            f"autoqa_2026_fin_u{idx}@example.com",
            f"Finance Staff {idx}",
            RoleName.PROPERTY_MANAGER.value,
            property_to_manage=prop,
        )
        assign_resp = client.put(
            f"/api/v1/rbac/users/{u.id}/roles",
            headers=owner_headers,
            json={"role_ids": [fin_role_id], "reason": "Assign finance role"},
        )
        assert assign_resp.status_code == 200, assign_resp.text
        users.append(u)

    # Verify all 3 users can view rent charges AND record payments (HTTP 201)
    for idx, u in enumerate(users, start=1):
        u_headers = _headers(u)
        rc_resp = client.get("/api/v1/rent-charges", headers=u_headers)
        assert rc_resp.status_code == 200
        rc_body = rc_resp.json()
        assert len(rc_body.get("data", [])) >= 1

        pay_resp = client.post(
            "/api/v1/payments",
            headers=u_headers,
            json={
                "tenancy_id": str(tenancy.id),
                "rent_charge_id": str(charge.id),
                "amount": "100.00",
                "payment_date": date.today().isoformat(),
                "payment_method": "ONLINE",
                "reference_number": f"REF-BEFORE-{idx}",
            },
        )
        assert pay_resp.status_code == 201, pay_resp.text

    # Owner removes ONLY payments.create from "Property Finance Manager"
    revoke_resp = client.put(
        f"/api/v1/rbac/roles/{fin_role_id}/permissions",
        headers=owner_headers,
        json={
            "permission_codes": ["rent_charges.view", "payments.view"],
            "reason": "Revoke payment creation centrally",
        },
    )
    assert revoke_resp.status_code == 200
    assert "payments.create" not in revoke_resp.json()["permission_codes"]

    # IMMEDIATELY, all 3 users get 403 on POST /payments (while GET /rent-charges still works!)
    for idx, u in enumerate(users, start=1):
        u_headers = _headers(u)
        rc_resp = client.get("/api/v1/rent-charges", headers=u_headers)
        assert rc_resp.status_code == 200

        blocked_pay = client.post(
            "/api/v1/payments",
            headers=u_headers,
            json={
                "tenancy_id": str(tenancy.id),
                "rent_charge_id": str(charge.id),
                "amount": "50.00",
                "payment_date": date.today().isoformat(),
                "payment_method": "ONLINE",
                "reference_number": f"REF-AFTER-{idx}",
            },
        )
        assert blocked_pay.status_code == 403, (
            f"User {idx} should be immediately blocked after role permission removal"
        )

    # Scenario 9: Reassign user 1 back to Property Manager -> regains payments.create immediately
    pm_role = db.scalar(select(Role).where(Role.name == RoleName.PROPERTY_MANAGER.value))
    assert pm_role is not None
    reassign_resp = client.put(
        f"/api/v1/rbac/users/{users[0].id}/roles",
        headers=owner_headers,
        json={"role_ids": [str(pm_role.id)], "reason": "Promote back to manager"},
    )
    assert reassign_resp.status_code == 200
    regained_pay = client.post(
        "/api/v1/payments",
        headers=_headers(users[0]),
        json={
            "tenancy_id": str(tenancy.id),
            "rent_charge_id": str(charge.id),
            "amount": "50.00",
            "payment_date": date.today().isoformat(),
            "payment_method": "ONLINE",
            "reference_number": "REF-REGAINED-1",
        },
    )
    assert regained_pay.status_code == 201, regained_pay.text


# ---------------------------------------------------------------------------
# Scenarios 10, 11: Per-User Permission Override (DENY) & Reset to Defaults
# ---------------------------------------------------------------------------


def test_per_user_deny_override_blocks_single_tenant_and_reset_restores(
    client: TestClient,
    db: Session,
    owner_with_property: tuple[User, Property],
) -> None:
    owner, prop = owner_with_property
    owner_headers = _headers(owner)

    t1_user = _create_user_with_role(
        db, "autoqa_2026_ov_t1@example.com", "Override Tenant 1", RoleName.TENANT.value
    )
    t2_user = _create_user_with_role(
        db, "autoqa_2026_ov_t2@example.com", "Override Tenant 2", RoleName.TENANT.value
    )
    _create_tenancy_and_charge(db, owner, prop, t1_user.email, t1_user.full_name)
    _create_tenancy_and_charge(db, owner, prop, t2_user.email, t2_user.full_name)

    # Apply DENY override on documents.upload ONLY for tenant 1
    ov_resp = client.put(
        f"/api/v1/rbac/users/{t1_user.id}/overrides",
        headers=owner_headers,
        json={
            "permission_code": "documents.upload",
            "effect": "DENY",
            "reason": "Temporarily suspend document uploads",
        },
    )
    assert ov_resp.status_code == 200
    assert "documents.upload" not in ov_resp.json()["effective_permission_codes"]

    # Tenant 1 is blocked (403)
    t1_upload = client.post(
        "/api/v1/documents",
        headers=_headers(t1_user),
        data={"document_type": "ID_PROOF", "title": "Blocked Upload"},
        files={"file": ("id.pdf", io.BytesIO(b"%PDF-1.4\n%test\n"), "application/pdf")},
    )
    assert t1_upload.status_code == 403

    # Tenant 2 (same Tenant role, no override) succeeds (201)
    t2_upload = client.post(
        "/api/v1/documents",
        headers=_headers(t2_user),
        data={"document_type": "ID_PROOF", "title": "Allowed Upload"},
        files={"file": ("id.pdf", io.BytesIO(b"%PDF-1.4\n%test\n"), "application/pdf")},
    )
    assert t2_upload.status_code == 201, t2_upload.text

    # Scenario 11: Reset tenant 1 overrides -> documents.upload immediately restored!
    reset_resp = client.delete(
        f"/api/v1/rbac/users/{t1_user.id}/overrides",
        headers=owner_headers,
    )
    assert reset_resp.status_code == 200
    assert "documents.upload" in reset_resp.json()["effective_permission_codes"]

    t1_restored = client.post(
        "/api/v1/documents",
        headers=_headers(t1_user),
        data={"document_type": "ID_PROOF", "title": "Restored Upload"},
        files={"file": ("id2.pdf", io.BytesIO(b"%PDF-1.4\n%test\n"), "application/pdf")},
    )
    assert t1_restored.status_code == 201, t1_restored.text


# ---------------------------------------------------------------------------
# Scenarios 12, 13, 14, 15, 20: Property Manager Delegated Control & Boundaries
# ---------------------------------------------------------------------------


def test_property_manager_delegated_tenant_permissions_and_escalation_blocks(
    client: TestClient,
    db: Session,
    owner_with_property: tuple[User, Property],
    other_owner_property: Property,
) -> None:
    owner, prop = owner_with_property
    other_prop = other_owner_property
    other_owner = db.get(User, other_prop.owner_id)
    assert other_owner is not None

    mgr1 = _create_user_with_role(
        db,
        "autoqa_2026_pm1@example.com",
        "Property Manager 1",
        RoleName.PROPERTY_MANAGER.value,
        property_to_manage=prop,
    )
    mgr2 = _create_user_with_role(
        db,
        "autoqa_2026_pm2@example.com",
        "Property Manager 2",
        RoleName.PROPERTY_MANAGER.value,
        property_to_manage=prop,
    )
    managed_tenant = _create_user_with_role(
        db, "autoqa_2026_mt1@example.com", "Managed Tenant 1", RoleName.TENANT.value
    )
    _create_tenancy_and_charge(db, owner, prop, managed_tenant.email, managed_tenant.full_name)

    unmanaged_tenant = _create_user_with_role(
        db, "autoqa_2026_ut1@example.com", "Unmanaged Tenant 1", RoleName.TENANT.value
    )
    _create_tenancy_and_charge(
        db, other_owner, other_prop, unmanaged_tenant.email, unmanaged_tenant.full_name
    )

    mgr1_headers = _headers(mgr1)
    owner_headers = _headers(owner)

    # Scenario 12: Manager lists tenants in assigned property & toggles delegated maintenance.create
    list_resp = client.get("/api/v1/rbac/manager/tenants", headers=mgr1_headers)
    assert list_resp.status_code == 200
    tenant_ids = {t["user_id"] for t in list_resp.json()}
    assert str(managed_tenant.id) in tenant_ids
    assert str(unmanaged_tenant.id) not in tenant_ids

    # Manager denies maintenance.create for managed_tenant
    deny_resp = client.put(
        f"/api/v1/rbac/manager/tenants/{managed_tenant.id}/access",
        headers=mgr1_headers,
        json={
            "overrides": [
                {
                    "permission_code": "maintenance.create",
                    "effect": "DENY",
                    "reason": "Pause duplicate ticket submissions",
                }
            ],
            "reason": "Delegated tenant update",
        },
    )
    assert deny_resp.status_code == 200, deny_resp.text
    assert "maintenance.create" not in deny_resp.json()["effective_permission_codes"]

    # Managed tenant is now blocked from creating maintenance tickets (403)
    blocked_ticket = client.post(
        "/api/v1/maintenance",
        headers=_headers(managed_tenant),
        json={
            "property_id": str(prop.id),
            "title": "Blocked maintenance ticket",
            "description": "Should be denied by manager override",
            "category": "PLUMBING",
            "priority": "MEDIUM",
        },
    )
    assert blocked_ticket.status_code == 403

    # Scenario 13: Manager attempts to grant protected permission (payments.create / roles.manage)
    esc_resp = client.put(
        f"/api/v1/rbac/manager/tenants/{managed_tenant.id}/access",
        headers=mgr1_headers,
        json={
            "overrides": [
                {
                    "permission_code": "payments.create",
                    "effect": "ALLOW",
                    "reason": "Attempted escalation",
                }
            ],
        },
    )
    assert esc_resp.status_code == 403

    # Scenario 14: Manager attempts to modify another Property Manager's permissions -> 403
    mgr_edit_mgr = client.put(
        f"/api/v1/rbac/manager/tenants/{mgr2.id}/access",
        headers=mgr1_headers,
        json={"overrides": [{"permission_code": "maintenance.create", "effect": "DENY"}]},
    )
    assert mgr_edit_mgr.status_code == 403

    # Manager also cannot access Owner-only /rbac/roles write or /rbac/users/{id}/roles
    assert (
        client.post(
            "/api/v1/rbac/roles",
            headers=mgr1_headers,
            json={"display_name": "Rogue Role", "permission_codes": ["payments.create"]},
        ).status_code
        == 403
    )

    # Scenario 15: Manager attempts to modify tenant in an UNASSIGNED property -> 403
    unmanaged_resp = client.put(
        f"/api/v1/rbac/manager/tenants/{unmanaged_tenant.id}/access",
        headers=mgr1_headers,
        json={"overrides": [{"permission_code": "maintenance.create", "effect": "DENY"}]},
    )
    assert unmanaged_resp.status_code == 403

    # Scenario 20: Audit log records both delegated update AND blocked escalation attempts
    audit_resp = client.get("/api/v1/rbac/audit-logs?limit=50", headers=owner_headers)
    assert audit_resp.status_code == 200
    actions = [log["action"] for log in audit_resp.json()["data"]]
    assert "USER_OVERRIDE_SET" in actions
    assert "UNAUTHORIZED_ESCALATION_ATTEMPT" in actions

    # Owner can revoke delegation of maintenance.create -> Manager now blocked from toggling it!
    pol_resp = client.put(
        "/api/v1/rbac/delegation-policy",
        headers=owner_headers,
        json={
            "items": [{"permission_code": "maintenance.create", "can_manager_manage": False}],
            "reason": "Lock maintenance delegation",
        },
    )
    assert pol_resp.status_code == 200
    post_lock_resp = client.put(
        f"/api/v1/rbac/manager/tenants/{managed_tenant.id}/access",
        headers=mgr1_headers,
        json={"overrides": [{"permission_code": "maintenance.create", "effect": "ALLOW"}]},
    )
    assert post_lock_resp.status_code == 403


# ---------------------------------------------------------------------------
# Scenarios 16, 17: Tenant RBAC Denial & No Self-Escalation
# ---------------------------------------------------------------------------


def test_tenant_blocked_from_all_rbac_admin_endpoints_and_self_escalation(
    client: TestClient,
    db: Session,
    owner_with_property: tuple[User, Property],
) -> None:
    owner, prop = owner_with_property
    tenant_user = _create_user_with_role(
        db, "autoqa_2026_sec_t@example.com", "Security Tenant", RoleName.TENANT.value
    )
    t_headers = _headers(tenant_user)

    # Tenant can inspect ONLY their own effective permissions
    me_resp = client.get("/api/v1/rbac/me/permissions", headers=t_headers)
    assert me_resp.status_code == 200
    assert "payments.create" not in me_resp.json()["effective_permissions"]

    # Blocked from roles, permissions catalogue, delegation policy, manager endpoints, audit logs
    assert client.get("/api/v1/rbac/roles", headers=t_headers).status_code == 403
    assert client.get("/api/v1/rbac/permissions", headers=t_headers).status_code == 403
    assert client.get("/api/v1/rbac/delegation-policy", headers=t_headers).status_code == 403
    assert client.get("/api/v1/rbac/manager/tenants", headers=t_headers).status_code == 403
    assert client.get("/api/v1/rbac/audit-logs", headers=t_headers).status_code == 403

    # Cannot self-assign owner role or grant self override
    owner_role = db.scalar(select(Role).where(Role.name == RoleName.PROPERTY_OWNER.value))
    assert owner_role is not None
    assert (
        client.put(
            f"/api/v1/rbac/users/{tenant_user.id}/roles",
            headers=t_headers,
            json={"role_ids": [str(owner_role.id)]},
        ).status_code
        == 403
    )
    assert (
        client.put(
            f"/api/v1/rbac/users/{tenant_user.id}/overrides",
            headers=t_headers,
            json={"permission_code": "payments.create", "effect": "ALLOW"},
        ).status_code
        == 403
    )


# ---------------------------------------------------------------------------
# Scenarios 18, 19: Role Deactivation, Deletion Guard & Superadmin Protection
# ---------------------------------------------------------------------------


def test_role_deactivation_deletion_guard_and_superadmin_protection(
    client: TestClient,
    db: Session,
    owner_with_property: tuple[User, Property],
) -> None:
    owner, prop = owner_with_property
    # Give owner superadmin role so we can verify Scenario 19 too
    admin_role = db.scalar(select(Role).where(Role.name == RoleName.ADMIN.value))
    assert admin_role is not None
    owner.roles.append(admin_role)
    db.commit()
    db.refresh(owner)

    owner_headers = _headers(owner)
    _, tenancy, charge = _create_tenancy_and_charge(
        db, owner, prop, "autoqa_2026_deact_t@example.com", "Deact Tenant"
    )

    # Create custom role and assign to a user
    role_resp = client.post(
        "/api/v1/rbac/roles",
        headers=owner_headers,
        json={
            "display_name": "Temporary Collector",
            "category": "CUSTOM",
            "permission_codes": ["payments.create", "payments.view"],
        },
    )
    assert role_resp.status_code == 201
    custom_role_id = role_resp.json()["id"]

    collector = _create_user_with_role(
        db,
        "autoqa_2026_collector@example.com",
        "Temp Collector",
        RoleName.TENANT.value,
        property_to_manage=prop,
    )
    client.put(
        f"/api/v1/rbac/users/{collector.id}/roles",
        headers=owner_headers,
        json={"role_ids": [custom_role_id]},
    )

    # Scenario 18a: Deleting role with assigned user MUST return 409 Conflict
    del_blocked = client.delete(f"/api/v1/rbac/roles/{custom_role_id}", headers=owner_headers)
    assert del_blocked.status_code == 409

    # Scenario 18b: Deactivating custom role IMMEDIATELY revokes its permissions
    deact_resp = client.patch(
        f"/api/v1/rbac/roles/{custom_role_id}",
        headers=owner_headers,
        json={"is_active": False, "reason": "Deactivate temporary collector role"},
    )
    assert deact_resp.status_code == 200
    assert deact_resp.json()["is_active"] is False

    blocked_pay = client.post(
        "/api/v1/payments",
        headers=_headers(collector),
        json={
            "tenancy_id": str(tenancy.id),
            "rent_charge_id": str(charge.id),
            "amount": "200.00",
            "payment_date": date.today().isoformat(),
            "payment_method": "CASH",
        },
    )
    assert blocked_pay.status_code == 403

    # Scenario 19: Protected Superadmin role cannot be modified, deactivated, deleted, or stripped
    assert (
        client.put(
            f"/api/v1/rbac/roles/{admin_role.id}/permissions",
            headers=owner_headers,
            json={"permission_codes": ["dashboard.view"]},
        ).status_code
        == 403
    )
    assert (
        client.delete(f"/api/v1/rbac/roles/{admin_role.id}", headers=owner_headers).status_code
        == 403
    )

    # Cannot strip Superadmin from the final active Superadmin account
    owner_only_role = db.scalar(select(Role).where(Role.name == RoleName.PROPERTY_OWNER.value))
    assert owner_only_role is not None
    strip_resp = client.put(
        f"/api/v1/rbac/users/{owner.id}/roles",
        headers=owner_headers,
        json={"role_ids": [str(owner_only_role.id)]},
    )
    assert strip_resp.status_code == 403
