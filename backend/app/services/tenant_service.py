"""Tenant and Tenancy service layer: CRUD, occupancy checks, transfers & access control."""

from __future__ import annotations

import uuid
from datetime import date

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from app.models import (
    Bed,
    Building,
    Property,
    PropertyManager,
    Room,
    Tenancy,
    Tenant,
    Unit,
    User,
)
from app.models.enums import BedStatus, RoomStatus, TenancyStatus, TenantStatus
from app.schemas.common import validate_page
from app.schemas.tenant import (
    TenancyCreate,
    TenancyEnd,
    TenancyTransfer,
    TenancyUpdate,
    TenantCreate,
    TenantUpdate,
)
from app.services import notification_service
from app.services.access import AccessError, is_admin, require_property_access
from app.services.errors import ConflictError, NotFoundError
from app.services.property_service import require_active_property

# Sentinel UUID for NULL-safe COALESCE
_NULL_UUID = uuid.UUID(int=0)


# --- Access helpers -----------------------------------------------------------


def require_tenant_access(tenant_id: uuid.UUID, user: User, db: Session) -> Tenant:
    """Return the tenant profile if user is owner, manager, or admin, else 404."""
    tenant = db.get(Tenant, tenant_id)
    if tenant is None:
        raise AccessError()
    if not is_admin(user) and tenant.owner_id != user.id:
        managed_props = select(PropertyManager.property_id).where(
            PropertyManager.user_id == user.id
        )
        is_managing_tenant = db.scalar(
            select(Tenancy.id).where(
                Tenancy.tenant_id == tenant.id,
                Tenancy.property_id.in_(managed_props),
            ).limit(1)
        )
        if not is_managing_tenant:
            raise AccessError()
    return tenant


def require_tenancy_access(tenancy_id: uuid.UUID, user: User, db: Session) -> Tenancy:
    """Return the tenancy if user has access to its underlying property, else 404."""
    tenancy = db.get(Tenancy, tenancy_id)
    if tenancy is None:
        raise AccessError()
    require_property_access(tenancy.property_id, user, db)
    return tenancy


# --- Hierarchy & Occupancy Validation ----------------------------------------


def _validate_tenancy_hierarchy(
    db: Session,
    user: User,
    property_id: uuid.UUID,
    building_id: uuid.UUID | None,
    unit_id: uuid.UUID | None,
    room_id: uuid.UUID | None,
    bed_id: uuid.UUID | None,
) -> tuple[Property, Building | None, Unit | None, Room | None, Bed | None]:
    """Verify that all hierarchy anchors exist and belong to each other."""
    property_obj = require_active_property(db, user, property_id)

    building_obj: Building | None = None
    if building_id is not None:
        building_obj = db.get(Building, building_id)
        if building_obj is None or building_obj.property_id != property_id:
            raise NotFoundError("Building does not exist or belong to this property.")

    unit_obj: Unit | None = None
    if unit_id is not None:
        unit_obj = db.get(Unit, unit_id)
        if unit_obj is None or unit_obj.property_id != property_id:
            raise NotFoundError("Unit does not exist or belong to this property.")
        if building_id is not None and unit_obj.building_id != building_id:
            raise ConflictError("Unit does not belong to the specified building.")

    room_obj: Room | None = None
    if room_id is not None:
        room_obj = db.get(Room, room_id)
        if room_obj is None or room_obj.property_id != property_id:
            raise NotFoundError("Room does not exist or belong to this property.")
        if building_id is not None and room_obj.building_id != building_id:
            raise ConflictError("Room does not belong to the specified building.")
        if unit_id is not None and room_obj.unit_id != unit_id:
            raise ConflictError("Room does not belong to the specified unit.")

    bed_obj: Bed | None = None
    if bed_id is not None:
        bed_obj = db.get(Bed, bed_id)
        if bed_obj is None or bed_obj.property_id != property_id:
            raise NotFoundError("Bed does not exist or belong to this property.")
        if room_id is not None and bed_obj.room_id != room_id:
            raise ConflictError("Bed does not belong to the specified room.")

    return property_obj, building_obj, unit_obj, room_obj, bed_obj


def _check_occupancy_overlap(
    db: Session,
    property_id: uuid.UUID,
    room_id: uuid.UUID | None,
    bed_id: uuid.UUID | None,
    start_date: date,
    end_date: date | None,
    *,
    exclude_tenancy_id: uuid.UUID | None = None,
) -> None:
    """Prevent overlapping active/upcoming tenancies on the same bed or room."""
    active_statuses = [TenancyStatus.UPCOMING, TenancyStatus.ACTIVE]

    # Date overlap logic: (Tenancy.end_date IS NULL OR start_date <= Tenancy.end_date)
    # AND (end_date IS NULL OR Tenancy.start_date <= end_date)
    overlap_conditions: list[ColumnElement[bool]] = [
        or_(Tenancy.end_date.is_(None), start_date <= Tenancy.end_date)
    ]
    if end_date is not None:
        overlap_conditions.append(Tenancy.start_date <= end_date)

    if bed_id is not None:
        conditions: list[ColumnElement[bool]] = [
            Tenancy.bed_id == bed_id,
            Tenancy.status.in_(active_statuses),
            *overlap_conditions,
        ]
        if exclude_tenancy_id is not None:
            conditions.append(Tenancy.id != exclude_tenancy_id)

        overlapping = db.scalar(select(Tenancy.id).where(*conditions).limit(1))
        if overlapping is not None:
            raise ConflictError(
                "This bed space already has an active or upcoming tenancy "
                "during the selected date range."
            )

    elif room_id is not None:
        # Check room-level capacity overlap
        conditions = [
            Tenancy.room_id == room_id,
            Tenancy.status.in_(active_statuses),
            *overlap_conditions,
        ]
        if exclude_tenancy_id is not None:
            conditions.append(Tenancy.id != exclude_tenancy_id)

        count = db.scalar(select(func.count()).select_from(Tenancy).where(*conditions)) or 0
        room_obj = db.get(Room, room_id)
        capacity = room_obj.capacity if room_obj else 1

        if count >= capacity:
            raise ConflictError(
                f"This room has reached its maximum capacity ({capacity}) "
                "for the selected date range."
            )



# --- Tenant Service Functions -------------------------------------------------


def create_tenant(db: Session, user: User, data: TenantCreate) -> Tenant:
    """Create a tenant profile under the current user's management."""
    existing = db.scalar(
        select(Tenant.id).where(Tenant.owner_id == user.id, Tenant.email == data.email).limit(1)
    )
    if existing is not None:
        raise ConflictError(f"A tenant with email '{data.email}' already exists.")

    tenant = Tenant(
        owner_id=user.id,
        first_name=data.first_name,
        last_name=data.last_name,
        email=data.email,
        phone=data.phone,
        date_of_birth=data.date_of_birth,
        gender=data.gender,
        identification_number=data.identification_number,
        emergency_contact_name=data.emergency_contact_name,
        emergency_contact_phone=data.emergency_contact_phone,
        emergency_contact_relationship=data.emergency_contact_relationship,
        notes=data.notes,
    )
    db.add(tenant)
    db.commit()
    db.refresh(tenant)
    return tenant


def list_tenants(
    db: Session,
    user: User,
    page: int,
    limit: int,
    *,
    search: str | None = None,
    status: str | None = None,
) -> tuple[list[Tenant], int]:
    """List tenant profiles owned by user or on managed properties (or all if admin)."""
    page, limit = validate_page(page, limit)

    conditions: list[ColumnElement[bool]] = []
    if not is_admin(user):
        managed_props = select(PropertyManager.property_id).where(
            PropertyManager.user_id == user.id
        )
        tenants_in_managed = select(Tenancy.tenant_id).where(
            Tenancy.property_id.in_(managed_props)
        )
        conditions.append(or_(Tenant.owner_id == user.id, Tenant.id.in_(tenants_in_managed)))

    if search:
        s = f"%{search.strip()}%"
        conditions.append(
            or_(
                Tenant.first_name.ilike(s),
                Tenant.last_name.ilike(s),
                Tenant.email.ilike(s),
                Tenant.phone.ilike(s),
            )
        )
    if status:
        conditions.append(Tenant.status == status.upper())

    query = select(Tenant).where(*conditions).order_by(Tenant.created_at.desc())
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = list(db.scalars(query.offset((page - 1) * limit).limit(limit)).all())
    return rows, total


def get_tenant(db: Session, user: User, tenant_id: uuid.UUID) -> Tenant:
    return require_tenant_access(tenant_id, user, db)


def update_tenant(
    db: Session, user: User, tenant_id: uuid.UUID, data: TenantUpdate
) -> Tenant:
    tenant = require_tenant_access(tenant_id, user, db)
    updates = data.model_dump(exclude_unset=True)

    if "email" in updates and updates["email"] != tenant.email:
        duplicate = db.scalar(
            select(Tenant.id)
            .where(
                Tenant.owner_id == user.id,
                Tenant.email == updates["email"],
                Tenant.id != tenant.id,
            )
            .limit(1)
        )
        if duplicate is not None:
            raise ConflictError(f"A tenant with email '{updates['email']}' already exists.")

    for field, value in updates.items():
        setattr(tenant, field, value)

    db.commit()
    db.refresh(tenant)
    return tenant


def archive_tenant(db: Session, user: User, tenant_id: uuid.UUID) -> Tenant:
    tenant = require_tenant_access(tenant_id, user, db)
    tenant.status = TenantStatus.ARCHIVED
    db.commit()
    db.refresh(tenant)
    return tenant


def delete_tenant(db: Session, user: User, tenant_id: uuid.UUID) -> None:
    tenant = require_tenant_access(tenant_id, user, db)
    tenancy_count = db.scalar(
        select(func.count()).select_from(Tenancy).where(Tenancy.tenant_id == tenant.id)
    )
    if (tenancy_count or 0) > 0:
        raise ConflictError(
            "This tenant has active or historical tenancy records. "
            "Archive the profile instead of deleting it."
        )
    db.delete(tenant)
    db.commit()


# --- Tenancy Service Functions ------------------------------------------------


def create_tenancy(db: Session, user: User, data: TenancyCreate) -> Tenancy:
    """Create a new tenancy lease record after validating hierarchy & occupancy."""
    tenant = require_tenant_access(data.tenant_id, user, db)
    if tenant.status == TenantStatus.ARCHIVED:
        raise ConflictError("Cannot create a tenancy for an archived tenant profile.")

    _validate_tenancy_hierarchy(
        db,
        user,
        data.property_id,
        data.building_id,
        data.unit_id,
        data.room_id,
        data.bed_id,
    )

    _check_occupancy_overlap(
        db,
        data.property_id,
        data.room_id,
        data.bed_id,
        data.start_date,
        data.end_date,
    )

    today = date.today()
    status_val = TenancyStatus.UPCOMING if data.start_date > today else TenancyStatus.ACTIVE

    tenancy = Tenancy(
        tenant_id=tenant.id,
        property_id=data.property_id,
        building_id=data.building_id,
        unit_id=data.unit_id,
        room_id=data.room_id,
        bed_id=data.bed_id,
        start_date=data.start_date,
        end_date=data.end_date,
        status=status_val,
        monthly_rent=data.monthly_rent,
        security_deposit=data.security_deposit,
        notes=data.notes,
    )
    db.add(tenancy)
    db.flush()
    prop_obj = db.get(Property, tenancy.property_id)
    prop_name = prop_obj.name if prop_obj else "Property"
    notification_service.notify_tenancy_created(
        db,
        tenancy.id,
        tenancy.tenant_id,
        prop_name,
        tenancy.start_date.isoformat(),
    )
    db.commit()
    db.refresh(tenancy)

    # Sync Bed / Room status if active
    _sync_resource_statuses(db, tenancy)

    return tenancy


def list_tenancies(
    db: Session,
    user: User,
    page: int,
    limit: int,
    *,
    property_id: uuid.UUID | None = None,
    tenant_id: uuid.UUID | None = None,
    status: str | None = None,
) -> tuple[list[Tenancy], int]:
    page, limit = validate_page(page, limit)

    conditions: list[ColumnElement[bool]] = []
    if not is_admin(user):
        managed_props = select(PropertyManager.property_id).where(
            PropertyManager.user_id == user.id
        )
        accessible_props = select(Property.id).where(
            or_(
                Property.owner_id == user.id,
                Property.id.in_(managed_props),
            )
        )
        conditions.append(Tenancy.property_id.in_(accessible_props))

    if property_id is not None:
        conditions.append(Tenancy.property_id == property_id)
    if tenant_id is not None:
        conditions.append(Tenancy.tenant_id == tenant_id)
    if status:
        conditions.append(Tenancy.status == status.upper())

    query = select(Tenancy).where(*conditions).order_by(Tenancy.start_date.desc())
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = list(db.scalars(query.offset((page - 1) * limit).limit(limit)).all())
    return rows, total


def get_tenancy(db: Session, user: User, tenancy_id: uuid.UUID) -> Tenancy:
    return require_tenancy_access(tenancy_id, user, db)


def update_tenancy(
    db: Session, user: User, tenancy_id: uuid.UUID, data: TenancyUpdate
) -> Tenancy:
    tenancy = require_tenancy_access(tenancy_id, user, db)
    updates = data.model_dump(exclude_unset=True)

    start = updates.get("start_date", tenancy.start_date)
    end = updates.get("end_date", tenancy.end_date)

    _check_occupancy_overlap(
        db,
        tenancy.property_id,
        tenancy.room_id,
        tenancy.bed_id,
        start,
        end,
        exclude_tenancy_id=tenancy.id,
    )

    for field, value in updates.items():
        setattr(tenancy, field, value)

    db.commit()
    db.refresh(tenancy)
    _sync_resource_statuses(db, tenancy)
    return tenancy


def end_tenancy(db: Session, user: User, tenancy_id: uuid.UUID, data: TenancyEnd) -> Tenancy:
    tenancy = require_tenancy_access(tenancy_id, user, db)
    if tenancy.status in (TenancyStatus.ENDED, TenancyStatus.CANCELLED):
        status_str = (
            tenancy.status.value if hasattr(tenancy.status, "value") else str(tenancy.status)
        )
        raise ConflictError(f"Tenancy is already {status_str.lower()}.")

    end_d = data.end_date or date.today()
    if end_d < tenancy.start_date:
        end_d = tenancy.start_date

    tenancy.status = TenancyStatus.ENDED
    tenancy.end_date = end_d

    db.commit()
    db.refresh(tenancy)
    _sync_resource_statuses(db, tenancy)
    return tenancy


def cancel_tenancy(db: Session, user: User, tenancy_id: uuid.UUID) -> Tenancy:
    tenancy = require_tenancy_access(tenancy_id, user, db)
    if tenancy.status in (TenancyStatus.ENDED, TenancyStatus.CANCELLED):
        status_str = (
            tenancy.status.value if hasattr(tenancy.status, "value") else str(tenancy.status)
        )
        raise ConflictError(f"Tenancy is already {status_str.lower()}.")

    tenancy.status = TenancyStatus.CANCELLED
    db.commit()
    db.refresh(tenancy)
    _sync_resource_statuses(db, tenancy)
    return tenancy


def transfer_tenancy(
    db: Session, user: User, tenancy_id: uuid.UUID, data: TenancyTransfer
) -> Tenancy:
    """Atomic move/transfer workflow for a tenant to a new room/bed."""
    old_tenancy = require_tenancy_access(tenancy_id, user, db)
    if old_tenancy.status != TenancyStatus.ACTIVE:
        raise ConflictError("Only active tenancies can be transferred.")

    # 1. End old tenancy at transfer_date
    old_tenancy.status = TenancyStatus.ENDED
    old_tenancy.end_date = data.transfer_date

    # 2. Validate new hierarchy
    _validate_tenancy_hierarchy(
        db,
        user,
        data.new_property_id,
        data.new_building_id,
        data.new_unit_id,
        data.new_room_id,
        data.new_bed_id,
    )

    # 3. Check overlap for new assignment
    _check_occupancy_overlap(
        db,
        data.new_property_id,
        data.new_room_id,
        data.new_bed_id,
        data.transfer_date,
        None,
    )

    # 4. Create new tenancy
    rent = (
        data.new_monthly_rent
        if data.new_monthly_rent is not None
        else old_tenancy.monthly_rent
    )
    deposit = (
        data.new_security_deposit
        if data.new_security_deposit is not None
        else old_tenancy.security_deposit
    )

    new_tenancy = Tenancy(
        tenant_id=old_tenancy.tenant_id,
        property_id=data.new_property_id,
        building_id=data.new_building_id,
        unit_id=data.new_unit_id,
        room_id=data.new_room_id,
        bed_id=data.new_bed_id,
        start_date=data.transfer_date,
        status=TenancyStatus.ACTIVE,
        monthly_rent=rent,
        security_deposit=deposit,
        notes=data.notes or f"Transferred from tenancy {old_tenancy.id}",
    )
    db.add(new_tenancy)
    db.commit()
    db.refresh(new_tenancy)

    _sync_resource_statuses(db, old_tenancy)
    _sync_resource_statuses(db, new_tenancy)

    return new_tenancy


def _sync_resource_statuses(db: Session, tenancy: Tenancy) -> None:
    """Sync Bed and Room status based on active tenancies."""
    if tenancy.bed_id is not None:
        bed = db.get(Bed, tenancy.bed_id)
        if bed is not None:
            active_count = db.scalar(
                select(func.count())
                .select_from(Tenancy)
                .where(Tenancy.bed_id == bed.id, Tenancy.status == TenancyStatus.ACTIVE)
            )
            if (active_count or 0) > 0:
                bed.status = BedStatus.OCCUPIED
            elif bed.status == BedStatus.OCCUPIED:
                bed.status = BedStatus.AVAILABLE
            db.commit()

    if tenancy.room_id is not None:
        room = db.get(Room, tenancy.room_id)
        if room is not None:
            active_count = (
                db.scalar(
                    select(func.count())
                    .select_from(Tenancy)
                    .where(Tenancy.room_id == room.id, Tenancy.status == TenancyStatus.ACTIVE)
                )
                or 0
            )
            if active_count >= room.capacity:
                room.status = RoomStatus.FULL
            elif active_count > 0:
                room.status = RoomStatus.PARTIALLY_OCCUPIED
            elif room.status in (RoomStatus.FULL, RoomStatus.PARTIALLY_OCCUPIED):
                room.status = RoomStatus.AVAILABLE
            db.commit()
