"""Property service: CRUD, archival and manager assignment.

All functions take the authenticated ``user`` and enforce ownership/manager
scope; this is the single enforcement point so routes can never bypass it.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from app.models import (
    Bed,
    Building,
    Property,
    PropertyManager,
    Room,
    Unit,
    User,
)
from app.models.enums import PropertyStatus
from app.schemas.common import validate_page
from app.schemas.property import PropertyCreate, PropertyUpdate
from app.services.access import is_admin, require_property_access
from app.services.errors import ConflictError, DomainError, NotFoundError


def _property_counts(db: Session, property: Property) -> dict[str, int]:
    """Count rooms/beds/buildings/units for a property (one query set)."""
    rooms = db.scalar(select(func.count()).select_from(Room).where(Room.property_id == property.id))
    beds = db.scalar(select(func.count()).select_from(Bed).where(Bed.property_id == property.id))
    buildings = db.scalar(
        select(func.count()).select_from(Building).where(Building.property_id == property.id)
    )
    units = db.scalar(select(func.count()).select_from(Unit).where(Unit.property_id == property.id))
    return {
        "rooms_count": rooms or 0,
        "beds_count": beds or 0,
        "buildings_count": buildings or 0,
        "units_count": units or 0,
    }


def list_properties(
    db: Session,
    user: User,
    page: int,
    limit: int,
    *,
    workspace_id: uuid.UUID | None = None,
    search: str | None = None,
    status: str | None = None,
    property_type: str | None = None,
    city: str | None = None,
) -> tuple[list[Property], int]:
    """List properties the user may manage (owned, managed, or admin)."""
    page, limit = validate_page(page, limit)

    conditions: list[ColumnElement[bool]] = []
    if workspace_id is not None:
        # Match current workspace, or legacy properties owned by the user
        # before workspace assignment
        conditions.append(
            (Property.workspace_id == workspace_id)
            | (Property.workspace_id.is_(None) & (Property.owner_id == user.id))
        )

    if not is_admin(user):
        owned = Property.owner_id == user.id
        managed = Property.id.in_(
            select(PropertyManager.property_id).where(PropertyManager.user_id == user.id)
        )
        conditions.append(owned | managed)
    if search:
        conditions.append(Property.name.ilike(f"%{search.strip()}%"))
    if status:
        conditions.append(Property.status == status.upper())
    if property_type:
        conditions.append(Property.property_type == property_type.upper())
    if city:
        conditions.append(Property.city.ilike(f"%{city.strip()}%"))

    query = select(Property).where(*conditions).order_by(Property.created_at.desc())
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = list(db.scalars(query.offset((page - 1) * limit).limit(limit)).all())
    return rows, total


def create_property(
    db: Session,
    user: User,
    data: PropertyCreate,
    workspace_id: uuid.UUID | None = None,
) -> Property:
    if workspace_id is None:
        from app.services.workspace_service import get_or_create_default_workspace
        ws = get_or_create_default_workspace(db, user)
        workspace_id = ws.id

    property = Property(
        workspace_id=workspace_id,
        owner_id=user.id,
        name=data.name,
        property_type=data.property_type,
        description=data.description,
        address=data.address,
        city=data.city,
        state=data.state,
        country=data.country,
        postal_code=data.postal_code,
        currency=data.currency,
        rent_cycle=data.rent_cycle,
    )
    db.add(property)
    db.commit()
    db.refresh(property)
    return property


def get_property(db: Session, user: User, property_id: uuid.UUID) -> Property:
    return require_property_access(property_id, user, db)


def update_property(
    db: Session, user: User, property_id: uuid.UUID, data: PropertyUpdate
) -> Property:
    property = require_property_access(property_id, user, db)
    updates = data.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(property, field, value)
    db.commit()
    db.refresh(property)
    return property


def archive_property(db: Session, user: User, property_id: uuid.UUID) -> Property:
    """Soft-archive a property.

    This never deletes rows: historical data (and future financial history)
    is preserved. Archived properties cannot receive new rooms/beds.
    """
    property = require_property_access(property_id, user, db)
    property.status = PropertyStatus.ARCHIVED
    db.commit()
    db.refresh(property)
    return property



def delete_property(db: Session, user: User, property_id: uuid.UUID) -> None:
    """Permanently delete a property.

    Only permitted when the property holds no resources and no financial
    history — enforced by refusing when any hierarchy exists. Owners should
    normally use archival instead.
    """
    property = require_property_access(property_id, user, db)
    counts = _property_counts(db, property)
    if any(counts.values()):
        raise ConflictError(
            "This property still contains rooms, beds or other records. "
            "Archive it instead of deleting it."
        )
    db.delete(property)
    db.commit()


# --- Property managers ----------------------------------------------------------


def assign_manager(
    db: Session, user: User, property_id: uuid.UUID, manager_user_id: uuid.UUID
) -> Property:
    """Assign a user as a manager of the property (owner or admin only)."""
    property = require_property_access(property_id, user, db)
    if not is_admin(user) and user.id != property.owner_id:
        raise DomainError(
            "Only the property owner or a platform admin can assign managers.",
            error_code="FORBIDDEN",
            status_code=403,
        )

    manager = db.get(User, manager_user_id)
    if manager is None:
        raise NotFoundError("The manager user does not exist.")
    if not manager.has_any_role(["property_manager", "property_owner", "admin"]):
        raise DomainError(
            "The user does not hold a management role.",
            error_code="INVALID_ROLE",
            status_code=422,
        )

    existing = db.scalar(
        select(PropertyManager).where(
            PropertyManager.property_id == property.id,
            PropertyManager.user_id == manager_user_id,
        )
    )
    if existing is None:
        db.add(PropertyManager(property_id=property.id, user_id=manager_user_id))
        db.commit()
    return property


def remove_manager(
    db: Session, user: User, property_id: uuid.UUID, manager_user_id: uuid.UUID
) -> None:
    property = require_property_access(property_id, user, db)
    if not is_admin(user) and user.id != property.owner_id:
        raise DomainError(
            "Only the property owner or a platform admin can remove managers.",
            error_code="FORBIDDEN",
            status_code=403,
        )
    row = db.scalar(
        select(PropertyManager).where(
            PropertyManager.property_id == property.id,
            PropertyManager.user_id == manager_user_id,
        )
    )
    if row is None:
        raise NotFoundError("This user is not a manager of the property.")
    db.delete(row)
    db.commit()


def list_managers(db: Session, user: User, property_id: uuid.UUID) -> Sequence[PropertyManager]:
    prop = require_property_access(property_id, user, db)
    rows = db.scalars(
        select(PropertyManager)
        .where(PropertyManager.property_id == prop.id)
        .order_by(PropertyManager.created_at)
    ).all()
    return rows



def _require_property_active(property: Property) -> None:
    """Archived/inactive properties must not receive new structure (rooms/beds)."""
    if property.status == "ARCHIVED":
        raise ConflictError(
            "This property is archived and cannot accept new rooms, beds or "
            "assignments. Reactivate it first."
        )
    if property.status == "INACTIVE":
        raise DomainError(
            "This property is inactive. Reactivate it before adding rooms or beds.",
            error_code="PROPERTY_INACTIVE",
            status_code=409,
        )


def require_active_property(db: Session, user: User, property_id: uuid.UUID) -> Property:
    property = require_property_access(property_id, user, db)
    _require_property_active(property)
    return property
