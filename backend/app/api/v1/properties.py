"""Property hierarchy API routes (properties → buildings/units → rooms → beds).

Roles: platform admins, property owners and property managers. Ownership and
manager assignment are verified in the service layer for every request; a
tenant role receives 403 before reaching any handler.
"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_workspace_context, require_roles
from app.models import Building, Property, Room, Unit, User, Workspace
from app.schemas.common import Message
from app.schemas.property import (
    BedCreate,
    BedOut,
    BedUpdate,
    BuildingCreate,
    BuildingOut,
    BuildingUpdate,
    ManagerAssign,
    PropertyCreate,
    PropertyOut,
    PropertyTree,
    PropertyUpdate,
    RoomCreate,
    RoomOut,
    RoomUpdate,
    UnitCreate,
    UnitOut,
    UnitUpdate,
)
from app.services import hierarchy_service, property_service

router = APIRouter(tags=["Properties"])

MANAGE_ROLES = ("admin", "property_owner", "property_manager")
_manage_guard = require_roles(*MANAGE_ROLES)


def _to_room_out(db: Session, room: Room) -> RoomOut:
    occupied = 0  # derived from active tenancies (Phase 4)
    out = RoomOut.model_validate(room)
    return out.model_copy(
        update={
            "beds_count": len(room.beds),
            "occupied_count": occupied,
            "vacant_count": room.capacity - occupied,
        }
    )


def _to_property_out(db: Session, property: Property) -> PropertyOut:
    out = PropertyOut.model_validate(property)
    return out.model_copy(update=property_service._property_counts(db, property))



# ---------------------------------------------------------------------------
# Properties
# ---------------------------------------------------------------------------


@router.get(
    "/properties",
    response_model=dict,
    summary="List properties the user can manage",
)
def list_properties(
    page: int = Query(1, ge=1),
    limit: int = Query(25, ge=1, le=100),
    search: str | None = None,
    status: str | None = Query(None, pattern="^(ACTIVE|INACTIVE|ARCHIVED)$"),
    property_type: str | None = Query(
        None, pattern="^(APARTMENT|HOUSE|PG|HOSTEL|SHARED_HOUSE|OTHER)$"
    ),
    city: str | None = None,

    current_user: User = Depends(_manage_guard),
    workspace_ctx: tuple[Workspace, str, bool] = Depends(get_workspace_context),
    db: Session = Depends(get_db),
) -> dict:
    ws, _, _ = workspace_ctx
    rows, total = property_service.list_properties(
        db, current_user, page, limit,
        workspace_id=ws.id if ws else None,
        search=search, status=status,
        property_type=property_type, city=city,
    )
    items = [_to_property_out(db, p) for p in rows]
    from app.schemas.common import PaginationMeta

    return {
        "data": items,
        "meta": PaginationMeta.build(page, limit, total).model_dump(),
    }


@router.post(
    "/properties",
    response_model=PropertyOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a property",
)
def create_property(
    data: PropertyCreate,
    current_user: User = Depends(_manage_guard),
    workspace_ctx: tuple[Workspace, str, bool] = Depends(get_workspace_context),
    db: Session = Depends(get_db),
) -> PropertyOut:
    ws, _, is_support = workspace_ctx
    if is_support:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Support session is in read-only mode; property mutations are forbidden.",
        )
    property = property_service.create_property(
        db, current_user, data, workspace_id=ws.id if ws else None
    )
    return _to_property_out(db, property)


@router.get(
    "/properties/{property_id}",
    response_model=PropertyOut,
    summary="Get a property with structure counts",
)
def get_property(
    property_id: uuid.UUID,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> PropertyOut:
    property = property_service.get_property(db, current_user, property_id)
    return _to_property_out(db, property)


@router.patch(
    "/properties/{property_id}",
    response_model=PropertyOut,
    summary="Update a property",
)
def update_property(
    property_id: uuid.UUID,
    data: PropertyUpdate,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> PropertyOut:
    property = property_service.update_property(db, current_user, property_id, data)
    return _to_property_out(db, property)


@router.post(
    "/properties/{property_id}/archive",
    response_model=PropertyOut,
    summary="Archive (soft-delete) a property",
)
def archive_property(
    property_id: uuid.UUID,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> PropertyOut:
    property = property_service.archive_property(db, current_user, property_id)
    return _to_property_out(db, property)


@router.delete(
    "/properties/{property_id}",
    response_model=Message,
    summary="Permanently delete an empty property",
)
def delete_property(
    property_id: uuid.UUID,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> Message:
    property_service.delete_property(db, current_user, property_id)
    return Message(message="Property deleted")


# ---------------------------------------------------------------------------
# Buildings
# ---------------------------------------------------------------------------


@router.get(
    "/properties/{property_id}/buildings",
    response_model=list[BuildingOut],
    summary="List buildings of a property",
)
def list_property_buildings(
    property_id: uuid.UUID,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> list[BuildingOut]:
    buildings = hierarchy_service.list_buildings(db, current_user, property_id)
    return [_enrich_building(db, b) for b in buildings]


@router.post(
    "/properties/{property_id}/buildings",
    response_model=BuildingOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a building/floor/block in a property",
)
def create_property_building(
    property_id: uuid.UUID,
    data: BuildingCreate,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> BuildingOut:
    building = hierarchy_service.create_building(db, current_user, property_id, data)
    return _enrich_building(db, building)


@router.get(
    "/buildings/{building_id}",
    response_model=BuildingOut,
    summary="Get a building",
)
def get_building(
    building_id: uuid.UUID,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> BuildingOut:
    return _enrich_building(db, hierarchy_service.get_building(db, current_user, building_id))


@router.patch(
    "/buildings/{building_id}",
    response_model=BuildingOut,
    summary="Update a building",
)
def update_building(
    building_id: uuid.UUID,
    data: BuildingUpdate,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> BuildingOut:
    building = hierarchy_service.update_building(db, current_user, building_id, data)
    return _enrich_building(db, building)


@router.delete(
    "/buildings/{building_id}",
    response_model=Message,
    summary="Delete an empty building",
)
def delete_building(
    building_id: uuid.UUID,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> Message:
    hierarchy_service.delete_building(db, current_user, building_id)
    return Message(message="Building deleted")


# ---------------------------------------------------------------------------
# Units
# ---------------------------------------------------------------------------


@router.get(
    "/properties/{property_id}/units",
    response_model=list[UnitOut],
    summary="List units of a property",
)
def list_property_units(
    property_id: uuid.UUID,
    building_id: uuid.UUID | None = None,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> list[UnitOut]:
    units = hierarchy_service.list_units(
        db, current_user, property_id, building_id=building_id
    )
    return [_enrich_unit(db, u) for u in units]


@router.post(
    "/properties/{property_id}/units",
    response_model=UnitOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create an apartment-style unit under a property",
)
def create_property_unit(
    property_id: uuid.UUID,
    data: UnitCreate,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> UnitOut:
    unit = hierarchy_service.create_unit(db, current_user, property_id, data)
    return _enrich_unit(db, unit)


@router.get(
    "/buildings/{building_id}/units",
    response_model=list[UnitOut],
    summary="List units within a building",
)
def list_building_units(
    building_id: uuid.UUID,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> list[UnitOut]:
    building = hierarchy_service.get_building(db, current_user, building_id)
    units = hierarchy_service.list_units(
        db, current_user, building.property_id, building_id=building_id
    )
    return [_enrich_unit(db, u) for u in units]


@router.post(
    "/buildings/{building_id}/units",
    response_model=UnitOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a unit within a building",
)
def create_building_unit(
    building_id: uuid.UUID,
    data: UnitCreate,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> UnitOut:
    building = hierarchy_service.get_building(db, current_user, building_id)
    unit = hierarchy_service.create_unit(
        db, current_user, building.property_id, data, building_id=building_id
    )
    return _enrich_unit(db, unit)


@router.get("/units/{unit_id}", response_model=UnitOut, summary="Get a unit")
def get_unit(
    unit_id: uuid.UUID,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> UnitOut:
    return _enrich_unit(db, hierarchy_service.get_unit(db, current_user, unit_id))


@router.patch("/units/{unit_id}", response_model=UnitOut, summary="Update a unit")
def update_unit(
    unit_id: uuid.UUID,
    data: UnitUpdate,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> UnitOut:
    unit = hierarchy_service.update_unit(db, current_user, unit_id, data)
    return _enrich_unit(db, unit)


@router.delete("/units/{unit_id}", response_model=Message, summary="Delete an empty unit")
def delete_unit(
    unit_id: uuid.UUID,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> Message:
    hierarchy_service.delete_unit(db, current_user, unit_id)
    return Message(message="Unit deleted")


# ---------------------------------------------------------------------------
# Rooms
# ---------------------------------------------------------------------------


@router.get(
    "/rooms",
    response_model=dict,
    summary="List rooms across managed properties (filters available)",
)
def list_rooms(
    page: int = Query(1, ge=1),
    limit: int = Query(25, ge=1, le=100),
    property_id: uuid.UUID | None = None,
    building_id: uuid.UUID | None = None,
    unit_id: uuid.UUID | None = None,
    status: str | None = Query(
        None, pattern="^(AVAILABLE|PARTIALLY_OCCUPIED|FULL|MAINTENANCE|INACTIVE)$"
    ),
    room_type: str | None = None,

    search: str | None = None,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> dict:
    rows, total = hierarchy_service.list_rooms(
        db, current_user, page, limit,
        property_id=property_id, building_id=building_id, unit_id=unit_id,
        status=status, room_type=room_type, search=search,
    )
    from app.schemas.common import PaginationMeta

    return {
        "data": [_to_room_out(db, r) for r in rows],
        "meta": PaginationMeta.build(page, limit, total).model_dump(),
    }


@router.get(
    "/properties/{property_id}/rooms",
    response_model=list[RoomOut],
    summary="List rooms of a property",
)
def list_property_rooms(
    property_id: uuid.UUID,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> list[RoomOut]:
    rows, _ = hierarchy_service.list_rooms(db, current_user, 1, 100, property_id=property_id)
    return [_to_room_out(db, r) for r in rows]


@router.post(
    "/properties/{property_id}/rooms",
    response_model=RoomOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a room directly under a property",
)
def create_property_room(
    property_id: uuid.UUID,
    data: RoomCreate,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> RoomOut:
    room = hierarchy_service.create_room(
        db, current_user, property_id, data,
        building_id=data.building_id, unit_id=data.unit_id,
    )
    return _to_room_out(db, room)


@router.get(
    "/buildings/{building_id}/rooms",
    response_model=list[RoomOut],
    summary="List rooms within a building",
)
def list_building_rooms(
    building_id: uuid.UUID,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> list[RoomOut]:
    rows, _ = hierarchy_service.list_rooms(db, current_user, 1, 100, building_id=building_id)
    return [_to_room_out(db, r) for r in rows]


@router.post(
    "/buildings/{building_id}/rooms",
    response_model=RoomOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a room within a building",
)
def create_building_room(
    building_id: uuid.UUID,
    data: RoomCreate,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> RoomOut:
    building = hierarchy_service.get_building(db, current_user, building_id)
    room = hierarchy_service.create_room(
        db, current_user, building.property_id, data, building_id=building_id
    )
    return _to_room_out(db, room)


@router.get(
    "/units/{unit_id}/rooms",
    response_model=list[RoomOut],
    summary="List rooms within a unit",
)
def list_unit_rooms(
    unit_id: uuid.UUID,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> list[RoomOut]:
    rows, _ = hierarchy_service.list_rooms(db, current_user, 1, 100, unit_id=unit_id)
    return [_to_room_out(db, r) for r in rows]


@router.post(
    "/units/{unit_id}/rooms",
    response_model=RoomOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a room within a unit (apartment style)",
)
def create_unit_room(
    unit_id: uuid.UUID,
    data: RoomCreate,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> RoomOut:
    unit = hierarchy_service.get_unit(db, current_user, unit_id)
    room = hierarchy_service.create_room(
        db, current_user, unit.property_id, data, unit_id=unit_id
    )
    return _to_room_out(db, room)


@router.get("/rooms/{room_id}", response_model=RoomOut, summary="Get a room")
def get_room(
    room_id: uuid.UUID,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> RoomOut:
    room = hierarchy_service.get_room(db, current_user, room_id)
    return _to_room_out(db, room)


@router.patch("/rooms/{room_id}", response_model=RoomOut, summary="Update a room")
def update_room(
    room_id: uuid.UUID,
    data: RoomUpdate,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> RoomOut:
    room = hierarchy_service.update_room(db, current_user, room_id, data)
    return _to_room_out(db, room)


@router.delete("/rooms/{room_id}", response_model=Message, summary="Delete an empty room")
def delete_room(
    room_id: uuid.UUID,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> Message:
    hierarchy_service.delete_room(db, current_user, room_id)
    return Message(message="Room deleted")


# ---------------------------------------------------------------------------
# Beds
# ---------------------------------------------------------------------------


@router.get(
    "/rooms/{room_id}/beds",
    response_model=list[BedOut],
    summary="List beds within a room",
)
def list_room_beds(
    room_id: uuid.UUID,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> list[BedOut]:
    beds = hierarchy_service.list_beds(db, current_user, room_id)
    return [BedOut.model_validate(b) for b in beds]


@router.post(
    "/rooms/{room_id}/beds",
    response_model=BedOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a bed within a room",
)
def create_room_bed(
    room_id: uuid.UUID,
    data: BedCreate,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> BedOut:
    bed = hierarchy_service.create_bed(db, current_user, room_id, data)
    return BedOut.model_validate(bed)


@router.patch("/beds/{bed_id}", response_model=BedOut, summary="Update a bed")
def update_bed(
    bed_id: uuid.UUID,
    data: BedUpdate,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> BedOut:
    bed = hierarchy_service.update_bed(db, current_user, bed_id, data)
    return BedOut.model_validate(bed)


@router.delete("/beds/{bed_id}", response_model=Message, summary="Delete a bed")
def delete_bed(
    bed_id: uuid.UUID,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> Message:
    hierarchy_service.delete_bed(db, current_user, bed_id)
    return Message(message="Bed deleted")


# ---------------------------------------------------------------------------
# Managers + tree
# ---------------------------------------------------------------------------


@router.post(
    "/properties/{property_id}/managers",
    response_model=Message,
    summary="Assign a manager to a property (owner/admin only)",
)
def assign_manager(
    property_id: uuid.UUID,
    body: ManagerAssign,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> Message:
    property_service.assign_manager(db, current_user, property_id, body.user_id)
    return Message(message="Manager assigned")


@router.delete(
    "/properties/{property_id}/managers/{user_id}",
    response_model=Message,
    summary="Remove a manager from a property (owner/admin only)",
)
def remove_manager(
    property_id: uuid.UUID,
    user_id: uuid.UUID,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> Message:
    property_service.remove_manager(db, current_user, property_id, user_id)
    return Message(message="Manager removed")


@router.get(
    "/properties/{property_id}/tree",
    response_model=PropertyTree,
    summary="Full property hierarchy (buildings/units/rooms/beds)",
)
def property_tree(
    property_id: uuid.UUID,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> dict:
    return hierarchy_service.get_property_tree(db, current_user, property_id)


# ---------------------------------------------------------------------------
# Enrichment helpers
# ---------------------------------------------------------------------------


def _enrich_building(db: Session, building: Building) -> BuildingOut:
    rooms_count = db.scalar(
        select(func.count()).select_from(Room).where(Room.building_id == building.id)
    )
    units_count = db.scalar(
        select(func.count()).select_from(Unit).where(Unit.building_id == building.id)
    )
    out = BuildingOut.model_validate(building)
    return out.model_copy(
        update={"rooms_count": rooms_count or 0, "units_count": units_count or 0}
    )


def _enrich_unit(db: Session, unit: Unit) -> UnitOut:
    rooms_count = db.scalar(
        select(func.count()).select_from(Room).where(Room.unit_id == unit.id)
    )
    out = UnitOut.model_validate(unit)
    return out.model_copy(update={"rooms_count": rooms_count or 0})
