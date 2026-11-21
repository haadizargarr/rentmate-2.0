"""Integration tests for Property hierarchy API routes (/api/v1/properties)."""

from __future__ import annotations

from app.core.tokens import create_access_token
from app.models import Property, User
from fastapi.testclient import TestClient


def auth_headers(user: User) -> dict[str, str]:
    """Generate authorization header for a given user."""
    token = create_access_token(str(user.id))
    return {"Authorization": f"Bearer {token}"}


class TestPropertyAPI:
    def test_create_property_success(
        self, client: TestClient, owner_user: User
    ) -> None:
        headers = auth_headers(owner_user)
        payload = {
            "name": "Ocean View Apartment",
            "property_type": "APARTMENT",
            "city": "Goa",
            "state": "Goa",
            "country": "India",
            "currency": "INR",
            "rent_cycle": "MONTHLY",
        }
        res = client.post("/api/v1/properties", json=payload, headers=headers)
        assert res.status_code == 201
        data = res.json()
        assert data["name"] == "Ocean View Apartment"
        assert data["owner_id"] == str(owner_user.id)
        assert data["rooms_count"] == 0
        assert data["buildings_count"] == 0

    def test_list_properties_and_filtering(
        self, client: TestClient, owner_user: User, owner_with_property: tuple[User, Property]
    ) -> None:
        headers = auth_headers(owner_user)
        res = client.get("/api/v1/properties?city=Mumbai", headers=headers)
        assert res.status_code == 200
        data = res.json()
        assert len(data["data"]) == 1
        assert data["data"][0]["name"] == "Green View PG"

    def test_get_property_detail(
        self, client: TestClient, owner_user: User, owner_with_property: tuple[User, Property]
    ) -> None:
        _, prop = owner_with_property
        headers = auth_headers(owner_user)
        res = client.get(f"/api/v1/properties/{prop.id}", headers=headers)
        assert res.status_code == 200
        assert res.json()["id"] == str(prop.id)

    def test_update_property(
        self, client: TestClient, owner_user: User, owner_with_property: tuple[User, Property]
    ) -> None:
        _, prop = owner_with_property
        headers = auth_headers(owner_user)
        res = client.patch(
            f"/api/v1/properties/{prop.id}",
            json={"name": "Updated PG Name"},
            headers=headers,
        )
        assert res.status_code == 200
        assert res.json()["name"] == "Updated PG Name"

    def test_archive_property(
        self, client: TestClient, owner_user: User, owner_with_property: tuple[User, Property]
    ) -> None:
        _, prop = owner_with_property
        headers = auth_headers(owner_user)
        res = client.post(f"/api/v1/properties/{prop.id}/archive", headers=headers)
        assert res.status_code == 200
        assert res.json()["status"] == "ARCHIVED"

    def test_delete_empty_property(
        self, client: TestClient, owner_user: User, owner_with_property: tuple[User, Property]
    ) -> None:
        _, prop = owner_with_property
        headers = auth_headers(owner_user)
        res = client.delete(f"/api/v1/properties/{prop.id}", headers=headers)
        assert res.status_code == 200
        assert res.json()["message"] == "Property deleted"

    def test_property_manager_assignment_workflow(
        self,
        client: TestClient,
        owner_user: User,
        manager_user: User,
        owner_with_property: tuple[User, Property],
    ) -> None:
        _, prop = owner_with_property
        headers = auth_headers(owner_user)

        # Assign manager
        assign_res = client.post(
            f"/api/v1/properties/{prop.id}/managers",
            json={"user_id": str(manager_user.id)},
            headers=headers,
        )
        assert assign_res.status_code == 200

        # Assigned manager can access property
        manager_headers = auth_headers(manager_user)
        prop_res = client.get(f"/api/v1/properties/{prop.id}", headers=manager_headers)
        assert prop_res.status_code == 200

        # Remove manager
        remove_res = client.delete(
            f"/api/v1/properties/{prop.id}/managers/{manager_user.id}",
            headers=headers,
        )
        assert remove_res.status_code == 200

    def test_property_tree(
        self, client: TestClient, owner_user: User, owner_with_property: tuple[User, Property]
    ) -> None:
        _, prop = owner_with_property
        headers = auth_headers(owner_user)
        res = client.get(f"/api/v1/properties/{prop.id}/tree", headers=headers)
        assert res.status_code == 200
        data = res.json()
        assert data["id"] == str(prop.id)
        assert "buildings" in data
        assert "units" in data
        assert "rooms" in data


class TestBuildingAPI:
    def test_building_crud(
        self, client: TestClient, owner_user: User, owner_with_property: tuple[User, Property]
    ) -> None:
        _, prop = owner_with_property
        headers = auth_headers(owner_user)

        # Create building
        create_res = client.post(
            f"/api/v1/properties/{prop.id}/buildings",
            json={"name": "Block A", "description": "Main Block"},
            headers=headers,
        )
        assert create_res.status_code == 201
        b_id = create_res.json()["id"]

        # List buildings
        list_res = client.get(f"/api/v1/properties/{prop.id}/buildings", headers=headers)
        assert list_res.status_code == 200
        assert len(list_res.json()) == 1

        # Get building
        get_res = client.get(f"/api/v1/buildings/{b_id}", headers=headers)
        assert get_res.status_code == 200

        # Update building
        update_res = client.patch(
            f"/api/v1/buildings/{b_id}",
            json={"name": "Block A East"},
            headers=headers,
        )
        assert update_res.status_code == 200
        assert update_res.json()["name"] == "Block A East"

        # Delete building
        delete_res = client.delete(f"/api/v1/buildings/{b_id}", headers=headers)
        assert delete_res.status_code == 200


class TestUnitAPI:
    def test_unit_crud(
        self, client: TestClient, owner_user: User, owner_with_property: tuple[User, Property]
    ) -> None:
        _, prop = owner_with_property
        headers = auth_headers(owner_user)

        # Create unit under property
        create_res = client.post(
            f"/api/v1/properties/{prop.id}/units",
            json={"number": "101", "name": "Apartment 101", "floor": "1st Floor"},
            headers=headers,
        )
        assert create_res.status_code == 201
        u_id = create_res.json()["id"]

        # List units
        list_res = client.get(f"/api/v1/properties/{prop.id}/units", headers=headers)
        assert list_res.status_code == 200
        assert len(list_res.json()) == 1

        # Get unit
        get_res = client.get(f"/api/v1/units/{u_id}", headers=headers)
        assert get_res.status_code == 200

        # Update unit
        update_res = client.patch(
            f"/api/v1/units/{u_id}",
            json={"number": "101-A"},
            headers=headers,
        )
        assert update_res.status_code == 200
        assert update_res.json()["number"] == "101-A"

        # Delete unit
        delete_res = client.delete(f"/api/v1/units/{u_id}", headers=headers)
        assert delete_res.status_code == 200


class TestRoomAPI:
    def test_room_crud_and_validations(
        self, client: TestClient, owner_user: User, owner_with_property: tuple[User, Property]
    ) -> None:
        _, prop = owner_with_property
        headers = auth_headers(owner_user)

        # Create room directly under property (House pattern)
        create_res = client.post(
            f"/api/v1/properties/{prop.id}/rooms",
            json={
                "number": "R1",
                "name": "Master Bedroom",
                "room_type": "SINGLE",
                "capacity": 2,
                "monthly_rent": "15000.00",
                "deposit_amount": "30000.00",
                "amenities": ["AC", "WiFi"],
            },
            headers=headers,
        )

        assert create_res.status_code == 201
        r_id = create_res.json()["id"]

        # List property rooms
        list_res = client.get(f"/api/v1/properties/{prop.id}/rooms", headers=headers)
        assert list_res.status_code == 200
        assert len(list_res.json()) == 1

        # Get room
        get_res = client.get(f"/api/v1/rooms/{r_id}", headers=headers)
        assert get_res.status_code == 200
        assert get_res.json()["capacity"] == 2

        # Update room
        update_res = client.patch(
            f"/api/v1/rooms/{r_id}",
            json={"capacity": 3, "monthly_rent": "18000.00"},
            headers=headers,
        )
        assert update_res.status_code == 200
        assert update_res.json()["capacity"] == 3

    def test_nested_building_and_unit_room_endpoints(
        self, client: TestClient, owner_user: User, owner_with_property: tuple[User, Property]
    ) -> None:
        _, prop = owner_with_property
        headers = auth_headers(owner_user)

        # Create building
        bldg_res = client.post(
            f"/api/v1/properties/{prop.id}/buildings",
            json={"name": "Tower 1"},
            headers=headers,
        )
        b_id = bldg_res.json()["id"]

        # Create unit under building
        unit_res = client.post(
            f"/api/v1/buildings/{b_id}/units",
            json={"number": "U-1"},
            headers=headers,
        )
        assert unit_res.status_code == 201
        u_id = unit_res.json()["id"]

        # List building units
        b_units = client.get(f"/api/v1/buildings/{b_id}/units", headers=headers)
        assert b_units.status_code == 200
        assert len(b_units.json()) == 1

        # Create room under building
        b_room_res = client.post(
            f"/api/v1/buildings/{b_id}/rooms",
            json={"number": "B-R1"},
            headers=headers,
        )
        assert b_room_res.status_code == 201

        # List building rooms
        b_rooms = client.get(f"/api/v1/buildings/{b_id}/rooms", headers=headers)
        assert b_rooms.status_code == 200
        assert len(b_rooms.json()) == 1

        # Create room under unit
        u_room_res = client.post(
            f"/api/v1/units/{u_id}/rooms",
            json={"number": "U-R1"},
            headers=headers,
        )
        assert u_room_res.status_code == 201

        # List unit rooms
        u_rooms = client.get(f"/api/v1/units/{u_id}/rooms", headers=headers)
        assert u_rooms.status_code == 200
        assert len(u_rooms.json()) == 1

        # List all rooms with filter
        all_rooms = client.get("/api/v1/rooms?search=U-R1", headers=headers)
        assert all_rooms.status_code == 200
        assert len(all_rooms.json()["data"]) == 1


    def test_room_derived_status_rejection(
        self, client: TestClient, owner_user: User, owner_with_property: tuple[User, Property]
    ) -> None:
        _, prop = owner_with_property
        headers = auth_headers(owner_user)
        res = client.post(
            f"/api/v1/properties/{prop.id}/rooms",
            json={"number": "R2", "status": "FULL"},
            headers=headers,
        )
        assert res.status_code == 422


class TestBedAPI:
    def test_bed_crud_and_capacity(
        self, client: TestClient, owner_user: User, owner_with_property: tuple[User, Property]
    ) -> None:
        _, prop = owner_with_property
        headers = auth_headers(owner_user)

        # Create room with capacity 1
        r_res = client.post(
            f"/api/v1/properties/{prop.id}/rooms",
            json={"number": "R10", "capacity": 1},
            headers=headers,
        )
        r_id = r_res.json()["id"]

        # Create bed 1
        bed_res = client.post(
            f"/api/v1/rooms/{r_id}/beds",
            json={"number": "B1", "bed_type": "SINGLE", "rent_amount": "5000.00"},
            headers=headers,
        )
        assert bed_res.status_code == 201
        b_id = bed_res.json()["id"]

        # Attempt to create second bed (exceeds room capacity 1) -> 409
        over_capacity = client.post(
            f"/api/v1/rooms/{r_id}/beds",
            json={"number": "B2"},
            headers=headers,
        )
        assert over_capacity.status_code == 409

        # List room beds
        list_res = client.get(f"/api/v1/rooms/{r_id}/beds", headers=headers)
        assert list_res.status_code == 200
        assert len(list_res.json()) == 1

        # Update bed
        update_res = client.patch(
            f"/api/v1/beds/{b_id}",
            json={"bed_type": "DOUBLE"},
            headers=headers,
        )
        assert update_res.status_code == 200

        # Delete bed
        delete_res = client.delete(f"/api/v1/beds/{b_id}", headers=headers)
        assert delete_res.status_code == 200


class TestSecurityAndAuthorization:
    def test_cross_user_access_blocked_with_404(
        self,
        client: TestClient,
        other_owner_user: User,
        owner_with_property: tuple[User, Property],
    ) -> None:
        """An owner accessing another owner's property receives 404 (IDOR anti-enumeration)."""
        _, prop = owner_with_property
        headers = auth_headers(other_owner_user)
        res = client.get(f"/api/v1/properties/{prop.id}", headers=headers)
        assert res.status_code == 404

    def test_tenant_role_rejected_with_403(
        self, client: TestClient, fresh_user: User
    ) -> None:
        """Tenant role cannot access property management endpoints."""
        headers = auth_headers(fresh_user)
        res = client.get("/api/v1/properties", headers=headers)
        assert res.status_code == 403

    def test_unauthenticated_request_rejected_with_401(
        self, client: TestClient
    ) -> None:
        res = client.get("/api/v1/properties")
        assert res.status_code == 401

