"""Integration and unit tests for Tenant & Tenancy management (Phase 4)."""

from __future__ import annotations

from datetime import date

from app.core.tokens import create_access_token
from app.models import Property, User
from app.schemas.property import BedCreate, RoomCreate
from app.schemas.tenant import TenancyCreate, TenantCreate
from app.services import hierarchy_service, tenant_service
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def auth_headers(user: User) -> dict[str, str]:
    token = create_access_token(str(user.id))
    return {"Authorization": f"Bearer {token}"}


class TestTenantAPI:
    def test_tenant_crud_workflow(
        self, client: TestClient, owner_user: User
    ) -> None:
        headers = auth_headers(owner_user)

        # 1. Create Tenant
        payload = {
            "first_name": "Alice",
            "last_name": "Smith",
            "email": "alice.smith@example.com",
            "phone": "+91-9876543210",
            "date_of_birth": "1998-05-15",
            "emergency_contact_name": "Bob Smith",
            "emergency_contact_phone": "+91-9876543211",
        }
        create_res = client.post("/api/v1/tenants", json=payload, headers=headers)
        assert create_res.status_code == 201
        data = create_res.json()
        assert data["first_name"] == "Alice"
        assert data["full_name"] == "Alice Smith"
        t_id = data["id"]

        # 2. Duplicate email conflicts
        dup_res = client.post("/api/v1/tenants", json=payload, headers=headers)
        assert dup_res.status_code == 409

        # 3. List tenants
        list_res = client.get("/api/v1/tenants?search=Alice", headers=headers)
        assert list_res.status_code == 200
        assert len(list_res.json()["data"]) == 1

        # 4. Get tenant details
        get_res = client.get(f"/api/v1/tenants/{t_id}", headers=headers)
        assert get_res.status_code == 200
        assert get_res.json()["email"] == "alice.smith@example.com"

        # 5. Update tenant
        update_res = client.patch(
            f"/api/v1/tenants/{t_id}",
            json={"phone": "+91-9999988888"},
            headers=headers,
        )
        assert update_res.status_code == 200
        assert update_res.json()["phone"] == "+91-9999988888"

        # 6. Archive tenant
        archive_res = client.post(f"/api/v1/tenants/{t_id}/archive", headers=headers)
        assert archive_res.status_code == 200
        assert archive_res.json()["status"] == "ARCHIVED"

        # 7. Delete tenant
        del_res = client.delete(f"/api/v1/tenants/{t_id}", headers=headers)
        assert del_res.status_code == 200


class TestTenancyAndOccupancyAPI:
    def test_tenancy_creation_and_sequential_occupancy(
        self,
        client: TestClient,
        owner_user: User,
        owner_with_property: tuple[User, Property],
        db: Session,
    ) -> None:
        _, prop = owner_with_property
        headers = auth_headers(owner_user)

        # Create room & bed
        room = hierarchy_service.create_room(
            db, owner_user, prop.id, RoomCreate(number="101", capacity=1)
        )
        bed = hierarchy_service.create_bed(
            db, owner_user, room.id, BedCreate(number="B1")
        )

        # Create tenant A & B
        t_a = tenant_service.create_tenant(
            db, owner_user, TenantCreate(first_name="A", last_name="User", email="a@example.com")
        )
        t_b = tenant_service.create_tenant(
            db, owner_user, TenantCreate(first_name="B", last_name="User", email="b@example.com")
        )

        # Tenancy A: Jan 1 to Jun 30
        payload_a = {
            "tenant_id": str(t_a.id),
            "property_id": str(prop.id),
            "room_id": str(room.id),
            "bed_id": str(bed.id),
            "start_date": "2026-01-01",
            "end_date": "2026-06-30",
            "monthly_rent": "8000.00",
            "security_deposit": "16000.00",
        }
        res_a = client.post("/api/v1/tenancies", json=payload_a, headers=headers)
        assert res_a.status_code == 201

        # Overlapping Tenancy B (May 1 to Aug 1) -> 409 Conflict
        payload_b_overlap = {
            "tenant_id": str(t_b.id),
            "property_id": str(prop.id),
            "room_id": str(room.id),
            "bed_id": str(bed.id),
            "start_date": "2026-05-01",
            "end_date": "2026-08-01",
        }
        res_overlap = client.post("/api/v1/tenancies", json=payload_b_overlap, headers=headers)
        assert res_overlap.status_code == 409

        # Sequential Tenancy B (Jul 1 to Dec 31) -> Allowed 201
        payload_b_valid = {
            "tenant_id": str(t_b.id),
            "property_id": str(prop.id),
            "room_id": str(room.id),
            "bed_id": str(bed.id),
            "start_date": "2026-07-01",
            "end_date": "2026-12-31",
        }
        res_valid = client.post("/api/v1/tenancies", json=payload_b_valid, headers=headers)
        assert res_valid.status_code == 201

    def test_tenancy_end_cancel_and_history(
        self,
        client: TestClient,
        owner_user: User,
        owner_with_property: tuple[User, Property],
        db: Session,
    ) -> None:
        _, prop = owner_with_property
        headers = auth_headers(owner_user)

        room = hierarchy_service.create_room(
            db, owner_user, prop.id, RoomCreate(number="102", capacity=1)
        )
        tenant = tenant_service.create_tenant(
            db, owner_user, TenantCreate(first_name="Carl", last_name="M", email="carl@example.com")
        )

        # Create active tenancy
        tenancy_res = client.post(
            "/api/v1/tenancies",
            json={
                "tenant_id": str(tenant.id),
                "property_id": str(prop.id),
                "room_id": str(room.id),
                "start_date": "2026-01-01",
            },
            headers=headers,
        )
        t_id = tenancy_res.json()["id"]

        # End tenancy
        end_res = client.post(
            f"/api/v1/tenancies/{t_id}/end",
            json={"end_date": "2026-03-31"},
            headers=headers,
        )
        assert end_res.status_code == 200
        assert end_res.json()["status"] == "ENDED"

        # Check tenant tenancy history preserves record
        history_res = client.get(f"/api/v1/tenants/{tenant.id}/tenancies", headers=headers)
        assert history_res.status_code == 200
        history = history_res.json()
        assert len(history) == 1
        assert history[0]["status"] == "ENDED"

    def test_tenancy_transfer_workflow(
        self,
        client: TestClient,
        owner_user: User,
        owner_with_property: tuple[User, Property],
        db: Session,
    ) -> None:
        _, prop = owner_with_property
        headers = auth_headers(owner_user)

        r1 = hierarchy_service.create_room(
            db, owner_user, prop.id, RoomCreate(number="201", capacity=1)
        )
        r2 = hierarchy_service.create_room(
            db, owner_user, prop.id, RoomCreate(number="202", capacity=1)
        )
        tenant = tenant_service.create_tenant(
            db, owner_user, TenantCreate(first_name="Dave", last_name="K", email="dave@example.com")
        )

        # Start active tenancy in Room 201
        start_t = client.post(
            "/api/v1/tenancies",
            json={
                "tenant_id": str(tenant.id),
                "property_id": str(prop.id),
                "room_id": str(r1.id),
                "start_date": "2026-01-01",
            },
            headers=headers,
        )
        old_t_id = start_t.json()["id"]

        # Transfer tenant to Room 202 on 2026-04-01
        transfer_res = client.post(
            f"/api/v1/tenancies/{old_t_id}/transfer",
            json={
                "new_property_id": str(prop.id),
                "new_room_id": str(r2.id),
                "transfer_date": "2026-04-01",
            },
            headers=headers,
        )
        assert transfer_res.status_code == 200
        new_tenancy = transfer_res.json()
        assert new_tenancy["room_id"] == str(r2.id)
        assert new_tenancy["status"] == "ACTIVE"

        # Verify old tenancy was marked ENDED
        old_check = client.get(f"/api/v1/tenancies/{old_t_id}", headers=headers)
        assert old_check.json()["status"] == "ENDED"


class TestTenantSecurityAndAuthorization:
    def test_cross_owner_tenant_access_blocked_with_404(
        self,
        client: TestClient,
        other_owner_user: User,
        owner_user: User,
        db: Session,
    ) -> None:
        t = tenant_service.create_tenant(
            db,
            owner_user,
            TenantCreate(first_name="Priv", last_name="ate", email="priv@example.com"),
        )

        other_headers = auth_headers(other_owner_user)

        # Other owner accessing tenant profile -> 404 (IDOR protection)
        res = client.get(f"/api/v1/tenants/{t.id}", headers=other_headers)
        assert res.status_code == 404

    def test_tenant_role_access_rejected_with_403(
        self, client: TestClient, fresh_user: User
    ) -> None:
        headers = auth_headers(fresh_user)
        res = client.get("/api/v1/tenants", headers=headers)
        assert res.status_code == 403

    def test_property_manager_can_access_managed_property_tenants(
        self,
        client: TestClient,
        owner_user: User,
        manager_with_property: tuple[User, Property],
        db: Session,
    ) -> None:
        manager_user, prop = manager_with_property

        # Create tenant and tenancy under owner
        t = tenant_service.create_tenant(
            db,
            owner_user,
            TenantCreate(first_name="Leased", last_name="Tenant", email="leased@example.com"),
        )
        tenant_service.create_tenancy(
            db,
            owner_user,
            TenancyCreate(
                tenant_id=t.id,
                property_id=prop.id,
                start_date=date.today(),
                monthly_rent=15000,
            ),
        )

        manager_headers = auth_headers(manager_user)

        # Manager can list tenancies for managed property
        res = client.get("/api/v1/tenancies", headers=manager_headers)
        assert res.status_code == 200
        data = res.json()["data"]
        assert len(data) >= 1
        assert any(item["tenant_id"] == str(t.id) for item in data)

        # Manager can list tenants associated with managed property
        res_t = client.get("/api/v1/tenants", headers=manager_headers)
        assert res_t.status_code == 200
        t_data = res_t.json()["data"]
        assert any(item["id"] == str(t.id) for item in t_data)

        # Manager can view tenant profile
        res_detail = client.get(f"/api/v1/tenants/{t.id}", headers=manager_headers)
        assert res_detail.status_code == 200
        assert res_detail.json()["first_name"] == "Leased"
