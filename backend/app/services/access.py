"""Authorization helpers for resource access.

Every hierarchy node (property, building, unit, room, bed) carries a
``property_id``; access checks resolve the node's property and verify the
current user owns it, manages it, or is a platform admin.

Unauthorized access returns 404 (not 403) so the existence of another user's
resource is never revealed (anti-enumeration / IDOR defence).
"""

from __future__ import annotations

import uuid

from fastapi import Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models import (
    Bed,
    Building,
    Property,
    PropertyManager,
    Room,
    Unit,
    User,
)

MANAGE_ROLES = ("admin", "property_owner", "property_manager")


class AccessError(HTTPException):
    def __init__(self, message: str = "Resource not found") -> None:
        super().__init__(status_code=status.HTTP_404_NOT_FOUND, detail=message)


def is_admin(user: User) -> bool:
    return user.has_role("admin")


def can_manage_property(db: Session, user: User, property: Property) -> bool:
    """True when the user owns, manages, or is admin over the property."""
    if is_admin(user):
        return True
    if user.id == property.owner_id:
        return True
    manager = db.scalar(
        select(PropertyManager).where(
            PropertyManager.property_id == property.id,
            PropertyManager.user_id == user.id,
        )
    )
    return manager is not None


def require_property_access(
    property_id: uuid.UUID,
    user: User,
    db: Session,
) -> Property:
    """Return the property, or raise 404 when missing or unauthorized."""
    property = db.get(Property, property_id)
    if property is None or not can_manage_property(db, user, property):
        raise AccessError()
    return property


def require_building_access(building_id: uuid.UUID, user: User, db: Session) -> Building:
    building = db.get(Building, building_id)
    if building is None:
        raise AccessError()
    require_property_access(building.property_id, user, db)
    return building


def require_unit_access(unit_id: uuid.UUID, user: User, db: Session) -> Unit:
    unit = db.get(Unit, unit_id)
    if unit is None:
        raise AccessError()
    require_property_access(unit.property_id, user, db)
    return unit


def require_room_access(room_id: uuid.UUID, user: User, db: Session) -> Room:
    room = db.get(Room, room_id)
    if room is None:
        raise AccessError()
    require_property_access(room.property_id, user, db)
    return room


def require_bed_access(bed_id: uuid.UUID, user: User, db: Session) -> Bed:
    bed = db.get(Bed, bed_id)
    if bed is None:
        raise AccessError()
    require_property_access(bed.property_id, user, db)
    return bed


def get_manage_scope(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> tuple[User, Session]:
    """Dependency bundling the authenticated user + db for property endpoints."""
    return user, db

