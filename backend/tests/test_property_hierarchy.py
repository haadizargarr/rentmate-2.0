"""Targeted regression tests for Phase 2 QA hierarchy bug fixes (BUG-01 through BUG-16)."""

from __future__ import annotations

from app.core.tokens import create_access_token
from app.models import Property, User
from fastapi.testclient import TestClient


def auth_headers(user: User) -> dict[str, str]:
    token = create_access_token(str(user.id))
    return {"Authorization": f"Bearer {token}"}


class TestHierarchyQABugs:
    def test_bug_01_02_03_room_duplicate_validation(
        self, client: TestClient, owner_user: User, owner_with_property: tuple[User, Property]
    ) -> None:
        """Verify that duplicate rooms are rejected (exact, case-insensitive, whitespace)."""
        _, prop = owner_with_property
        headers = auth_headers(owner_user)

        # 1. Create base room 'TEST-ROOM-99'
        res1 = client.post(
            f"/api/v1/properties/{prop.id}/rooms",
            json={"number": "TEST-ROOM-99", "room_type": "SINGLE", "capacity": 1},
            headers=headers,
        )
        assert res1.status_code == 201
        assert res1.json()["number"] == "TEST-ROOM-99"

        # 2. BUG-01: Exact duplicate rejection
        res_exact = client.post(
            f"/api/v1/properties/{prop.id}/rooms",
            json={"number": "TEST-ROOM-99", "room_type": "SINGLE", "capacity": 1},
            headers=headers,
        )
        assert res_exact.status_code == 409
        err_msg = res_exact.json().get("error", {}).get("message", "")
        assert "already exists" in err_msg

        # 3. BUG-02: Case-insensitive duplicate rejection ('test-room-99')
        res_case = client.post(
            f"/api/v1/properties/{prop.id}/rooms",
            json={"number": "test-room-99", "room_type": "SINGLE", "capacity": 1},
            headers=headers,
        )
        assert res_case.status_code == 409
        err_msg_case = res_case.json().get("error", {}).get("message", "")
        assert "already exists" in err_msg_case

        # 4. BUG-03: Whitespace duplicate rejection ('   TEST-ROOM-99   ')
        res_ws = client.post(
            f"/api/v1/properties/{prop.id}/rooms",
            json={"number": "   TEST-ROOM-99   ", "room_type": "SINGLE", "capacity": 1},
            headers=headers,
        )
        assert res_ws.status_code == 409
        err_msg_ws = res_ws.json().get("error", {}).get("message", "")
        assert "already exists" in err_msg_ws

        # 5. Whitespace-only room number rejection
        res_empty = client.post(
            f"/api/v1/properties/{prop.id}/rooms",
            json={"number": "     ", "room_type": "SINGLE", "capacity": 1},
            headers=headers,
        )
        assert res_empty.status_code == 422

    def test_bug_11_12_unit_duplicate_validation(
        self, client: TestClient, owner_user: User, owner_with_property: tuple[User, Property]
    ) -> None:
        """Verify that duplicate units are rejected (exact, case-insensitive, whitespace)."""
        _, prop = owner_with_property
        headers = auth_headers(owner_user)

        # 1. Create base unit 'UNIT-TEST-01'
        res1 = client.post(
            f"/api/v1/properties/{prop.id}/units",
            json={"number": "UNIT-TEST-01", "name": "Test Flat 1"},
            headers=headers,
        )
        assert res1.status_code == 201
        assert res1.json()["number"] == "UNIT-TEST-01"

        # 2. BUG-11: Case-insensitive duplicate rejection ('unit-test-01')
        res_case = client.post(
            f"/api/v1/properties/{prop.id}/units",
            json={"number": "unit-test-01", "name": "Another Flat"},
            headers=headers,
        )
        assert res_case.status_code == 409
        assert "already exists" in res_case.json().get("error", {}).get("message", "")

        # 3. BUG-12: Whitespace duplicate rejection ('    UNIT-TEST-01    ')
        res_ws = client.post(
            f"/api/v1/properties/{prop.id}/units",
            json={"number": "    UNIT-TEST-01    ", "name": "Spaced Flat"},
            headers=headers,
        )
        assert res_ws.status_code == 409
        assert "already exists" in res_ws.json().get("error", {}).get("message", "")

        # 4. Whitespace-only unit number rejection
        res_empty = client.post(
            f"/api/v1/properties/{prop.id}/units",
            json={"number": "   ", "name": "Empty Flat"},
            headers=headers,
        )
        assert res_empty.status_code == 422

    def test_bug_04_16_room_update_and_unit_room_editing(
        self, client: TestClient, owner_user: User, owner_with_property: tuple[User, Property]
    ) -> None:
        """Verify updating rooms directly or inside units via PATCH /rooms/{id}."""
        _, prop = owner_with_property
        headers = auth_headers(owner_user)

        # Create unit
        unit_res = client.post(
            f"/api/v1/properties/{prop.id}/units",
            json={"number": "U-A"},
            headers=headers,
        )
        unit_id = unit_res.json()["id"]

        # Create room inside unit
        room_res = client.post(
            f"/api/v1/units/{unit_id}/rooms",
            json={
                "number": "101",
                "room_type": "SINGLE",
                "capacity": 1,
                "monthly_rent": "10000.00",
            },
            headers=headers,
        )
        assert room_res.status_code == 201
        room_id = room_res.json()["id"]

        # Update room inside unit (PATCH /rooms/{id})
        patch_res = client.patch(
            f"/api/v1/rooms/{room_id}",
            json={
                "number": " 101-Renovated ",
                "name": "Master Suite",
                "capacity": 2,
                "monthly_rent": "14500.00",
                "deposit_amount": "29000.00",
            },
            headers=headers,
        )
        assert patch_res.status_code == 200
        data = patch_res.json()
        assert data["number"] == "101-Renovated"
        assert data["name"] == "Master Suite"
        assert data["capacity"] == 2
        assert float(data["monthly_rent"]) == 14500.00

    def test_bug_05_14_15_unit_editing(
        self, client: TestClient, owner_user: User, owner_with_property: tuple[User, Property]
    ) -> None:
        """Verify updating unit number, name, and floor via PATCH /units/{id}."""
        _, prop = owner_with_property
        headers = auth_headers(owner_user)

        # Create unit
        create_res = client.post(
            f"/api/v1/properties/{prop.id}/units",
            json={"number": "Flat-1", "name": "Original Name", "floor": "1"},
            headers=headers,
        )
        unit_id = create_res.json()["id"]

        # Update unit name, number with whitespace stripping, floor (including basement -1)
        patch_res = client.patch(
            f"/api/v1/units/{unit_id}",
            json={"number": " Flat-1A ", "name": "Penthouse Suite", "floor": "-1"},
            headers=headers,
        )
        assert patch_res.status_code == 200
        data = patch_res.json()
        assert data["number"] == "Flat-1A"
        assert data["name"] == "Penthouse Suite"
        assert data["floor"] == "-1"

    def test_bug_10_property_tree_counts_consistency(
        self, client: TestClient, owner_user: User, owner_with_property: tuple[User, Property]
    ) -> None:
        """Verify property tree returns accurate and consistent total statistics."""
        _, prop = owner_with_property
        headers = auth_headers(owner_user)

        # 1. Create a building
        bldg_res = client.post(
            f"/api/v1/properties/{prop.id}/buildings",
            json={"name": "Building Alpha"},
            headers=headers,
        )
        bldg_id = bldg_res.json()["id"]

        # 2. Create a unit under building
        u1_res = client.post(
            f"/api/v1/buildings/{bldg_id}/units",
            json={"number": "Alpha-101"},
            headers=headers,
        )
        u1_id = u1_res.json()["id"]

        # 3. Create a room in that unit
        r1_res = client.post(
            f"/api/v1/units/{u1_id}/rooms",
            json={"number": "Room-A1", "capacity": 2},
            headers=headers,
        )
        r1_id = r1_res.json()["id"]

        # 4. Create 2 beds in that room
        client.post(f"/api/v1/rooms/{r1_id}/beds", json={"number": "Bed-1"}, headers=headers)
        client.post(f"/api/v1/rooms/{r1_id}/beds", json={"number": "Bed-2"}, headers=headers)

        # 5. Create a direct unit under property
        client.post(
            f"/api/v1/properties/{prop.id}/units",
            json={"number": "Direct-Unit-201"},
            headers=headers,
        )

        # 6. Create a direct room under property
        client.post(
            f"/api/v1/properties/{prop.id}/rooms",
            json={"number": "Direct-Room-301", "capacity": 1},
            headers=headers,
        )

        # Verify property detail counts
        prop_res = client.get(f"/api/v1/properties/{prop.id}", headers=headers)
        prop_data = prop_res.json()
        assert prop_data["buildings_count"] == 1
        assert prop_data["units_count"] == 2
        assert prop_data["rooms_count"] == 2
        assert prop_data["beds_count"] == 2

        # Verify tree hierarchy totals
        tree_res = client.get(f"/api/v1/properties/{prop.id}/tree", headers=headers)
        assert tree_res.status_code == 200
        tree_data = tree_res.json()
        assert tree_data["total_buildings"] == 1
        assert tree_data["total_units"] == 2
        assert tree_data["total_rooms"] == 2
        assert tree_data["total_beds"] == 2
        # Verify direct top-level arrays only contain unnested elements
        assert len(tree_data["units"]) == 1  # only direct unit
        assert len(tree_data["rooms"]) == 1  # only direct room
        assert len(tree_data["buildings"]) == 1  # building contains the other unit & room

    def test_bed_duplicate_validation(
        self, client: TestClient, owner_user: User, owner_with_property: tuple[User, Property]
    ) -> None:
        """Verify duplicate bed numbers are rejected case-insensitively and with whitespace."""
        _, prop = owner_with_property
        headers = auth_headers(owner_user)

        r_res = client.post(
            f"/api/v1/properties/{prop.id}/rooms",
            json={"number": "BedRoom-1", "capacity": 5},
            headers=headers,
        )
        room_id = r_res.json()["id"]

        b1 = client.post(
            f"/api/v1/rooms/{room_id}/beds",
            json={"number": "BED-1"},
            headers=headers,
        )
        assert b1.status_code == 201

        # Case-insensitive duplicate
        b_case = client.post(
            f"/api/v1/rooms/{room_id}/beds",
            json={"number": "bed-1"},
            headers=headers,
        )
        assert b_case.status_code == 409
        assert "already exists" in b_case.json().get("error", {}).get("message", "")

        # Whitespace duplicate
        b_ws = client.post(
            f"/api/v1/rooms/{room_id}/beds",
            json={"number": "   BED-1   "},
            headers=headers,
        )
        assert b_ws.status_code == 409
        assert "already exists" in b_ws.json().get("error", {}).get("message", "")
