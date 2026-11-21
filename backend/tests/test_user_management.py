"""Comprehensive tests for User Management, Account Invitations, RBAC & IDOR defenses."""

from __future__ import annotations

from app.models import Property, PropertyManager, Tenant, User
from app.services.auth_service import issue_token
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session


def _headers(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {issue_token(user)}"}


def test_owner_creates_manager_with_property_and_manager_can_login(
    client: TestClient,
    owner_with_property: tuple[User, Property],
) -> None:
    owner, prop = owner_with_property
    headers = _headers(owner)

    resp = client.post(
        "/api/v1/users",
        headers=headers,
        json={
            "email": "AUTOQA_2026_Mgr1@example.com",
            "full_name": "AUTOQA_2026_Manager One",
            "password": "ManagerSecure123!",
            "phone": "+91-9000000001",
            "role": "property_manager",
            "property_ids": [str(prop.id)],
        },
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["email"] == "autoqa_2026_mgr1@example.com"
    assert "password_hash" not in body
    assert "password" not in body
    assert any(r["name"] == "property_manager" for r in body["roles"])
    assert len(body["assigned_properties"]) == 1
    assert body["assigned_properties"][0]["id"] == str(prop.id)

    # Manager can log in with the created credentials
    login_resp = client.post(
        "/api/v1/auth/login",
        json={"email": "autoqa_2026_mgr1@example.com", "password": "ManagerSecure123!"},
    )
    assert login_resp.status_code == 200
    mgr_token = login_resp.json()["access_token"]

    # Manager can access the assigned property
    prop_resp = client.get(
        f"/api/v1/properties/{prop.id}",
        headers={"Authorization": f"Bearer {mgr_token}"},
    )
    assert prop_resp.status_code == 200


def test_owner_creates_tenant_directly_and_auto_links_tenant_profile(
    client: TestClient,
    db: Session,
    owner_with_property: tuple[User, Property],
) -> None:
    owner, prop = owner_with_property
    headers = _headers(owner)

    resp = client.post(
        "/api/v1/users",
        headers=headers,
        json={
            "email": "autoqa_2026_tenant1@example.com",
            "full_name": "AUTOQA_2026_Tenant Direct",
            "password": "TenantSecure123!",
            "phone": "+91-9000000002",
            "role": "tenant",
            "property_ids": [str(prop.id)],
        },
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["tenant_profile_id"] is not None
    assert "password_hash" not in body

    tenant_row = db.scalar(select(Tenant).where(Tenant.email == "autoqa_2026_tenant1@example.com"))
    assert tenant_row is not None
    assert tenant_row.owner_id == owner.id


def test_invitation_lifecycle_validate_accept_and_single_use(
    client: TestClient,
    owner_with_property: tuple[User, Property],
) -> None:
    owner, prop = owner_with_property
    headers = _headers(owner)

    # 1. Owner invites a tenant
    inv_resp = client.post(
        "/api/v1/users/invitations",
        headers=headers,
        json={
            "email": "autoqa_2026_invited_tenant@example.com",
            "full_name": "AUTOQA_2026_Invited Tenant",
            "phone": "+91-9000000003",
            "role": "tenant",
            "property_id": str(prop.id),
        },
    )
    assert inv_resp.status_code == 201, inv_resp.text
    inv_body = inv_resp.json()
    raw_token = inv_body["invite_token"]
    assert raw_token
    assert raw_token in inv_body["invite_url"]
    assert inv_body["invitation"]["status"] == "PENDING"
    assert "token_hash" not in inv_body["invitation"]

    # 2. Public validate endpoint succeeds
    val_resp = client.get(f"/api/v1/auth/invitations/validate?token={raw_token}")
    assert val_resp.status_code == 200
    val_body = val_resp.json()
    assert val_body["valid"] is True
    assert val_body["email"] == "autoqa_2026_invited_tenant@example.com"
    assert val_body["role_name"] == "tenant"
    assert val_body["property_name"] == prop.name

    # 3. Tenant accepts invitation, completes profile & sets own password
    acc_resp = client.post(
        "/api/v1/auth/invitations/accept",
        json={
            "token": raw_token,
            "password": "MyNewPassword123!",
            "full_name": "AUTOQA_2026_Invited Tenant Updated",
            "phone": "+91-9000000099",
        },
    )
    assert acc_resp.status_code == 201, acc_resp.text
    acc_body = acc_resp.json()
    assert acc_body["access_token"]
    assert acc_body["user"]["email"] == "autoqa_2026_invited_tenant@example.com"
    assert acc_body["user"]["full_name"] == "AUTOQA_2026_Invited Tenant Updated"
    assert "password_hash" not in acc_body["user"]

    # 4. Reusing token is rejected (single-use)
    reuse_resp = client.post(
        "/api/v1/auth/invitations/accept",
        json={"token": raw_token, "password": "AnotherPassword123!"},
    )
    assert reuse_resp.status_code == 400


def test_revoked_invitation_cannot_be_accepted(
    client: TestClient,
    owner_with_property: tuple[User, Property],
) -> None:
    owner, prop = owner_with_property
    headers = _headers(owner)

    inv_resp = client.post(
        "/api/v1/users/invitations",
        headers=headers,
        json={
            "email": "autoqa_2026_revoked@example.com",
            "full_name": "AUTOQA_2026_Revoked User",
            "role": "tenant",
            "property_id": str(prop.id),
        },
    )
    assert inv_resp.status_code == 201
    inv_id = inv_resp.json()["invitation"]["id"]
    token = inv_resp.json()["invite_token"]

    del_resp = client.delete(f"/api/v1/users/invitations/{inv_id}", headers=headers)
    assert del_resp.status_code == 200
    assert del_resp.json()["status"] == "REVOKED"

    val_resp = client.get(f"/api/v1/auth/invitations/validate?token={token}")
    assert val_resp.status_code == 400


def test_manager_can_invite_tenant_for_managed_property_but_cannot_escalate_or_admin(
    client: TestClient,
    manager_with_property: tuple[User, Property],
    other_owner_property: Property,
    owner_user: User,
) -> None:
    manager, managed_prop = manager_with_property
    mgr_headers = _headers(manager)

    # Manager CAN invite a tenant for their managed property
    ok_resp = client.post(
        "/api/v1/users/invitations",
        headers=mgr_headers,
        json={
            "email": "autoqa_2026_mgr_tenant@example.com",
            "full_name": "AUTOQA_2026_Mgr Tenant",
            "role": "tenant",
            "property_id": str(managed_prop.id),
        },
    )
    assert ok_resp.status_code == 201, ok_resp.text

    # Manager CANNOT create or invite a manager, owner, or admin
    for forbidden_role in ("property_manager", "property_owner", "admin"):
        r1 = client.post(
            "/api/v1/users",
            headers=mgr_headers,
            json={
                "email": f"escalate_{forbidden_role}@example.com",
                "full_name": "Escalate Attempt",
                "password": "ValidPass123!",
                "role": forbidden_role,
            },
        )
        assert r1.status_code == 403, f"Expected 403 for creating {forbidden_role}"

        r2 = client.post(
            "/api/v1/users/invitations",
            headers=mgr_headers,
            json={
                "email": f"invite_{forbidden_role}@example.com",
                "full_name": "Escalate Invite",
                "role": forbidden_role,
            },
        )
        assert r2.status_code == 403, f"Expected 403 for inviting {forbidden_role}"

    # Manager CANNOT invite tenant for an unmanaged property (IDOR)
    idor_resp = client.post(
        "/api/v1/users/invitations",
        headers=mgr_headers,
        json={
            "email": "autoqa_2026_idor_tenant@example.com",
            "full_name": "IDOR Tenant",
            "role": "tenant",
            "property_id": str(other_owner_property.id),
        },
    )
    assert idor_resp.status_code == 403

    # Manager CANNOT edit users or assign properties
    patch_resp = client.patch(
        f"/api/v1/users/{owner_user.id}",
        headers=mgr_headers,
        json={"is_active": False},
    )
    assert patch_resp.status_code == 403

    assign_resp = client.put(
        f"/api/v1/users/{manager.id}/properties",
        headers=mgr_headers,
        json={"property_ids": [str(other_owner_property.id)]},
    )
    assert assign_resp.status_code == 403


def test_tenant_blocked_from_all_user_management_endpoints(
    client: TestClient,
    fresh_user: User,
    owner_user: User,
) -> None:
    tenant_headers = _headers(fresh_user)

    assert client.get("/api/v1/users", headers=tenant_headers).status_code == 403
    assert client.get(f"/api/v1/users/{owner_user.id}", headers=tenant_headers).status_code == 403
    assert client.get("/api/v1/users/invitations", headers=tenant_headers).status_code == 403
    assert (
        client.post(
            "/api/v1/users",
            headers=tenant_headers,
            json={
                "email": "evil@example.com",
                "full_name": "Evil",
                "password": "ValidPass123!",
                "role": "property_manager",
            },
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/users/invitations",
            headers=tenant_headers,
            json={"email": "evil2@example.com", "full_name": "Evil2", "role": "tenant"},
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/users/{owner_user.id}",
            headers=tenant_headers,
            json={"full_name": "Hacked"},
        ).status_code
        == 403
    )


def test_duplicate_email_prevented_and_owner_deactivate_and_property_reassign(
    client: TestClient,
    db: Session,
    owner_with_property: tuple[User, Property],
    other_owner_property: Property,
) -> None:
    owner, prop = owner_with_property
    headers = _headers(owner)

    # Create manager
    r1 = client.post(
        "/api/v1/users",
        headers=headers,
        json={
            "email": "autoqa_2026_dup@example.com",
            "full_name": "Dup Manager",
            "password": "ValidPass123!",
            "role": "property_manager",
        },
    )
    assert r1.status_code == 201
    mgr_id = r1.json()["id"]

    # Case-insensitive duplicate rejected with 409 Conflict
    r_dup = client.post(
        "/api/v1/users",
        headers=headers,
        json={
            "email": "AUTOQA_2026_DUP@EXAMPLE.COM",
            "full_name": "Dup Manager 2",
            "password": "ValidPass123!",
            "role": "property_manager",
        },
    )
    assert r_dup.status_code == 409

    # Owner cannot assign another owner's property (IDOR)
    r_idor = client.put(
        f"/api/v1/users/{mgr_id}/properties",
        headers=headers,
        json={"property_ids": [str(other_owner_property.id)]},
    )
    assert r_idor.status_code == 403

    # Owner CAN assign their own property
    r_assign = client.put(
        f"/api/v1/users/{mgr_id}/properties",
        headers=headers,
        json={"property_ids": [str(prop.id)]},
    )
    assert r_assign.status_code == 200
    assert len(r_assign.json()["assigned_properties"]) == 1
    assert (
        db.scalar(select(PropertyManager).where(PropertyManager.property_id == prop.id))
        is not None
    )

    # Owner cannot deactivate self
    r_self = client.patch(
        f"/api/v1/users/{owner.id}",
        headers=headers,
        json={"is_active": False},
    )
    assert r_self.status_code == 400

    # Owner CAN deactivate manager -> deactivated manager login returns 403
    r_deact = client.patch(
        f"/api/v1/users/{mgr_id}",
        headers=headers,
        json={"is_active": False, "full_name": "Dup Manager Deactivated"},
    )
    assert r_deact.status_code == 200
    assert r_deact.json()["is_active"] is False

    r_login = client.post(
        "/api/v1/auth/login",
        json={"email": "autoqa_2026_dup@example.com", "password": "ValidPass123!"},
    )
    assert r_login.status_code == 403


def test_public_registration_cannot_escalate_to_admin(client: TestClient) -> None:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": "public_escalate@example.com",
            "full_name": "Public User",
            "password": "ValidPass123!",
            "role": "admin",
            "roles": ["admin", "superadmin"],
        },
    )
    assert resp.status_code == 201
    roles = [r["name"] for r in resp.json()["user"]["roles"]]
    assert roles == ["property_owner"]
    assert "admin" not in roles
