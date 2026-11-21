"""Building / Unit / Room / Bed service and hierarchy tree assembly.

Room and bed statuses like FULL / PARTIALLY_OCCUPIED / OCCUPIED are derived
from active tenancies (wired in Phase 4); until tenancies exist occupancy is
zero and callers never receive a client-supplied occupancy value.
"""

from __future__ import annotations

import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models import Bed, Building, Room, Unit, User
from app.schemas.common import validate_page
from app.schemas.property import (
    BedCreate,
    BedUpdate,
    BuildingCreate,
    BuildingUpdate,
    RoomCreate,
    RoomUpdate,
    UnitCreate,
    UnitUpdate,
)
from app.services.access import (
    require_bed_access,
    require_building_access,
    require_property_access,
    require_room_access,
    require_unit_access,
)
from app.services.errors import ConflictError, NotFoundError
from app.services.property_service import require_active_property

# Sentinel UUID used for NULL-safe equality in container uniqueness checks.
_NULL_UUID = uuid.UUID(int=0)


def _ensure_unique_room_number(
    db: Session,
    property_id: uuid.UUID,
    number: str,
    building_id: uuid.UUID | None,
    unit_id: uuid.UUID | None,
    *,
    exclude_room_id: uuid.UUID | None = None,
) -> None:
    """A room number must be unique within its container (property/building/unit).

    Implemented with NULL-safe COALESCE equality and case-insensitive/trimmed
    matching so property-level rooms (no building or unit) also collide correctly
    on SQLite and PostgreSQL.
    """
    clean_number = number.strip()
    b = func.coalesce(Room.building_id, _NULL_UUID)
    u = func.coalesce(Room.unit_id, _NULL_UUID)
    conditions = [
        Room.property_id == property_id,
        b == func.coalesce(building_id, _NULL_UUID),
        u == func.coalesce(unit_id, _NULL_UUID),
        func.lower(func.trim(Room.number)) == clean_number.lower(),
    ]
    if exclude_room_id is not None:
        conditions.append(Room.id != exclude_room_id)
    existing = db.scalar(select(Room.id).where(*conditions).limit(1))
    if existing is not None:
        raise ConflictError(
            f"A room with number '{clean_number}' already exists in this "
            "building/unit (or at the property level)."
        )


def _ensure_unique_unit_number(
    db: Session,
    property_id: uuid.UUID,
    number: str,
    building_id: uuid.UUID | None,
    *,
    exclude_unit_id: uuid.UUID | None = None,
) -> None:
    clean_number = number.strip()
    b = func.coalesce(Unit.building_id, _NULL_UUID)
    conditions = [
        Unit.property_id == property_id,
        b == func.coalesce(building_id, _NULL_UUID),
        func.lower(func.trim(Unit.number)) == clean_number.lower(),
    ]
    if exclude_unit_id is not None:
        conditions.append(Unit.id != exclude_unit_id)
    existing = db.scalar(select(Unit.id).where(*conditions).limit(1))
    if existing is not None:
        raise ConflictError(
            f"A unit with number '{clean_number}' already exists in this property/building."
        )


# ---------------------------------------------------------------------------
# Buildings
# ---------------------------------------------------------------------------


def list_buildings(db: Session, user: User, property_id: uuid.UUID) -> list[Building]:
    require_property_access(property_id, user, db)
    return list(
        db.scalars(
            select(Building).where(Building.property_id == property_id).order_by(Building.name)
        ).all()
    )


def get_building(db: Session, user: User, building_id: uuid.UUID) -> Building:
    return require_building_access(building_id, user, db)


def create_building(
    db: Session, user: User, property_id: uuid.UUID, data: BuildingCreate
) -> Building:
    require_active_property(db, user, property_id)
    building = Building(property_id=property_id, name=data.name, description=data.description)
    db.add(building)
    db.commit()
    db.refresh(building)
    return building


def update_building(
    db: Session, user: User, building_id: uuid.UUID, data: BuildingUpdate
) -> Building:
    building = require_building_access(building_id, user, db)
    updates = data.model_dump(exclude_unset=True)
    if "name" in updates and updates["name"].strip():
        duplicate = db.scalar(
            select(Building.id)
            .where(
                Building.property_id == building.property_id,
                Building.name == updates["name"].strip(),
                Building.id != building.id,
            )
            .limit(1)
        )
        if duplicate is not None:
            raise ConflictError(
                f"A building with name '{updates['name'].strip()}' already exists in this property."
            )
    for field, value in updates.items():
        setattr(building, field, value)
    db.commit()
    db.refresh(building)
    return building


def delete_building(db: Session, user: User, building_id: uuid.UUID) -> None:
    """Delete a building; refused while it still contains rooms or units."""
    building = require_building_access(building_id, user, db)
    room_count = db.scalar(
        select(func.count()).select_from(Room).where(Room.building_id == building.id)
    )
    unit_count = db.scalar(
        select(func.count()).select_from(Unit).where(Unit.building_id == building.id)
    )
    if (room_count or 0) > 0 or (unit_count or 0) > 0:
        raise ConflictError(
            "This building still contains rooms or units. Move or remove them "
            "before deleting it (deleting would destroy future financial history)."
        )
    db.delete(building)
    db.commit()


# ---------------------------------------------------------------------------
# Units
# ---------------------------------------------------------------------------


def list_units(
    db: Session, user: User, property_id: uuid.UUID, building_id: uuid.UUID | None = None
) -> list[Unit]:
    require_property_access(property_id, user, db)
    conditions = [Unit.property_id == property_id]
    if building_id is not None:
        conditions.append(Unit.building_id == building_id)
    return list(db.scalars(select(Unit).where(*conditions).order_by(Unit.number)).all())


def get_unit(db: Session, user: User, unit_id: uuid.UUID) -> Unit:
    return require_unit_access(unit_id, user, db)


def create_unit(
    db: Session,
    user: User,
    property_id: uuid.UUID,
    data: UnitCreate,
    building_id: uuid.UUID | None = None,
) -> Unit:
    require_active_property(db, user, property_id)
    if building_id is not None:
        building = require_building_access(building_id, user, db)
        if building.property_id != property_id:
            raise NotFoundError("The building does not belong to this property.")
    _ensure_unique_unit_number(db, property_id, data.number, building_id)
    unit = Unit(
        property_id=property_id,
        building_id=building_id,
        number=data.number,
        name=data.name,
        floor=data.floor,
    )
    db.add(unit)
    db.commit()
    db.refresh(unit)
    return unit


def update_unit(db: Session, user: User, unit_id: uuid.UUID, data: UnitUpdate) -> Unit:
    unit = require_unit_access(unit_id, user, db)
    updates = data.model_dump(exclude_unset=True)
    if "number" in updates and updates["number"] is not None:
        clean_number = updates["number"].strip()
        _ensure_unique_unit_number(
            db, unit.property_id, clean_number, unit.building_id, exclude_unit_id=unit.id
        )
        updates["number"] = clean_number
    for field, value in updates.items():
        setattr(unit, field, value)
    db.commit()
    db.refresh(unit)
    return unit


def delete_unit(db: Session, user: User, unit_id: uuid.UUID) -> None:
    unit = require_unit_access(unit_id, user, db)
    room_count = db.scalar(select(func.count()).select_from(Room).where(Room.unit_id == unit.id))
    if (room_count or 0) > 0:
        raise ConflictError(
            "This unit still contains rooms. Move or remove them before "
            "deleting the unit (deleting would destroy financial history)."
        )
    db.delete(unit)
    db.commit()


# ---------------------------------------------------------------------------
# Rooms
# ---------------------------------------------------------------------------


def list_rooms(
    db: Session,
    user: User,
    page: int,
    limit: int,
    *,
    property_id: uuid.UUID | None = None,
    building_id: uuid.UUID | None = None,
    unit_id: uuid.UUID | None = None,
    status: str | None = None,
    room_type: str | None = None,
    search: str | None = None,
) -> tuple[list[Room], int]:
    """List rooms the user may manage, optionally filtered by location/status."""
    page, limit = validate_page(page, limit)

    from app.models import Property, PropertyManager
    from app.services.access import is_admin

    owned_ids = select(Property.id).where(Property.owner_id == user.id)
    managed_ids = select(PropertyManager.property_id).where(PropertyManager.user_id == user.id)
    scope = (
        or_(
            Room.property_id.in_(owned_ids),
            Room.property_id.in_(managed_ids),
        )
        if not is_admin(user)
        else None
    )


    if property_id is not None:
        require_property_access(property_id, user, db)
    if building_id is not None:
        require_building_access(building_id, user, db)
    if unit_id is not None:
        require_unit_access(unit_id, user, db)

    conditions = []
    if scope is not None:
        conditions.append(scope)
    if property_id is not None:
        conditions.append(Room.property_id == property_id)
    if building_id is not None:
        conditions.append(Room.building_id == building_id)
    if unit_id is not None:
        conditions.append(Room.unit_id == unit_id)
    if status:
        conditions.append(Room.status == status.upper())
    if room_type:
        conditions.append(Room.room_type == room_type.upper())
    if search:
        conditions.append(
            or_(Room.number.ilike(f"%{search.strip()}%"), Room.name.ilike(f"%{search.strip()}%"))
        )

    query = select(Room).where(*conditions).order_by(Room.created_at.desc())
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rooms = list(db.scalars(query.offset((page - 1) * limit).limit(limit)).all())
    return rooms, total


def get_room(db: Session, user: User, room_id: uuid.UUID) -> Room:
    return require_room_access(room_id, user, db)


def create_room(
    db: Session,
    user: User,
    property_id: uuid.UUID,
    data: RoomCreate,
    *,
    building_id: uuid.UUID | None = None,
    unit_id: uuid.UUID | None = None,
) -> Room:
    """Create a room under a property, building or unit (exactly one anchor)."""
    require_active_property(db, user, property_id)

    if building_id is not None:
        building = require_building_access(building_id, user, db)
        if building.property_id != property_id:
            raise NotFoundError("The building does not belong to this property.")
    if unit_id is not None:
        unit = require_unit_access(unit_id, user, db)
        if unit.property_id != property_id:
            raise NotFoundError("The unit does not belong to this property.")
    if building_id is not None and unit_id is not None:
        raise ConflictError("A room cannot belong to both a building and a unit.")

    _ensure_unique_room_number(db, property_id, data.number, building_id, unit_id)

    room = Room(
        property_id=property_id,
        building_id=building_id,
        unit_id=unit_id,
        number=data.number,
        name=data.name,
        room_type=data.room_type,
        capacity=data.capacity,
        monthly_rent=data.monthly_rent,
        deposit_amount=data.deposit_amount,
        amenities=data.amenities,
        status=data.status,
        notes=data.notes,
    )
    db.add(room)
    db.commit()
    db.refresh(room)
    return room


def update_room(db: Session, user: User, room_id: uuid.UUID, data: RoomUpdate) -> Room:
    room = require_room_access(room_id, user, db)
    updates = data.model_dump(exclude_unset=True)
    if "number" in updates and updates["number"] is not None:
        clean_number = updates["number"].strip()
        _ensure_unique_room_number(
            db,
            room.property_id,
            clean_number,
            room.building_id,
            room.unit_id,
            exclude_room_id=room.id,
        )
        updates["number"] = clean_number
    for field, value in updates.items():
        setattr(room, field, value)
    db.commit()
    db.refresh(room)
    return room


def delete_room(db: Session, user: User, room_id: uuid.UUID) -> None:
    room = require_room_access(room_id, user, db)
    bed_count = db.scalar(select(func.count()).select_from(Bed).where(Bed.room_id == room.id))
    if (bed_count or 0) > 0:
        raise ConflictError(
            "This room still contains beds. Remove them before deleting the "
            "room (deleting would destroy financial history)."
        )
    db.delete(room)
    db.commit()


def get_room_occupancy(db: Session, room_id: uuid.UUID) -> int:
    """Count the active occupants of a room.

    Occupancy is derived from active tenancy records — never from a stored or
    client-supplied number. Tenancy records arrive in Phase 4; until the
    tenancy table exists the count is correctly zero.
    """
    return 0


# ---------------------------------------------------------------------------
# Beds
# ---------------------------------------------------------------------------


def list_beds(db: Session, user: User, room_id: uuid.UUID) -> list[Bed]:
    require_room_access(room_id, user, db)
    return list(db.scalars(select(Bed).where(Bed.room_id == room_id).order_by(Bed.number)).all())


def get_bed(db: Session, user: User, bed_id: uuid.UUID) -> Bed:
    return require_bed_access(bed_id, user, db)


def create_bed(db: Session, user: User, room_id: uuid.UUID, data: BedCreate) -> Bed:
    room = require_room_access(room_id, user, db)
    bed_count = db.scalar(select(func.count()).select_from(Bed).where(Bed.room_id == room.id))
    if (bed_count or 0) >= room.capacity:
        raise ConflictError(
            "This room already has as many beds as its configured capacity "
            f"({room.capacity}). Increase the room capacity to add more beds."
        )
    clean_number = data.number.strip()
    duplicate = db.scalar(
        select(Bed.id)
        .where(
            Bed.room_id == room.id,
            func.lower(func.trim(Bed.number)) == clean_number.lower(),
        )
        .limit(1)
    )
    if duplicate is not None:
        raise ConflictError(f"A bed with number '{clean_number}' already exists in this room.")
    bed = Bed(
        room_id=room.id,
        property_id=room.property_id,
        number=clean_number,
        bed_type=data.bed_type,
        rent_amount=data.rent_amount,
    )
    db.add(bed)
    db.commit()
    db.refresh(bed)
    return bed


def update_bed(db: Session, user: User, bed_id: uuid.UUID, data: BedUpdate) -> Bed:
    bed = require_bed_access(bed_id, user, db)
    updates = data.model_dump(exclude_unset=True)
    if "number" in updates and updates["number"] is not None:
        clean_number = updates["number"].strip()
        duplicate = db.scalar(
            select(Bed.id)
            .where(
                Bed.room_id == bed.room_id,
                func.lower(func.trim(Bed.number)) == clean_number.lower(),
                Bed.id != bed.id,
            )
            .limit(1)
        )
        if duplicate is not None:
            raise ConflictError(
                f"A bed with number '{clean_number}' already exists in this room."
            )
        updates["number"] = clean_number
    for field, value in updates.items():
        setattr(bed, field, value)
    db.commit()
    db.refresh(bed)
    return bed


def delete_bed(db: Session, user: User, bed_id: uuid.UUID) -> None:
    bed = require_bed_access(bed_id, user, db)
    db.delete(bed)
    db.commit()


# ---------------------------------------------------------------------------
# Hierarchy tree
# ---------------------------------------------------------------------------


def get_property_tree(db: Session, user: User, property_id: uuid.UUID) -> dict:
    """Assemble the full hierarchy for a property (frontend navigation)."""
    property = require_property_access(property_id, user, db)

    buildings = db.scalars(
        select(Building).where(Building.property_id == property.id).order_by(Building.name)
    ).all()
    units = db.scalars(
        select(Unit).where(Unit.property_id == property.id).order_by(Unit.number)
    ).all()
    rooms = db.scalars(
        select(Room)
        .where(Room.property_id == property.id)
        .options(selectinload(Room.beds))
        .order_by(Room.number)
    ).all()

    building_nodes = {b.id: _building_node(b) for b in buildings}
    unit_nodes = {u.id: _unit_node(u) for u in units}

    # Rooms sitting directly under: unit > building > property preferred order.
    for room in rooms:
        node = _room_node(room)
        if room.unit_id is not None and room.unit_id in unit_nodes:
            unit_nodes[room.unit_id]["rooms"].append(node)
        elif room.building_id is not None and room.building_id in building_nodes:
            building_nodes[room.building_id]["rooms"].append(node)

    # Units sitting under a building.
    for unit in units:
        if unit.building_id is not None and unit.building_id in building_nodes:
            building_nodes[unit.building_id]["units"].append(unit_nodes[unit.id])

    top_level_units = [unit_nodes[u.id] for u in units if u.building_id is None]
    top_level_rooms = [_room_node(r) for r in rooms if r.unit_id is None and r.building_id is None]

    total_buildings = len(buildings)
    total_units = len(units)
    total_rooms = len(rooms)
    total_beds = sum(len(r.beds) for r in rooms)

    return {
        "id": property.id,
        "name": property.name,
        "property_type": property.property_type,
        "status": property.status,
        "currency": property.currency,
        "city": property.city,
        "buildings": list(building_nodes.values()),
        "units": top_level_units,
        "rooms": top_level_rooms,
        "total_buildings": total_buildings,
        "total_units": total_units,
        "total_rooms": total_rooms,
        "total_beds": total_beds,
    }


def _building_node(building: Building) -> dict:
    return {
        "id": building.id,
        "name": building.name,
        "description": building.description,
        "units": [],
        "rooms": [],
    }


def _unit_node(unit: Unit) -> dict:
    return {
        "id": unit.id,
        "number": unit.number,
        "name": unit.name,
        "floor": unit.floor,
        "rooms": [],
    }


def _room_node(room: Room) -> dict:
    return {
        "id": room.id,
        "number": room.number,
        "name": room.name,
        "room_type": room.room_type,
        "capacity": room.capacity,
        "monthly_rent": room.monthly_rent,
        "deposit_amount": room.deposit_amount,
        "status": room.status,
        "occupied_count": 0,
        "beds": [
            {
                "id": b.id,
                "number": b.number,
                "bed_type": b.bed_type,
                "rent_amount": b.rent_amount,
                "status": b.status,
            }
            for b in room.beds
        ],
    }
