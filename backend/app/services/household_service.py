"""Household domain service layer: CRUD, membership management, hierarchy & role validation."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import (
    Building,
    Household,
    HouseholdMembership,
    Property,
    PropertyManager,
    Room,
    Tenancy,
    Tenant,
    Unit,
    User,
)
from app.models.enums import (
    HouseholdMemberRole,
    HouseholdMembershipStatus,
    HouseholdStatus,
)
from app.schemas.common import validate_page
from app.schemas.household import (
    HouseholdCreate,
    HouseholdDetailResponse,
    HouseholdListResponse,
    HouseholdMemberCreate,
    HouseholdMemberResponse,
    HouseholdMemberUpdate,
    HouseholdResponse,
    HouseholdUpdate,
)
from app.services import notification_service
from app.services.access import AccessError, is_admin, require_property_access
from app.services.errors import ConflictError, NotFoundError
from app.services.property_service import require_active_property
from app.services.tenant_service import require_tenant_access


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _validate_household_location(
    db: Session,
    user: User,
    property_id: uuid.UUID,
    building_id: uuid.UUID | None,
    unit_id: uuid.UUID | None,
    room_id: uuid.UUID | None,
) -> tuple[Property, Building | None, Unit | None, Room | None]:
    """Validate that location elements exist and form a coherent property hierarchy."""
    prop_obj = require_active_property(db, user, property_id)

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

    return prop_obj, building_obj, unit_obj, room_obj


def require_household_manage_access(
    db: Session, user: User, household_id: uuid.UUID
) -> Household:
    """Return household if user owns/manages its property, else raise 404 AccessError."""
    household = db.get(Household, household_id)
    if household is None:
        raise AccessError("Household not found.")
    require_property_access(household.property_id, user, db)
    return household


def require_household_view_access(
    db: Session, user: User, household_id: uuid.UUID
) -> Household:
    """Return household if user manages property OR is an active/past member of the household."""
    household = db.get(Household, household_id)
    if household is None:
        raise AccessError("Household not found.")

    # Check property management access
    try:
        require_property_access(household.property_id, user, db)
        return household
    except AccessError:
        pass

    # Check if user is a tenant member of this household
    tenant = db.scalar(select(Tenant).where(Tenant.email == user.email))
    if tenant is not None:
        membership = db.scalar(
            select(HouseholdMembership).where(
                HouseholdMembership.household_id == household_id,
                HouseholdMembership.tenant_id == tenant.id,
            )
        )
        if membership is not None:
            return household

    raise AccessError("Household not found.")


def _build_member_response(m: HouseholdMembership) -> HouseholdMemberResponse:
    tenant_name = m.tenant.full_name if m.tenant else None
    tenant_email = m.tenant.email if m.tenant else None
    tenant_phone = m.tenant.phone if m.tenant else None

    return HouseholdMemberResponse(
        id=m.id,
        household_id=m.household_id,
        tenant_id=m.tenant_id,
        tenancy_id=m.tenancy_id,
        tenant_name=tenant_name,
        tenant_email=tenant_email,
        tenant_phone=tenant_phone,
        role=m.role,
        status=m.status,
        joined_at=m.joined_at,
        left_at=m.left_at,
        notes=m.notes,
        created_at=m.created_at,
        updated_at=m.updated_at,
    )


def _build_household_response(
    db: Session, household: Household
) -> HouseholdResponse:
    prop_name = household.property.name if household.property else None
    bld_name = household.building.name if household.building else None
    unit_name = household.unit.name if household.unit else None
    room_num = household.room.number if household.room else None

    memberships = db.scalars(
        select(HouseholdMembership).where(
            HouseholdMembership.household_id == household.id
        )
    ).all()

    active_members = [m for m in memberships if m.status == HouseholdMembershipStatus.ACTIVE]
    active_count = len(active_members)

    primary_m = next(
        (m for m in active_members if m.role == HouseholdMemberRole.PRIMARY), None
    )
    primary_resp = _build_member_response(primary_m) if primary_m else None

    return HouseholdResponse(
        id=household.id,
        owner_id=household.owner_id,
        property_id=household.property_id,
        property_name=prop_name,
        building_id=household.building_id,
        building_name=bld_name,
        unit_id=household.unit_id,
        unit_name=unit_name,
        room_id=household.room_id,
        room_number=room_num,
        name=household.name,
        description=household.description,
        status=household.status,
        active_member_count=active_count,
        primary_member=primary_resp,
        created_at=household.created_at,
        updated_at=household.updated_at,
    )


def create_household(
    db: Session, user: User, payload: HouseholdCreate
) -> HouseholdResponse:
    """Create a new household anchored to a property location."""
    prop_obj, _, _, _ = _validate_household_location(
        db,
        user,
        payload.property_id,
        payload.building_id,
        payload.unit_id,
        payload.room_id,
    )

    household = Household(
        owner_id=prop_obj.owner_id,
        property_id=payload.property_id,
        building_id=payload.building_id,
        unit_id=payload.unit_id,
        room_id=payload.room_id,
        name=payload.name,
        description=payload.description,
        status=HouseholdStatus.ACTIVE,
    )
    db.add(household)
    db.commit()
    db.refresh(household)

    return _build_household_response(db, household)


def get_household_detail(
    db: Session, user: User, household_id: uuid.UUID
) -> HouseholdDetailResponse:
    """Get single household detail with full member list."""
    household = require_household_view_access(db, user, household_id)
    base_resp = _build_household_response(db, household)

    memberships = db.scalars(
        select(HouseholdMembership)
        .where(HouseholdMembership.household_id == household_id)
        .order_by(HouseholdMembership.created_at.desc())
    ).all()

    member_resps = [_build_member_response(m) for m in memberships]

    return HouseholdDetailResponse(
        **base_resp.model_dump(),
        members=member_resps,
    )


def list_households(
    db: Session,
    user: User,
    property_id: uuid.UUID | None = None,
    status: HouseholdStatus | None = None,
    search: str | None = None,
    page: int = 1,
    limit: int = 10,
) -> HouseholdListResponse:
    """List households filtered by user access scope, property, status, and search."""
    page, limit = validate_page(page, limit)

    query = select(Household)

    # Scope authorization
    if not is_admin(user):
        if user.has_role("tenant"):
            tenant = db.scalar(select(Tenant).where(Tenant.email == user.email))
            if tenant is None:
                return HouseholdListResponse(
                    items=[], total=0, page=page, limit=limit, pages=0
                )
            # Filter households where tenant has membership
            subq = select(HouseholdMembership.household_id).where(
                HouseholdMembership.tenant_id == tenant.id
            )
            query = query.where(Household.id.in_(subq))
        else:
            # Property owner or manager
            managed_props = db.scalars(
                select(Property.id).where(Property.owner_id == user.id)
            ).all()
            pm_props = db.scalars(
                select(PropertyManager.property_id).where(
                    PropertyManager.user_id == user.id
                )
            ).all()
            all_props = set(managed_props) | set(pm_props)

            if not all_props:
                return HouseholdListResponse(
                    items=[], total=0, page=page, limit=limit, pages=0
                )
            query = query.where(Household.property_id.in_(all_props))

    if property_id is not None:
        query = query.where(Household.property_id == property_id)

    if status is not None:
        query = query.where(Household.status == status)

    if search:
        term = f"%{search.strip()}%"
        query = query.where(
            or_(
                Household.name.ilike(term),
                Household.description.ilike(term),
            )
        )

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    pages = (total + limit - 1) // limit if limit > 0 else 0

    households = db.scalars(
        query.order_by(Household.created_at.desc())
        .offset((page - 1) * limit)
        .limit(limit)
    ).all()

    items = [_build_household_response(db, h) for h in households]

    return HouseholdListResponse(
        items=items, total=total, page=page, limit=limit, pages=pages
    )


def update_household(
    db: Session, user: User, household_id: uuid.UUID, payload: HouseholdUpdate
) -> HouseholdResponse:
    """Update household name, description, or location hierarchy."""
    household = require_household_manage_access(db, user, household_id)

    if household.status == HouseholdStatus.ARCHIVED:
        raise ConflictError("Cannot modify an archived household.")

    new_building_id = (
        payload.building_id
        if payload.building_id is not None
        else household.building_id
    )
    new_unit_id = payload.unit_id if payload.unit_id is not None else household.unit_id
    new_room_id = payload.room_id if payload.room_id is not None else household.room_id

    _validate_household_location(
        db,
        user,
        household.property_id,
        new_building_id,
        new_unit_id,
        new_room_id,
    )

    if payload.name is not None:
        household.name = payload.name
    if payload.description is not None:
        household.description = payload.description
    if payload.building_id is not None:
        household.building_id = payload.building_id
    if payload.unit_id is not None:
        household.unit_id = payload.unit_id
    if payload.room_id is not None:
        household.room_id = payload.room_id

    db.commit()
    db.refresh(household)

    return _build_household_response(db, household)


def archive_household(
    db: Session, user: User, household_id: uuid.UUID
) -> HouseholdResponse:
    """Archive household and safely end all active member memberships."""
    household = require_household_manage_access(db, user, household_id)

    if household.status == HouseholdStatus.ARCHIVED:
        return _build_household_response(db, household)

    household.status = HouseholdStatus.ARCHIVED

    # Safely end all active memberships
    active_memberships = db.scalars(
        select(HouseholdMembership).where(
            HouseholdMembership.household_id == household_id,
            HouseholdMembership.status == HouseholdMembershipStatus.ACTIVE,
        )
    ).all()

    now = _utc_now()
    for m in active_memberships:
        m.status = HouseholdMembershipStatus.ENDED
        m.left_at = now

    db.commit()
    db.refresh(household)

    return _build_household_response(db, household)


def add_household_member(
    db: Session,
    user: User,
    household_id: uuid.UUID,
    payload: HouseholdMemberCreate,
) -> HouseholdMemberResponse:
    """Add a tenant to a household with active membership validation and primary demotion."""
    household = require_household_manage_access(db, user, household_id)

    if household.status == HouseholdStatus.ARCHIVED:
        raise ConflictError("Cannot add members to an archived household.")

    # 1. Verify tenant exists & user has access
    require_tenant_access(payload.tenant_id, user, db)

    # 2. Check Active Tenant Membership Rule: tenant can belong to at most ONE active household
    existing_active = db.scalar(
        select(HouseholdMembership).where(
            HouseholdMembership.tenant_id == payload.tenant_id,
            HouseholdMembership.status == HouseholdMembershipStatus.ACTIVE,
        )
    )
    if existing_active is not None:
        raise ConflictError(
            "Tenant is already an active member of another household."
        )

    # 3. Check Tenancy Compatibility if tenancy_id is provided
    if payload.tenancy_id is not None:
        tenancy = db.get(Tenancy, payload.tenancy_id)
        if tenancy is None:
            raise NotFoundError("Tenancy not found.")
        if tenancy.tenant_id != payload.tenant_id:
            raise ConflictError("Tenancy does not belong to the specified tenant.")
        if tenancy.property_id != household.property_id:
            raise ConflictError(
                "Tenancy property does not match household property."
            )

    # 4. Handle Primary Member Rule: if adding as PRIMARY, demote any existing active PRIMARY
    if payload.role == HouseholdMemberRole.PRIMARY:
        current_primary = db.scalar(
            select(HouseholdMembership).where(
                HouseholdMembership.household_id == household_id,
                HouseholdMembership.role == HouseholdMemberRole.PRIMARY,
                HouseholdMembership.status == HouseholdMembershipStatus.ACTIVE,
            )
        )
        if current_primary is not None:
            current_primary.role = HouseholdMemberRole.MEMBER

    membership = HouseholdMembership(
        household_id=household_id,
        tenant_id=payload.tenant_id,
        tenancy_id=payload.tenancy_id,
        role=payload.role,
        status=HouseholdMembershipStatus.ACTIVE,
        joined_at=_utc_now(),
        notes=payload.notes,
    )
    db.add(membership)
    db.flush()
    notification_service.notify_household_member_added(
        db,
        household_id,
        household.name,
        payload.tenant_id,
    )
    db.commit()
    db.refresh(membership)

    return _build_member_response(membership)


def end_household_membership(
    db: Session,
    user: User,
    household_id: uuid.UUID,
    membership_id: uuid.UUID,
) -> HouseholdMemberResponse:
    """End a tenant's active household membership (sets status=ENDED, left_at=now)."""
    require_household_manage_access(db, user, household_id)

    membership = db.get(HouseholdMembership, membership_id)
    if membership is None or membership.household_id != household_id:
        raise NotFoundError("Household membership not found.")

    if membership.status == HouseholdMembershipStatus.ENDED:
        return _build_member_response(membership)

    membership.status = HouseholdMembershipStatus.ENDED
    membership.left_at = _utc_now()

    db.commit()
    db.refresh(membership)

    return _build_member_response(membership)


def update_household_membership(
    db: Session,
    user: User,
    household_id: uuid.UUID,
    membership_id: uuid.UUID,
    payload: HouseholdMemberUpdate,
) -> HouseholdMemberResponse:
    """Update membership role or notes."""
    require_household_manage_access(db, user, household_id)

    membership = db.get(HouseholdMembership, membership_id)
    if membership is None or membership.household_id != household_id:
        raise NotFoundError("Household membership not found.")

    if membership.status == HouseholdMembershipStatus.ENDED:
        raise ConflictError("Cannot modify an ended membership.")

    if (
        payload.role == HouseholdMemberRole.PRIMARY
        and membership.role != HouseholdMemberRole.PRIMARY
    ):
        # Demote existing primary member
        current_primary = db.scalar(
            select(HouseholdMembership).where(
                HouseholdMembership.household_id == household_id,
                HouseholdMembership.role == HouseholdMemberRole.PRIMARY,
                HouseholdMembership.status == HouseholdMembershipStatus.ACTIVE,
            )
        )
        if current_primary is not None:
            current_primary.role = HouseholdMemberRole.MEMBER

        membership.role = HouseholdMemberRole.PRIMARY

    if payload.notes is not None:
        membership.notes = payload.notes

    db.commit()
    db.refresh(membership)

    return _build_member_response(membership)


def get_my_household(
    db: Session, current_user: User
) -> HouseholdDetailResponse | None:
    """Get active household for currently logged in tenant."""
    tenant = db.scalar(select(Tenant).where(Tenant.email == current_user.email))
    if tenant is None:
        return None

    membership = db.scalar(
        select(HouseholdMembership).where(
            HouseholdMembership.tenant_id == tenant.id,
            HouseholdMembership.status == HouseholdMembershipStatus.ACTIVE,
        )
    )
    if membership is None:
        return None

    return get_household_detail(db, current_user, membership.household_id)
