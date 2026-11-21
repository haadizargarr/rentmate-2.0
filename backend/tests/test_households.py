"""Phase 6 Comprehensive Tests: Households, Memberships, Roles, Hierarchy, Lifecycle & Security."""

from __future__ import annotations

from datetime import date

import pytest
from app.core.tokens import create_access_token
from app.models import Property, Room, Tenancy, Tenant, Unit, User
from app.models.enums import HouseholdMemberRole, HouseholdMembershipStatus, HouseholdStatus
from app.schemas.property import PropertyCreate, RoomCreate, UnitCreate
from app.schemas.tenant import TenancyCreate, TenantCreate
from app.services import hierarchy_service, property_service, tenant_service
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def auth_headers(user: User) -> dict[str, str]:
    token = create_access_token(str(user.id))
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def setup_household_data(
    db: Session, owner_with_property: tuple[User, Property]
) -> tuple[User, Property, Unit, Room, Tenant, Tenant, Tenancy]:
    owner, prop = owner_with_property

    # Create unit & room
    unit = hierarchy_service.create_unit(
        db, owner, prop.id, UnitCreate(number="101", floor="1")
    )
    room = hierarchy_service.create_room(
        db,
        owner,
        prop.id,
        RoomCreate(
            number="101A",
            room_type="DOUBLE",
            capacity=2,
            monthly_rent=15000,
        ),
        unit_id=unit.id,
    )

    # Create 2 tenants
    t1 = tenant_service.create_tenant(
        db,
        owner,
        TenantCreate(
            first_name="Alice",
            last_name="Smith",
            email="alice.smith@example.com",
            phone="+91-9111111111",
        ),
    )

    t2 = tenant_service.create_tenant(
        db,
        owner,
        TenantCreate(
            first_name="Bob",
            last_name="Jones",
            email="bob.jones@example.com",
            phone="+91-9222222222",
        ),
    )

    # Tenancy for Alice
    tenancy1 = tenant_service.create_tenancy(
        db,
        owner,
        TenancyCreate(
            tenant_id=t1.id,
            property_id=prop.id,
            unit_id=unit.id,
            room_id=room.id,
            start_date=date(2027, 1, 1),
            monthly_rent=15000,
        ),
    )

    return owner, prop, unit, room, t1, t2, tenancy1


# =============================================================================
# 1. Household Lifecycle & Location Hierarchy Tests
# =============================================================================

class TestHouseholdLifecycle:
    """Test household creation, update, retrieval, pagination, and archiving."""

    def test_create_and_get_household(
        self,
        client: TestClient,
        setup_household_data: tuple,
    ) -> None:
        owner, prop, unit, room, _, _, _ = setup_household_data
        headers = auth_headers(owner)

        payload = {
            "name": "Sunrise Shared Household",
            "description": "Roommates sharing Unit 101",
            "property_id": str(prop.id),
            "unit_id": str(unit.id),
            "room_id": str(room.id),
        }

        res = client.post("/api/v1/households", json=payload, headers=headers)
        assert res.status_code == 201
        data = res.json()
        assert data["name"] == "Sunrise Shared Household"
        assert data["property_id"] == str(prop.id)
        assert data["unit_id"] == str(unit.id)
        assert data["status"] == HouseholdStatus.ACTIVE
        assert data["active_member_count"] == 0

        household_id = data["id"]
        res_get = client.get(f"/api/v1/households/{household_id}", headers=headers)
        assert res_get.status_code == 200
        assert res_get.json()["id"] == household_id

    def test_update_household_details(
        self,
        client: TestClient,
        setup_household_data: tuple,
    ) -> None:
        owner, prop, _, _, _, _, _ = setup_household_data
        headers = auth_headers(owner)

        res_c = client.post(
            "/api/v1/households",
            json={"name": "Old Household Name", "property_id": str(prop.id)},
            headers=headers,
        )
        h_id = res_c.json()["id"]

        res_patch = client.patch(
            f"/api/v1/households/{h_id}",
            json={"name": "New Household Name", "description": "Updated description"},
            headers=headers,
        )
        assert res_patch.status_code == 200
        assert res_patch.json()["name"] == "New Household Name"
        assert res_patch.json()["description"] == "Updated description"

    def test_list_households_with_filters(
        self,
        client: TestClient,
        setup_household_data: tuple,
    ) -> None:
        owner, prop, _, _, _, _, _ = setup_household_data
        headers = auth_headers(owner)

        client.post(
            "/api/v1/households",
            json={"name": "Alpha House", "property_id": str(prop.id)},
            headers=headers,
        )
        client.post(
            "/api/v1/households",
            json={"name": "Beta Flat", "property_id": str(prop.id)},
            headers=headers,
        )

        res_list = client.get(
            "/api/v1/households",
            params={"property_id": str(prop.id), "search": "Alpha"},
            headers=headers,
        )
        assert res_list.status_code == 200
        data = res_list.json()
        assert data["total"] == 1
        assert data["items"][0]["name"] == "Alpha House"

    def test_invalid_location_hierarchy_rejection(
        self,
        client: TestClient,
        setup_household_data: tuple,
    ) -> None:
        owner, prop, _, _, _, _, _ = setup_household_data
        headers = auth_headers(owner)

        fake_unit_id = "00000000-0000-0000-0000-000000000099"
        res = client.post(
            "/api/v1/households",
            json={
                "name": "Invalid Location Household",
                "property_id": str(prop.id),
                "unit_id": fake_unit_id,
            },
            headers=headers,
        )
        assert res.status_code == 404
        assert "Unit does not exist" in res.json()["error"]["message"]


# =============================================================================
# 2. Household Membership & Role Validation Tests
# =============================================================================

class TestHouseholdMembershipRules:
    """Test member addition, active membership uniqueness, primary role, and archiving."""

    def test_add_and_list_household_members(
        self,
        client: TestClient,
        setup_household_data: tuple,
    ) -> None:
        owner, prop, unit, room, t1, t2, tenancy1 = setup_household_data
        headers = auth_headers(owner)

        # 1. Create Household
        res_h = client.post(
            "/api/v1/households",
            json={"name": "Unit 101 Roommates", "property_id": str(prop.id)},
            headers=headers,
        )
        h_id = res_h.json()["id"]

        # 2. Add t1 as PRIMARY member with tenancy
        res_m1 = client.post(
            f"/api/v1/households/{h_id}/members",
            json={
                "tenant_id": str(t1.id),
                "tenancy_id": str(tenancy1.id),
                "role": HouseholdMemberRole.PRIMARY,
                "notes": "Primary contact for household",
            },
            headers=headers,
        )
        assert res_m1.status_code == 201
        m1_data = res_m1.json()
        assert m1_data["tenant_id"] == str(t1.id)
        assert m1_data["role"] == HouseholdMemberRole.PRIMARY
        assert m1_data["status"] == HouseholdMembershipStatus.ACTIVE

        # 3. Add t2 as MEMBER
        res_m2 = client.post(
            f"/api/v1/households/{h_id}/members",
            json={
                "tenant_id": str(t2.id),
                "role": HouseholdMemberRole.MEMBER,
            },
            headers=headers,
        )
        assert res_m2.status_code == 201
        assert res_m2.json()["role"] == HouseholdMemberRole.MEMBER

        # 4. Verify detail & count
        res_detail = client.get(f"/api/v1/households/{h_id}", headers=headers)
        assert res_detail.status_code == 200
        detail_data = res_detail.json()
        assert detail_data["active_member_count"] == 2
        assert detail_data["primary_member"]["tenant_id"] == str(t1.id)
        assert len(detail_data["members"]) == 2

    def test_tenant_active_membership_uniqueness_rejection(
        self,
        client: TestClient,
        setup_household_data: tuple,
    ) -> None:
        owner, prop, _, _, t1, _, _ = setup_household_data
        headers = auth_headers(owner)

        # Create 2 households
        h1_id = client.post(
            "/api/v1/households",
            json={"name": "Household One", "property_id": str(prop.id)},
            headers=headers,
        ).json()["id"]

        h2_id = client.post(
            "/api/v1/households",
            json={"name": "Household Two", "property_id": str(prop.id)},
            headers=headers,
        ).json()["id"]

        # Add t1 to Household One (ACTIVE)
        res_m1 = client.post(
            f"/api/v1/households/{h1_id}/members",
            json={"tenant_id": str(t1.id), "role": HouseholdMemberRole.MEMBER},
            headers=headers,
        )
        assert res_m1.status_code == 201

        # Attempt to add t1 to Household Two (Must fail)
        res_m2 = client.post(
            f"/api/v1/households/{h2_id}/members",
            json={"tenant_id": str(t1.id), "role": HouseholdMemberRole.MEMBER},
            headers=headers,
        )
        assert res_m2.status_code == 409
        assert "already an active member of another household" in res_m2.json()["error"]["message"]

    def test_rejoin_new_household_after_ending_previous_membership(
        self,
        client: TestClient,
        setup_household_data: tuple,
    ) -> None:
        owner, prop, _, _, t1, _, _ = setup_household_data
        headers = auth_headers(owner)

        h1_id = client.post(
            "/api/v1/households",
            json={"name": "Old Flat", "property_id": str(prop.id)},
            headers=headers,
        ).json()["id"]

        h2_id = client.post(
            "/api/v1/households",
            json={"name": "New Flat", "property_id": str(prop.id)},
            headers=headers,
        ).json()["id"]

        # 1. Join Old Flat
        m1_id = client.post(
            f"/api/v1/households/{h1_id}/members",
            json={"tenant_id": str(t1.id)},
            headers=headers,
        ).json()["id"]

        # 2. End membership in Old Flat
        res_end = client.post(
            f"/api/v1/households/{h1_id}/members/{m1_id}/end",
            headers=headers,
        )
        assert res_end.status_code == 200
        assert res_end.json()["status"] == HouseholdMembershipStatus.ENDED
        assert res_end.json()["left_at"] is not None

        # 3. Join New Flat (Must succeed)
        res_join2 = client.post(
            f"/api/v1/households/{h2_id}/members",
            json={"tenant_id": str(t1.id)},
            headers=headers,
        )
        assert res_join2.status_code == 201
        assert res_join2.json()["status"] == HouseholdMembershipStatus.ACTIVE

    def test_primary_member_transfer_demotes_existing_primary(
        self,
        client: TestClient,
        setup_household_data: tuple,
    ) -> None:
        owner, prop, _, _, t1, t2, _ = setup_household_data
        headers = auth_headers(owner)

        h_id = client.post(
            "/api/v1/households",
            json={"name": "Primary Transfer Test", "property_id": str(prop.id)},
            headers=headers,
        ).json()["id"]

        # Add t1 as PRIMARY
        client.post(
            f"/api/v1/households/{h_id}/members",
            json={"tenant_id": str(t1.id), "role": HouseholdMemberRole.PRIMARY},
            headers=headers,
        )

        # Add t2 as PRIMARY -> should automatically demote t1 to MEMBER
        client.post(
            f"/api/v1/households/{h_id}/members",
            json={"tenant_id": str(t2.id), "role": HouseholdMemberRole.PRIMARY},
            headers=headers,
        )

        detail = client.get(f"/api/v1/households/{h_id}", headers=headers).json()
        assert detail["primary_member"]["tenant_id"] == str(t2.id)

        # Verify t1 is now MEMBER
        t1_member = next(m for m in detail["members"] if m["tenant_id"] == str(t1.id))
        assert t1_member["role"] == HouseholdMemberRole.MEMBER

    def test_archive_household_ends_all_active_memberships(
        self,
        client: TestClient,
        setup_household_data: tuple,
    ) -> None:
        owner, prop, _, _, t1, t2, _ = setup_household_data
        headers = auth_headers(owner)

        h_id = client.post(
            "/api/v1/households",
            json={"name": "Archive Test Flat", "property_id": str(prop.id)},
            headers=headers,
        ).json()["id"]

        client.post(
            f"/api/v1/households/{h_id}/members",
            json={"tenant_id": str(t1.id)},
            headers=headers,
        )

        # Archive household
        res_arch = client.post(f"/api/v1/households/{h_id}/archive", headers=headers)
        assert res_arch.status_code == 200
        assert res_arch.json()["status"] == HouseholdStatus.ARCHIVED

        # Check detail: all memberships should be ENDED and active count 0
        detail = client.get(f"/api/v1/households/{h_id}", headers=headers).json()
        assert detail["active_member_count"] == 0
        for m in detail["members"]:
            assert m["status"] == HouseholdMembershipStatus.ENDED

        # Attempt to add member to archived household must fail
        res_fail = client.post(
            f"/api/v1/households/{h_id}/members",
            json={"tenant_id": str(t2.id)},
            headers=headers,
        )
        assert res_fail.status_code == 409
        assert "Cannot add members to an archived household" in res_fail.json()["error"]["message"]


# =============================================================================
# 3. Security, Authorization & Tenant Access Tests
# =============================================================================

class TestHouseholdSecurityAndRBAC:
    """Test RBAC access boundaries, IDOR prevention, and tenant self-service view."""

    def test_tenant_can_view_own_household(
        self,
        db: Session,
        client: TestClient,
        setup_household_data: tuple,
        fresh_user: User,
    ) -> None:
        owner, prop, _, _, t1, _, _ = setup_household_data
        owner_headers = auth_headers(owner)

        # Associate fresh_user email with tenant t1
        t1.email = fresh_user.email
        db.commit()

        h_id = client.post(
            "/api/v1/households",
            json={"name": "Tenant Flat", "property_id": str(prop.id)},
            headers=owner_headers,
        ).json()["id"]

        client.post(
            f"/api/v1/households/{h_id}/members",
            json={"tenant_id": str(t1.id)},
            headers=owner_headers,
        )

        tenant_headers = auth_headers(fresh_user)

        # 1. GET /api/v1/households/my
        res_my = client.get("/api/v1/households/my", headers=tenant_headers)
        assert res_my.status_code == 200
        assert res_my.json()["id"] == h_id

        # 2. GET /api/v1/households/{h_id}
        res_detail = client.get(f"/api/v1/households/{h_id}", headers=tenant_headers)
        assert res_detail.status_code == 200
        assert res_detail.json()["id"] == h_id

    def test_tenant_cannot_create_or_modify_household(
        self,
        client: TestClient,
        setup_household_data: tuple,
        fresh_user: User,
    ) -> None:
        _, prop, _, _, _, _, _ = setup_household_data
        tenant_headers = auth_headers(fresh_user)

        res_c = client.post(
            "/api/v1/households",
            json={"name": "Unauthorized Household", "property_id": str(prop.id)},
            headers=tenant_headers,
        )
        assert res_c.status_code in (403, 404)

    def test_cross_owner_idor_access_denied(
        self,
        client: TestClient,
        setup_household_data: tuple,
        other_owner_user: User,
    ) -> None:
        owner, prop, _, _, _, _, _ = setup_household_data
        owner_headers = auth_headers(owner)

        h_id = client.post(
            "/api/v1/households",
            json={"name": "Secret Household", "property_id": str(prop.id)},
            headers=owner_headers,
        ).json()["id"]

        other_headers = auth_headers(other_owner_user)

        # Attempt to get household of another owner
        res_get = client.get(f"/api/v1/households/{h_id}", headers=other_headers)
        assert res_get.status_code == 404

        # Attempt to archive household of another owner
        res_arch = client.post(f"/api/v1/households/{h_id}/archive", headers=other_headers)
        assert res_arch.status_code == 404

    def test_unauthenticated_request_rejected(self, client: TestClient) -> None:
        res = client.get("/api/v1/households")
        assert res.status_code == 401


# =============================================================================
# 4. Additional Household Service & Endpoint Edge Case Tests
# =============================================================================

class TestHouseholdEdgeCases:
    """Test membership updates, tenancy validation, and tenant listing queries."""

    def test_membership_get_and_update_endpoints(
        self,
        client: TestClient,
        setup_household_data: tuple,
    ) -> None:
        owner, prop, _, _, t1, _, _ = setup_household_data
        headers = auth_headers(owner)

        h_id = client.post(
            "/api/v1/households",
            json={"name": "Member Update Test", "property_id": str(prop.id)},
            headers=headers,
        ).json()["id"]

        m_id = client.post(
            f"/api/v1/households/{h_id}/members",
            json={"tenant_id": str(t1.id), "notes": "Initial notes"},
            headers=headers,
        ).json()["id"]

        # 1. List members
        res_list = client.get(f"/api/v1/households/{h_id}/members", headers=headers)
        assert res_list.status_code == 200
        assert len(res_list.json()) == 1

        # 2. Get single member
        res_m = client.get(f"/api/v1/households/{h_id}/members/{m_id}", headers=headers)
        assert res_m.status_code == 200
        assert res_m.json()["notes"] == "Initial notes"

        # 3. Patch member notes & role to PRIMARY
        res_patch = client.patch(
            f"/api/v1/households/{h_id}/members/{m_id}",
            json={"role": HouseholdMemberRole.PRIMARY, "notes": "Updated primary notes"},
            headers=headers,
        )
        assert res_patch.status_code == 200
        assert res_patch.json()["role"] == HouseholdMemberRole.PRIMARY
        assert res_patch.json()["notes"] == "Updated primary notes"

    def test_modify_ended_membership_rejection(
        self,
        client: TestClient,
        setup_household_data: tuple,
    ) -> None:
        owner, prop, _, _, t1, _, _ = setup_household_data
        headers = auth_headers(owner)

        h_id = client.post(
            "/api/v1/households",
            json={"name": "Ended Member Test", "property_id": str(prop.id)},
            headers=headers,
        ).json()["id"]

        m_id = client.post(
            f"/api/v1/households/{h_id}/members",
            json={"tenant_id": str(t1.id)},
            headers=headers,
        ).json()["id"]

        # End membership
        client.post(f"/api/v1/households/{h_id}/members/{m_id}/end", headers=headers)

        # Attempt to patch ended membership
        res_patch = client.patch(
            f"/api/v1/households/{h_id}/members/{m_id}",
            json={"notes": "Should fail"},
            headers=headers,
        )
        assert res_patch.status_code == 409
        assert "Cannot modify an ended membership" in res_patch.json()["error"]["message"]

    def test_mismatched_tenancy_property_rejection(
        self,
        db: Session,
        client: TestClient,
        setup_household_data: tuple,
    ) -> None:
        owner, prop, _, _, t1, _, _ = setup_household_data
        headers = auth_headers(owner)

        # Create second property
        prop2 = property_service.create_property(
            db, owner, PropertyCreate(name="Property B", property_type="APARTMENT")
        )

        h_id = client.post(
            "/api/v1/households",
            json={"name": "Property A Household", "property_id": str(prop.id)},
            headers=headers,
        ).json()["id"]

        # Create tenancy for t1 in Property B
        tenancy_b = tenant_service.create_tenancy(
            db,
            owner,
            TenancyCreate(
                tenant_id=t1.id,
                property_id=prop2.id,
                start_date=date(2027, 1, 1),
                monthly_rent=10000,
            ),
        )

        # Try to add t1 with tenancy_b in Property A household
        res_fail = client.post(
            f"/api/v1/households/{h_id}/members",
            json={"tenant_id": str(t1.id), "tenancy_id": str(tenancy_b.id)},
            headers=headers,
        )
        msg = res_fail.json()["error"]["message"]
        assert "Tenancy property does not match household property" in msg

