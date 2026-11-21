"""Phase 8 Comprehensive Tests: Maintenance Requests, Hierarchy, Lifecycle & RBAC."""

from __future__ import annotations

from decimal import Decimal

import pytest
from app.core.security import hash_password
from app.core.tokens import create_access_token
from app.models import (
    Bed,
    Building,
    Property,
    Role,
    RoleName,
    Room,
    Tenancy,
    Tenant,
    Unit,
    User,
)
from app.schemas.property import BedCreate, BuildingCreate, RoomCreate, UnitCreate
from app.schemas.tenant import TenancyCreate, TenantCreate
from app.services import (
    hierarchy_service,
    tenant_service,
)
from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

MaintenanceData = tuple[
    User, User, Property, Building, Unit, Room, Bed, Tenant, Tenancy, User
]


def auth_headers(user: User) -> dict[str, str]:
    token = create_access_token(str(user.id))
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def setup_maintenance_data(
    db: Session,
    owner_with_property: tuple[User, Property],
    manager_user: User,
) -> MaintenanceData:
    owner, prop = owner_with_property

    # 1. Location hierarchy
    bld = hierarchy_service.create_building(
        db, owner, prop.id, BuildingCreate(name="Tower A", total_floors=5)
    )
    unit = hierarchy_service.create_unit(
        db, owner, prop.id, UnitCreate(number="101"), building_id=bld.id
    )
    room = hierarchy_service.create_room(
        db,
        owner,
        prop.id,
        RoomCreate(number="101A", capacity=2, monthly_rent=Decimal("12000.00")),
        unit_id=unit.id,
    )
    bed = hierarchy_service.create_bed(
        db,
        owner,
        room.id,
        BedCreate(number="Bed 1", rent_amount=Decimal("6000.00")),
    )

    # 2. Tenant profile & active tenancy
    t = tenant_service.create_tenant(
        db,
        owner,
        TenantCreate(
            first_name="John",
            last_name="Doe",
            email="john.tenant@example.com",
            phone="+91-9876500001",
        ),
    )
    tenancy = tenant_service.create_tenancy(
        db,
        owner,
        TenancyCreate(
            tenant_id=t.id,
            property_id=prop.id,
            unit_id=unit.id,
            room_id=room.id,
            bed_id=bed.id,
            start_date="2026-01-01",
            monthly_rent=Decimal("6000.00"),
            security_deposit=Decimal("12000.00"),
        ),
    )

    # 3. Tenant User account
    tenant_user = User(
        email="john.tenant@example.com",
        password_hash=hash_password("TenantPass123!"),
        full_name="John Doe",
        is_verified=True,
    )
    role_obj = db.scalar(select(Role).where(Role.name == RoleName.TENANT.value))
    if role_obj is not None:
        tenant_user.roles.append(role_obj)
    db.add(tenant_user)
    db.commit()
    db.refresh(tenant_user)

    return owner, manager_user, prop, bld, unit, room, bed, t, tenancy, tenant_user


def test_create_maintenance_request_by_owner(
    client: TestClient,
    setup_maintenance_data: MaintenanceData,
) -> None:
    owner, manager, prop, bld, unit, room, bed, t, tenancy, t_user = setup_maintenance_data

    payload = {
        "property_id": str(prop.id),
        "building_id": str(bld.id),
        "unit_id": str(unit.id),
        "room_id": str(room.id),
        "bed_id": str(bed.id),
        "tenant_id": str(t.id),
        "tenancy_id": str(tenancy.id),
        "title": "Bathroom tap dripping",
        "description": "The bathroom tap leaks continuously even when fully shut.",
        "category": "PLUMBING",
        "priority": "MEDIUM",
        "estimated_cost": "500.00",
    }

    res = client.post("/api/v1/maintenance", json=payload, headers=auth_headers(owner))
    assert res.status_code == status.HTTP_201_CREATED
    data = res.json()

    assert data["title"] == "Bathroom tap dripping"
    assert data["status"] == "OPEN"
    assert data["category"] == "PLUMBING"
    assert data["priority"] == "MEDIUM"
    assert data["estimated_cost"] == "500.00"
    assert data["property_id"] == str(prop.id)
    assert data["reported_at"] is not None


def test_tenant_create_maintenance_request(
    client: TestClient,
    setup_maintenance_data: MaintenanceData,
) -> None:
    owner, manager, prop, bld, unit, room, bed, t, tenancy, t_user = setup_maintenance_data

    payload = {
        "property_id": str(prop.id),
        "title": "AC not cooling",
        "description": "The split AC in room 101A is blowing warm air.",
        "category": "HVAC",
        "priority": "HIGH",
    }

    res = client.post("/api/v1/maintenance", json=payload, headers=auth_headers(t_user))
    assert res.status_code == status.HTTP_201_CREATED
    data = res.json()

    assert data["title"] == "AC not cooling"
    assert data["category"] == "HVAC"
    assert data["priority"] == "HIGH"
    assert data["status"] == "OPEN"
    assert data["tenant_id"] == str(t.id)


def test_tenant_cannot_report_for_unrelated_property(
    db: Session,
    client: TestClient,
    setup_maintenance_data: MaintenanceData,
    other_owner_property: Property,
) -> None:
    owner, manager, prop, bld, unit, room, bed, t, tenancy, t_user = setup_maintenance_data

    payload = {
        "property_id": str(other_owner_property.id),
        "title": "Broken window",
        "description": "Window glass is cracked.",
        "category": "STRUCTURAL",
        "priority": "LOW",
    }

    res = client.post("/api/v1/maintenance", json=payload, headers=auth_headers(t_user))
    assert res.status_code in {
        status.HTTP_409_CONFLICT,
        status.HTTP_404_NOT_FOUND,
        status.HTTP_403_FORBIDDEN,
    }


def test_hierarchy_validation_contradictory_unit(
    db: Session,
    client: TestClient,
    setup_maintenance_data: MaintenanceData,
    other_owner_property: Property,
    other_owner_user: User,
) -> None:
    owner, manager, prop, bld, unit, room, bed, t, tenancy, t_user = setup_maintenance_data

    # Unit on other property
    other_unit = hierarchy_service.create_unit(
        db, other_owner_user, other_owner_property.id, UnitCreate(number="999")
    )

    payload = {
        "property_id": str(prop.id),
        "unit_id": str(other_unit.id),  # Contradictory unit
        "title": "Electrical short",
        "description": "Sparking socket.",
        "category": "ELECTRICAL",
        "priority": "URGENT",
    }

    res = client.post("/api/v1/maintenance", json=payload, headers=auth_headers(owner))
    assert res.status_code == status.HTTP_409_CONFLICT


def test_maintenance_status_lifecycle_and_timestamps(
    client: TestClient,
    setup_maintenance_data: MaintenanceData,
) -> None:
    owner, manager, prop, bld, unit, room, bed, t, tenancy, t_user = setup_maintenance_data

    # 1. Create OPEN request
    create_payload = {
        "property_id": str(prop.id),
        "title": "Water heater leaking",
        "description": "Geyser leaking from bottom valve.",
        "category": "PLUMBING",
        "priority": "HIGH",
    }
    res_c = client.post("/api/v1/maintenance", json=create_payload, headers=auth_headers(owner))
    req_id = res_c.json()["id"]

    # 2. OPEN -> ACKNOWLEDGED
    res_ack = client.post(
        f"/api/v1/maintenance/{req_id}/status",
        json={"status": "ACKNOWLEDGED"},
        headers=auth_headers(owner),
    )
    assert res_ack.status_code == status.HTTP_200_OK
    assert res_ack.json()["status"] == "ACKNOWLEDGED"
    assert res_ack.json()["acknowledged_at"] is not None

    # 3. ACKNOWLEDGED -> IN_PROGRESS
    res_prog = client.post(
        f"/api/v1/maintenance/{req_id}/status",
        json={"status": "IN_PROGRESS"},
        headers=auth_headers(owner),
    )
    assert res_prog.status_code == status.HTTP_200_OK
    assert res_prog.json()["status"] == "IN_PROGRESS"
    assert res_prog.json()["started_at"] is not None

    # 4. IN_PROGRESS -> RESOLVED
    res_res = client.post(
        f"/api/v1/maintenance/{req_id}/status",
        json={"status": "RESOLVED"},
        headers=auth_headers(owner),
    )
    assert res_res.status_code == status.HTTP_200_OK
    assert res_res.json()["status"] == "RESOLVED"
    assert res_res.json()["resolved_at"] is not None

    # 5. RESOLVED -> CLOSED
    res_close = client.post(
        f"/api/v1/maintenance/{req_id}/status",
        json={"status": "CLOSED"},
        headers=auth_headers(owner),
    )
    assert res_close.status_code == status.HTTP_200_OK
    assert res_close.json()["status"] == "CLOSED"
    assert res_close.json()["closed_at"] is not None

    # 6. Invalid transition: CLOSED -> IN_PROGRESS rejected
    res_inv = client.post(
        f"/api/v1/maintenance/{req_id}/status",
        json={"status": "IN_PROGRESS"},
        headers=auth_headers(owner),
    )
    assert res_inv.status_code == status.HTTP_409_CONFLICT


def test_invalid_status_transition_open_to_closed(
    client: TestClient,
    setup_maintenance_data: MaintenanceData,
) -> None:
    owner, manager, prop, bld, unit, room, bed, t, tenancy, t_user = setup_maintenance_data

    res_c = client.post(
        "/api/v1/maintenance",
        json={"property_id": str(prop.id), "title": "Test Issue", "description": "Desc"},
        headers=auth_headers(owner),
    )
    req_id = res_c.json()["id"]

    # Directly OPEN -> CLOSED must be rejected
    res = client.post(
        f"/api/v1/maintenance/{req_id}/status",
        json={"status": "CLOSED"},
        headers=auth_headers(owner),
    )
    assert res.status_code == status.HTTP_409_CONFLICT


def test_assignment_to_manager(
    client: TestClient,
    setup_maintenance_data: MaintenanceData,
) -> None:
    owner, manager, prop, bld, unit, room, bed, t, tenancy, t_user = setup_maintenance_data

    res_c = client.post(
        "/api/v1/maintenance",
        json={"property_id": str(prop.id), "title": "Internet down", "description": "Router issue"},
        headers=auth_headers(owner),
    )
    req_id = res_c.json()["id"]

    # Assign to manager
    res_assign = client.post(
        f"/api/v1/maintenance/{req_id}/assign",
        json={"assigned_to_user_id": str(manager.id)},
        headers=auth_headers(owner),
    )
    assert res_assign.status_code == status.HTTP_200_OK
    assert res_assign.json()["assigned_to_user_id"] == str(manager.id)

    # Reassign to unassigned (None)
    res_unassign = client.post(
        f"/api/v1/maintenance/{req_id}/assign",
        json={"assigned_to_user_id": None},
        headers=auth_headers(owner),
    )
    assert res_unassign.status_code == status.HTTP_200_OK
    assert res_unassign.json()["assigned_to_user_id"] is None


def test_cannot_assign_to_tenant_user(
    client: TestClient,
    setup_maintenance_data: MaintenanceData,
) -> None:
    owner, manager, prop, bld, unit, room, bed, t, tenancy, t_user = setup_maintenance_data

    res_c = client.post(
        "/api/v1/maintenance",
        json={
            "property_id": str(prop.id),
            "title": "Door lock stuck",
            "description": "Cannot turn key",
        },
        headers=auth_headers(owner),
    )
    req_id = res_c.json()["id"]

    # Attempt assignment to tenant user -> 409 Conflict
    res_assign = client.post(
        f"/api/v1/maintenance/{req_id}/assign",
        json={"assigned_to_user_id": str(t_user.id)},
        headers=auth_headers(owner),
    )
    assert res_assign.status_code == status.HTTP_409_CONFLICT


def test_maintenance_notes_and_internal_note_privacy(
    client: TestClient,
    setup_maintenance_data: MaintenanceData,
) -> None:
    owner, manager, prop, bld, unit, room, bed, t, tenancy, t_user = setup_maintenance_data

    # Tenant reports
    res_c = client.post(
        "/api/v1/maintenance",
        json={
            "property_id": str(prop.id),
            "title": "Pest problem",
            "description": "Ants in kitchen",
        },
        headers=auth_headers(t_user),
    )
    req_id = res_c.json()["id"]

    # 1. Tenant adds normal note
    res_n1 = client.post(
        f"/api/v1/maintenance/{req_id}/notes",
        json={"note": "Ants found near pantry cupboard.", "is_internal": False},
        headers=auth_headers(t_user),
    )
    assert res_n1.status_code == status.HTTP_201_CREATED
    assert res_n1.json()["is_internal"] is False

    # 2. Manager adds internal note
    res_n2 = client.post(
        f"/api/v1/maintenance/{req_id}/notes",
        json={
            "note": "Exterminator quote: ₹1,500. Awaiting budget approval.",
            "is_internal": True,
        },
        headers=auth_headers(owner),
    )
    assert res_n2.status_code == status.HTTP_201_CREATED
    assert res_n2.json()["is_internal"] is True

    # 3. Manager views request: sees BOTH notes
    res_mgr_view = client.get(f"/api/v1/maintenance/{req_id}", headers=auth_headers(owner))
    assert res_mgr_view.status_code == status.HTTP_200_OK
    assert len(res_mgr_view.json()["notes"]) == 2

    # 4. Tenant views request: sees ONLY public note (internal note hidden!)
    res_t_view = client.get(f"/api/v1/maintenance/{req_id}", headers=auth_headers(t_user))
    assert res_t_view.status_code == status.HTTP_200_OK
    notes = res_t_view.json()["notes"]
    assert len(notes) == 1
    assert notes[0]["is_internal"] is False
    assert notes[0]["note"] == "Ants found near pantry cupboard."


def test_tenant_cannot_create_internal_note(
    client: TestClient,
    setup_maintenance_data: MaintenanceData,
) -> None:
    owner, manager, prop, bld, unit, room, bed, t, tenancy, t_user = setup_maintenance_data

    res_c = client.post(
        "/api/v1/maintenance",
        json={"property_id": str(prop.id), "title": "Broken light", "description": "Bulb fused"},
        headers=auth_headers(t_user),
    )
    req_id = res_c.json()["id"]

    # Tenant trying to create internal note -> 403 Forbidden
    res = client.post(
        f"/api/v1/maintenance/{req_id}/notes",
        json={"note": "Secret note", "is_internal": True},
        headers=auth_headers(t_user),
    )
    assert res.status_code == status.HTTP_403_FORBIDDEN


def test_costs_update_and_tenant_restriction(
    client: TestClient,
    setup_maintenance_data: MaintenanceData,
) -> None:
    owner, manager, prop, bld, unit, room, bed, t, tenancy, t_user = setup_maintenance_data

    res_c = client.post(
        "/api/v1/maintenance",
        json={
            "property_id": str(prop.id),
            "title": "Washing machine broken",
            "description": "Drum jammed",
        },
        headers=auth_headers(t_user),
    )
    req_id = res_c.json()["id"]

    # Manager updates actual cost
    res_up = client.patch(
        f"/api/v1/maintenance/{req_id}",
        json={"actual_cost": "2500.50"},
        headers=auth_headers(owner),
    )
    assert res_up.status_code == status.HTTP_200_OK
    assert res_up.json()["actual_cost"] == "2500.50"

    # Tenant cannot modify costs -> 403 Forbidden
    res_t_up = client.patch(
        f"/api/v1/maintenance/{req_id}",
        json={"actual_cost": "0.00"},
        headers=auth_headers(t_user),
    )
    assert res_t_up.status_code == status.HTTP_403_FORBIDDEN


def test_idor_protection_cross_tenant_and_cross_property(
    db: Session,
    client: TestClient,
    setup_maintenance_data: MaintenanceData,
    other_owner_user: User,
) -> None:
    owner, manager, prop, bld, unit, room, bed, t, tenancy, t_user = setup_maintenance_data

    res_c = client.post(
        "/api/v1/maintenance",
        json={"property_id": str(prop.id), "title": "Water leak", "description": "Pipe leaking"},
        headers=auth_headers(owner),
    )
    req_id = res_c.json()["id"]

    # Another tenant tries to access request -> 404 AccessError
    other_tenant_user = User(
        email="unrelated.tenant@example.com",
        password_hash=hash_password("Pass123!"),
        full_name="Other Tenant",
        is_verified=True,
    )
    role_obj = db.scalar(select(Role).where(Role.name == RoleName.TENANT.value))
    if role_obj:
        other_tenant_user.roles.append(role_obj)
    db.add(other_tenant_user)
    db.commit()

    res_idor1 = client.get(
        f"/api/v1/maintenance/{req_id}", headers=auth_headers(other_tenant_user)
    )
    assert res_idor1.status_code == status.HTTP_404_NOT_FOUND

    # Other owner (not managing this property) tries to access -> 404 AccessError
    res_idor2 = client.get(f"/api/v1/maintenance/{req_id}", headers=auth_headers(other_owner_user))
    assert res_idor2.status_code == status.HTTP_404_NOT_FOUND


def test_maintenance_stats_and_filtering(
    client: TestClient,
    setup_maintenance_data: MaintenanceData,
) -> None:
    owner, manager, prop, bld, unit, room, bed, t, tenancy, t_user = setup_maintenance_data

    # Create 2 requests
    client.post(
        "/api/v1/maintenance",
        json={
            "property_id": str(prop.id),
            "title": "Leak 1",
            "description": "Plumbing",
            "category": "PLUMBING",
        },
        headers=auth_headers(owner),
    )
    client.post(
        "/api/v1/maintenance",
        json={
            "property_id": str(prop.id),
            "title": "Short 2",
            "description": "Electrical",
            "category": "ELECTRICAL",
        },
        headers=auth_headers(owner),
    )

    # Filter by category
    res_list = client.get("/api/v1/maintenance?category=PLUMBING", headers=auth_headers(owner))
    assert res_list.status_code == status.HTTP_200_OK
    assert len(res_list.json()["items"]) == 1
    assert res_list.json()["items"][0]["category"] == "PLUMBING"

    # Stats
    res_stats = client.get("/api/v1/maintenance/stats", headers=auth_headers(owner))
    assert res_stats.status_code == status.HTTP_200_OK
    assert res_stats.json()["total"] >= 2
    assert res_stats.json()["open"] >= 2

    # Property subroute
    res_prop = client.get(
        f"/api/v1/properties/{prop.id}/maintenance", headers=auth_headers(owner)
    )
    assert res_prop.status_code == status.HTTP_200_OK
    assert len(res_prop.json()["items"]) >= 2


def test_cancel_endpoint_and_cannot_cancel_closed(
    client: TestClient,
    setup_maintenance_data: MaintenanceData,
) -> None:
    owner, manager, prop, bld, unit, room, bed, t, tenancy, t_user = setup_maintenance_data

    # 1. Tenant cancels an OPEN request
    res_c = client.post(
        "/api/v1/maintenance",
        json={"property_id": str(prop.id), "title": "False alarm", "description": "Never mind"},
        headers=auth_headers(t_user),
    )
    req_id = res_c.json()["id"]

    res_cancel = client.post(f"/api/v1/maintenance/{req_id}/cancel", headers=auth_headers(t_user))
    assert res_cancel.status_code == status.HTTP_200_OK
    assert res_cancel.json()["status"] == "CANCELLED"

    # Cannot transition from CANCELLED
    res_reopen = client.post(
        f"/api/v1/maintenance/{req_id}/status",
        json={"status": "IN_PROGRESS"},
        headers=auth_headers(owner),
    )
    assert res_reopen.status_code == status.HTTP_409_CONFLICT

    # 2. Cannot cancel a CLOSED request
    res_c2 = client.post(
        "/api/v1/maintenance",
        json={"property_id": str(prop.id), "title": "Completed task", "description": "Fixed"},
        headers=auth_headers(owner),
    )
    req_id2 = res_c2.json()["id"]
    client.post(
        f"/api/v1/maintenance/{req_id2}/status",
        json={"status": "ACKNOWLEDGED"},
        headers=auth_headers(owner),
    )
    client.post(
        f"/api/v1/maintenance/{req_id2}/status",
        json={"status": "IN_PROGRESS"},
        headers=auth_headers(owner),
    )
    client.post(
        f"/api/v1/maintenance/{req_id2}/status",
        json={"status": "RESOLVED"},
        headers=auth_headers(owner),
    )
    client.post(
        f"/api/v1/maintenance/{req_id2}/status",
        json={"status": "CLOSED"},
        headers=auth_headers(owner),
    )

    res_cancel_closed = client.post(
        f"/api/v1/maintenance/{req_id2}/cancel", headers=auth_headers(owner)
    )
    assert res_cancel_closed.status_code == status.HTTP_409_CONFLICT


def test_idempotent_status_update(
    client: TestClient,
    setup_maintenance_data: MaintenanceData,
) -> None:
    owner, manager, prop, bld, unit, room, bed, t, tenancy, t_user = setup_maintenance_data

    res_c = client.post(
        "/api/v1/maintenance",
        json={"property_id": str(prop.id), "title": "Test idempotent", "description": "Desc"},
        headers=auth_headers(owner),
    )
    req_id = res_c.json()["id"]

    # Same status: returns 200 OK without errors
    res_same = client.post(
        f"/api/v1/maintenance/{req_id}/status",
        json={"status": "OPEN"},
        headers=auth_headers(owner),
    )
    assert res_same.status_code == status.HTTP_200_OK
    assert res_same.json()["status"] == "OPEN"


def test_cost_validation_negative_costs_rejected(
    client: TestClient,
    setup_maintenance_data: MaintenanceData,
) -> None:
    owner, manager, prop, bld, unit, room, bed, t, tenancy, t_user = setup_maintenance_data

    # Negative estimated cost
    res1 = client.post(
        "/api/v1/maintenance",
        json={
            "property_id": str(prop.id),
            "title": "Cost test",
            "description": "Desc",
            "estimated_cost": "-50.00",
        },
        headers=auth_headers(owner),
    )
    assert res1.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    # Negative actual cost
    res2 = client.post(
        "/api/v1/maintenance",
        json={
            "property_id": str(prop.id),
            "title": "Cost test",
            "description": "Desc",
            "actual_cost": "-100.00",
        },
        headers=auth_headers(owner),
    )
    assert res2.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


def test_hierarchy_validation_invalid_building_room_and_bed(
    db: Session,
    client: TestClient,
    setup_maintenance_data: MaintenanceData,
    other_owner_property: Property,
    other_owner_user: User,
) -> None:
    owner, manager, prop, bld, unit, room, bed, t, tenancy, t_user = setup_maintenance_data

    # 1. Building on other property
    other_bld = hierarchy_service.create_building(
        db, other_owner_user, other_owner_property.id, BuildingCreate(name="Other Tower")
    )
    res_bld = client.post(
        "/api/v1/maintenance",
        json={
            "property_id": str(prop.id),
            "building_id": str(other_bld.id),
            "title": "Bad Building",
            "description": "Desc",
        },
        headers=auth_headers(owner),
    )
    assert res_bld.status_code == status.HTTP_409_CONFLICT

    # 2. Room on other property
    other_room = hierarchy_service.create_room(
        db,
        other_owner_user,
        other_owner_property.id,
        RoomCreate(number="999R"),
    )
    res_room = client.post(
        "/api/v1/maintenance",
        json={
            "property_id": str(prop.id),
            "room_id": str(other_room.id),
            "title": "Bad Room",
            "description": "Desc",
        },
        headers=auth_headers(owner),
    )
    assert res_room.status_code == status.HTTP_409_CONFLICT

    # 3. Bed on other room/property
    other_bed = hierarchy_service.create_bed(
        db,
        other_owner_user,
        other_room.id,
        BedCreate(number="Bed X"),
    )
    res_bed = client.post(
        "/api/v1/maintenance",
        json={
            "property_id": str(prop.id),
            "bed_id": str(other_bed.id),
            "title": "Bad Bed",
            "description": "Desc",
        },
        headers=auth_headers(owner),
    )
    assert res_bed.status_code == status.HTTP_409_CONFLICT


def test_tenant_tenancy_mismatch_rejected(
    db: Session,
    client: TestClient,
    setup_maintenance_data: MaintenanceData,
) -> None:
    owner, manager, prop, bld, unit, room, bed, t, tenancy, t_user = setup_maintenance_data

    # Create another tenant
    t2 = tenant_service.create_tenant(
        db,
        owner,
        TenantCreate(
            first_name="Jane",
            last_name="Smith",
            email="jane.smith@example.com",
            phone="+91-9876500002",
        ),
    )

    # Attempt to link tenant t2 with tenancy of t1
    res = client.post(
        "/api/v1/maintenance",
        json={
            "property_id": str(prop.id),
            "tenant_id": str(t2.id),
            "tenancy_id": str(tenancy.id),
            "title": "Mismatch",
            "description": "Tenant does not match tenancy",
        },
        headers=auth_headers(owner),
    )
    assert res.status_code == status.HTTP_409_CONFLICT


def test_search_and_pagination(
    client: TestClient,
    setup_maintenance_data: MaintenanceData,
) -> None:
    owner, manager, prop, bld, unit, room, bed, t, tenancy, t_user = setup_maintenance_data

    # Create items with unique keywords
    client.post(
        "/api/v1/maintenance",
        json={
            "property_id": str(prop.id),
            "title": "KeywordAlpha problem",
            "description": "Detail about alpha",
        },
        headers=auth_headers(owner),
    )
    client.post(
        "/api/v1/maintenance",
        json={
            "property_id": str(prop.id),
            "title": "KeywordBeta problem",
            "description": "Detail about beta",
        },
        headers=auth_headers(owner),
    )

    # Search for alpha
    res_search = client.get("/api/v1/maintenance?search=KeywordAlpha", headers=auth_headers(owner))
    assert res_search.status_code == status.HTTP_200_OK
    assert len(res_search.json()["items"]) == 1
    assert "KeywordAlpha" in res_search.json()["items"][0]["title"]

    # Pagination: limit=1
    res_page = client.get("/api/v1/maintenance?page=1&limit=1", headers=auth_headers(owner))
    assert res_page.status_code == status.HTTP_200_OK
    assert len(res_page.json()["items"]) == 1
    assert res_page.json()["total"] >= 2
    assert res_page.json()["pages"] >= 2


def test_tenants_me_maintenance_endpoint(
    client: TestClient,
    setup_maintenance_data: MaintenanceData,
) -> None:
    owner, manager, prop, bld, unit, room, bed, t, tenancy, t_user = setup_maintenance_data

    # Tenant submits a request
    client.post(
        "/api/v1/maintenance",
        json={
            "property_id": str(prop.id),
            "title": "My personal tap issue",
            "description": "Drips all night",
        },
        headers=auth_headers(t_user),
    )

    # Tenant checks /tenants/me/maintenance
    res = client.get("/api/v1/tenants/me/maintenance", headers=auth_headers(t_user))
    assert res.status_code == status.HTTP_200_OK
    assert res.json()["total"] >= 1
    assert any("personal tap" in item["title"] for item in res.json()["items"])


def test_maintenance_update_fields_and_location(
    client: TestClient,
    setup_maintenance_data: MaintenanceData,
) -> None:
    owner, manager, prop, bld, unit, room, bed, t, tenancy, t_user = setup_maintenance_data

    # Create request
    res_c = client.post(
        "/api/v1/maintenance",
        json={"property_id": str(prop.id), "title": "Old Title", "description": "Old Desc"},
        headers=auth_headers(owner),
    )
    req_id = res_c.json()["id"]

    # Manager updates fields and location anchors
    res_up = client.patch(
        f"/api/v1/maintenance/{req_id}",
        json={
            "title": "Updated Title",
            "description": "Updated Description",
            "category": "GAS",
            "priority": "URGENT",
            "building_id": str(bld.id),
            "unit_id": str(unit.id),
            "room_id": str(room.id),
            "bed_id": str(bed.id),
            "estimated_cost": "1500.00",
        },
        headers=auth_headers(owner),
    )
    assert res_up.status_code == status.HTTP_200_OK
    data = res_up.json()
    assert data["title"] == "Updated Title"
    assert data["category"] == "GAS"
    assert data["priority"] == "URGENT"
    assert data["building_id"] == str(bld.id)
    assert data["bed_id"] == str(bed.id)


def test_maintenance_filters_and_household_subroute(
    db: Session,
    client: TestClient,
    setup_maintenance_data: MaintenanceData,
) -> None:
    from app.models.enums import HouseholdMembershipStatus
    from app.models.household import Household, HouseholdMembership

    owner, manager, prop, bld, unit, room, bed, t, tenancy, t_user = setup_maintenance_data

    # Create household
    hh = Household(property_id=prop.id, name="Apartment 101 Cohort", owner_id=owner.id)
    db.add(hh)
    db.commit()
    db.refresh(hh)

    mem = HouseholdMembership(
        household_id=hh.id,
        tenant_id=t.id,
        status=HouseholdMembershipStatus.ACTIVE,
    )
    db.add(mem)
    db.commit()

    # Create maintenance request with household_id
    res_c = client.post(
        "/api/v1/maintenance",
        json={
            "property_id": str(prop.id),
            "household_id": str(hh.id),
            "building_id": str(bld.id),
            "unit_id": str(unit.id),
            "room_id": str(room.id),
            "bed_id": str(bed.id),
            "title": "Household Common Area Issue",
            "description": "Microwave not spinning in shared kitchen",
            "category": "APPLIANCE",
            "priority": "LOW",
        },
        headers=auth_headers(owner),
    )
    assert res_c.status_code == status.HTTP_201_CREATED
    req_id = res_c.json()["id"]

    # Filter by household_id
    res_hh_filter = client.get(
        f"/api/v1/maintenance?household_id={hh.id}",
        headers=auth_headers(owner),
    )
    assert res_hh_filter.status_code == status.HTTP_200_OK
    assert len(res_hh_filter.json()["items"]) == 1

    # Filter by building_id, unit_id, room_id, bed_id, status, priority
    res_filters = client.get(
        f"/api/v1/maintenance?building_id={bld.id}&unit_id={unit.id}&room_id={room.id}&bed_id={bed.id}&status=OPEN&priority=LOW",
        headers=auth_headers(owner),
    )
    assert res_filters.status_code == status.HTTP_200_OK
    assert len(res_filters.json()["items"]) >= 1

    # Household subroute
    res_sub = client.get(
        f"/api/v1/households/{hh.id}/maintenance",
        headers=auth_headers(owner),
    )
    assert res_sub.status_code == status.HTTP_200_OK
    assert len(res_sub.json()["items"]) == 1

    # Tenant in household can access request detail
    res_t_access = client.get(f"/api/v1/maintenance/{req_id}", headers=auth_headers(t_user))
    assert res_t_access.status_code == status.HTTP_200_OK
