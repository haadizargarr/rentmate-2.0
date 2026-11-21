"""Phase 8 Maintenance Management domain service layer.

Handles maintenance request creation, location hierarchy validation,
status lifecycle transitions, assignments, progress notes, and RBAC / IDOR checks.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import (
    Bed,
    Building,
    Household,
    MaintenanceNote,
    MaintenanceRequest,
    Property,
    PropertyManager,
    Room,
    Tenancy,
    Tenant,
    Unit,
    User,
)
from app.models.enums import (
    HouseholdMembershipStatus,
    MaintenanceCategory,
    MaintenancePriority,
    MaintenanceStatus,
    TenancyStatus,
)
from app.schemas.common import validate_page
from app.schemas.maintenance import (
    MaintenanceAssignment,
    MaintenanceCreate,
    MaintenanceDetailResponse,
    MaintenanceListResponse,
    MaintenanceNoteCreate,
    MaintenanceNoteResponse,
    MaintenanceResponse,
    MaintenanceStatsResponse,
    MaintenanceStatusUpdate,
    MaintenanceUpdate,
)
from app.services import notification_service
from app.services.access import AccessError, can_manage_property, is_admin
from app.services.errors import ConflictError, ForbiddenError, NotFoundError

# Valid state machine transitions
VALID_TRANSITIONS: dict[MaintenanceStatus, set[MaintenanceStatus]] = {
    MaintenanceStatus.OPEN: {
        MaintenanceStatus.ACKNOWLEDGED,
        MaintenanceStatus.CANCELLED,
    },
    MaintenanceStatus.ACKNOWLEDGED: {
        MaintenanceStatus.IN_PROGRESS,
        MaintenanceStatus.ON_HOLD,
        MaintenanceStatus.CANCELLED,
    },
    MaintenanceStatus.IN_PROGRESS: {
        MaintenanceStatus.ON_HOLD,
        MaintenanceStatus.RESOLVED,
        MaintenanceStatus.CANCELLED,
    },
    MaintenanceStatus.ON_HOLD: {
        MaintenanceStatus.IN_PROGRESS,
        MaintenanceStatus.CANCELLED,
    },
    MaintenanceStatus.RESOLVED: {
        MaintenanceStatus.CLOSED,
        MaintenanceStatus.IN_PROGRESS,
    },
    MaintenanceStatus.CLOSED: set(),
    MaintenanceStatus.CANCELLED: set(),
}


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _get_tenant_for_user(db: Session, user: User) -> Tenant | None:
    return db.scalar(select(Tenant).where(Tenant.email == user.email))


# ============================================================================
# Hierarchy & Entity Validation Helpers
# ============================================================================

def _validate_location_hierarchy(
    db: Session,
    property_id: uuid.UUID,
    building_id: uuid.UUID | None,
    unit_id: uuid.UUID | None,
    room_id: uuid.UUID | None,
    bed_id: uuid.UUID | None,
) -> tuple[Building | None, Unit | None, Room | None, Bed | None]:
    """Validate that building/unit/room/bed exist and form a coherent property hierarchy."""
    prop = db.get(Property, property_id)
    if prop is None:
        raise NotFoundError("Property not found.")

    b_obj: Building | None = None
    if building_id is not None:
        b_obj = db.get(Building, building_id)
        if b_obj is None or b_obj.property_id != property_id:
            raise ConflictError("Building does not exist or belong to this property.")

    u_obj: Unit | None = None
    if unit_id is not None:
        u_obj = db.get(Unit, unit_id)
        if u_obj is None or u_obj.property_id != property_id:
            raise ConflictError("Unit does not exist or belong to this property.")
        if building_id is not None and u_obj.building_id != building_id:
            raise ConflictError("Unit does not belong to the specified building.")

    r_obj: Room | None = None
    if room_id is not None:
        r_obj = db.get(Room, room_id)
        if r_obj is None or r_obj.property_id != property_id:
            raise ConflictError("Room does not exist or belong to this property.")
        if building_id is not None:
            if r_obj.building_id is not None and r_obj.building_id != building_id:
                raise ConflictError("Room does not belong to the specified building.")
            if r_obj.unit_id is not None:
                room_unit = (
                    u_obj
                    if (u_obj and u_obj.id == r_obj.unit_id)
                    else db.get(Unit, r_obj.unit_id)
                )
                if (
                    room_unit
                    and room_unit.building_id is not None
                    and room_unit.building_id != building_id
                ):
                    raise ConflictError("Room's unit does not belong to the specified building.")
        if unit_id is not None and r_obj.unit_id != unit_id:
            raise ConflictError("Room does not belong to the specified unit.")

    bed_obj: Bed | None = None
    if bed_id is not None:
        bed_obj = db.get(Bed, bed_id)
        if bed_obj is None or bed_obj.property_id != property_id:
            raise ConflictError("Bed does not exist or belong to this property.")
        if room_id is not None and bed_obj.room_id != room_id:
            raise ConflictError("Bed does not belong to the specified room.")

    return b_obj, u_obj, r_obj, bed_obj


def _validate_tenant_and_tenancy(
    db: Session,
    property_id: uuid.UUID,
    tenant_id: uuid.UUID | None,
    tenancy_id: uuid.UUID | None,
) -> tuple[Tenant | None, Tenancy | None]:
    t_obj: Tenant | None = None
    if tenant_id is not None:
        t_obj = db.get(Tenant, tenant_id)
        if t_obj is None:
            raise NotFoundError("Tenant not found.")

    tenancy_obj: Tenancy | None = None
    if tenancy_id is not None:
        tenancy_obj = db.get(Tenancy, tenancy_id)
        if tenancy_obj is None:
            raise NotFoundError("Tenancy not found.")
        if tenancy_obj.property_id != property_id:
            raise ConflictError("Tenancy does not belong to the specified property.")
        if tenant_id is not None and tenancy_obj.tenant_id != tenant_id:
            raise ConflictError("Tenancy does not belong to the specified tenant.")
        if t_obj is None:
            t_obj = tenancy_obj.tenant

    return t_obj, tenancy_obj


def _validate_household(
    db: Session,
    property_id: uuid.UUID,
    household_id: uuid.UUID | None,
) -> Household | None:
    if household_id is None:
        return None
    hh = db.get(Household, household_id)
    if hh is None or hh.property_id != property_id:
        raise ConflictError("Household does not exist or belong to this property.")
    return hh


# ============================================================================
# Authorization Helpers
# ============================================================================

def require_maintenance_request_access(
    db: Session, user: User, request_id: uuid.UUID
) -> MaintenanceRequest:
    """Return maintenance request if user is authorized, else raise 404 AccessError."""
    req = db.get(MaintenanceRequest, request_id)
    if req is None:
        raise AccessError("Maintenance request not found.")

    if is_admin(user):
        return req

    # Check manager/owner access on property
    if can_manage_property(db, user, req.property):
        return req

    # Check tenant access
    if user.has_role("tenant"):
        if req.reported_by_user_id == user.id:
            return req
        tenant = _get_tenant_for_user(db, user)
        if tenant is not None and req.tenant_id == tenant.id:
            return req
        if req.household_id is not None and tenant is not None:
            from app.models.household import HouseholdMembership
            is_member = db.scalar(
                select(HouseholdMembership).where(
                    HouseholdMembership.household_id == req.household_id,
                    HouseholdMembership.tenant_id == tenant.id,
                    HouseholdMembership.status == HouseholdMembershipStatus.ACTIVE,
                )
            )
            if is_member is not None:
                return req

    raise AccessError("Maintenance request not found.")


# ============================================================================
# Response Assemblers
# ============================================================================

def _build_note_response(note: MaintenanceNote) -> MaintenanceNoteResponse:
    author_name = note.author_user.full_name if note.author_user else None
    return MaintenanceNoteResponse(
        id=note.id,
        maintenance_request_id=note.maintenance_request_id,
        author_user_id=note.author_user_id,
        author_name=author_name,
        note=note.note,
        is_internal=note.is_internal,
        created_at=note.created_at,
        updated_at=note.updated_at,
    )


def _build_maintenance_response(
    req: MaintenanceRequest, db: Session
) -> MaintenanceResponse:
    prop_name = req.property.name if req.property else None
    bld_name = req.building.name if req.building else None
    unit_name = (req.unit.name or req.unit.number) if req.unit else None
    room_num = req.room.number if req.room else None
    bed_label = req.bed.number if req.bed else None
    tenant_name = req.tenant.full_name if req.tenant else None
    hh_name = req.household.name if req.household else None
    reporter_name = req.reported_by_user.full_name if req.reported_by_user else None
    assigned_name = req.assigned_to_user.full_name if req.assigned_to_user else None

    return MaintenanceResponse(
        id=req.id,
        property_id=req.property_id,
        property_name=prop_name,
        building_id=req.building_id,
        building_name=bld_name,
        unit_id=req.unit_id,
        unit_name=unit_name,
        room_id=req.room_id,
        room_number=room_num,
        bed_id=req.bed_id,
        bed_label=bed_label,
        tenant_id=req.tenant_id,
        tenant_name=tenant_name,
        tenancy_id=req.tenancy_id,
        household_id=req.household_id,
        household_name=hh_name,
        title=req.title,
        description=req.description,
        category=req.category,
        priority=req.priority,
        status=req.status,
        reported_by_user_id=req.reported_by_user_id,
        reported_by_name=reporter_name,
        assigned_to_user_id=req.assigned_to_user_id,
        assigned_to_name=assigned_name,
        estimated_cost=req.estimated_cost,
        actual_cost=req.actual_cost,
        reported_at=req.reported_at,
        acknowledged_at=req.acknowledged_at,
        started_at=req.started_at,
        resolved_at=req.resolved_at,
        closed_at=req.closed_at,
        created_at=req.created_at,
        updated_at=req.updated_at,
    )


def _build_detail_response(
    req: MaintenanceRequest, user: User, db: Session
) -> MaintenanceDetailResponse:
    base = _build_maintenance_response(req, db)

    # Note privacy filtering: tenants NEVER see internal notes
    is_tenant_viewer = user.has_role("tenant") and not (
        is_admin(user) or can_manage_property(db, user, req.property)
    )

    notes_res = []
    for n in req.notes:
        if is_tenant_viewer and n.is_internal:
            continue
        notes_res.append(_build_note_response(n))

    return MaintenanceDetailResponse(
        **base.model_dump(),
        notes=notes_res,
    )


# ============================================================================
# Maintenance CRUD & Workflow
# ============================================================================

def create_maintenance_request(
    db: Session, user: User, payload: MaintenanceCreate
) -> MaintenanceResponse:
    """Create a new maintenance request atomically with full validation."""
    property_obj = db.get(Property, payload.property_id)
    if property_obj is None:
        raise NotFoundError("Property not found.")

    tenant_id = payload.tenant_id
    tenancy_id = payload.tenancy_id

    # If tenant user, derive/validate tenancy & prevent cross-property reporting
    if user.has_role("tenant") and not (
        is_admin(user) or can_manage_property(db, user, property_obj)
    ):
        tenant = _get_tenant_for_user(db, user)
        if tenant is None:
            raise ForbiddenError("User does not have an active tenant profile.")
        tenant_id = tenant.id

        # Verify tenant has a tenancy on this property
        tenant_tenancy = db.scalar(
            select(Tenancy).where(
                Tenancy.tenant_id == tenant.id,
                Tenancy.property_id == payload.property_id,
                Tenancy.status.in_([TenancyStatus.ACTIVE, TenancyStatus.UPCOMING]),
            )
        )
        if tenant_tenancy is None:
            raise ConflictError("You do not have an active tenancy on this property.")
        if tenancy_id is None:
            tenancy_id = tenant_tenancy.id
        elif tenancy_id != tenant_tenancy.id:
            raise ConflictError("Tenancy does not match tenant's active lease.")

    # Location hierarchy validation
    _validate_location_hierarchy(
        db,
        payload.property_id,
        payload.building_id,
        payload.unit_id,
        payload.room_id,
        payload.bed_id,
    )

    # Tenant / Tenancy validation
    _validate_tenant_and_tenancy(db, payload.property_id, tenant_id, tenancy_id)

    # Household validation
    _validate_household(db, payload.property_id, payload.household_id)

    # Costs validation
    is_mgr = is_admin(user) or can_manage_property(db, user, property_obj)
    if not is_mgr and (
        payload.estimated_cost is not None or payload.actual_cost is not None
    ):
        raise ForbiddenError("Tenants cannot set maintenance costs.")

    est_cost = (
        payload.estimated_cost.quantize(Decimal("0.01"))
        if payload.estimated_cost is not None
        else None
    )
    act_cost = (
        payload.actual_cost.quantize(Decimal("0.01"))
        if payload.actual_cost is not None
        else None
    )

    req = MaintenanceRequest(
        property_id=payload.property_id,
        building_id=payload.building_id,
        unit_id=payload.unit_id,
        room_id=payload.room_id,
        bed_id=payload.bed_id,
        tenant_id=tenant_id,
        tenancy_id=tenancy_id,
        household_id=payload.household_id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        category=payload.category,
        priority=payload.priority,
        status=MaintenanceStatus.OPEN,
        reported_by_user_id=user.id,
        estimated_cost=est_cost,
        actual_cost=act_cost,
        reported_at=_utc_now(),
    )
    db.add(req)
    db.flush()
    notification_service.notify_maintenance_created(
        db, req.id, req.property_id, req.title, user.id
    )
    db.commit()
    db.refresh(req)

    return _build_maintenance_response(req, db)


def get_maintenance_request(
    db: Session, user: User, request_id: uuid.UUID
) -> MaintenanceDetailResponse:
    """Get single maintenance request detail including notes with role privacy filtering."""
    req = require_maintenance_request_access(db, user, request_id)
    return _build_detail_response(req, user, db)


def list_maintenance_requests(
    db: Session,
    user: User,
    property_id: uuid.UUID | None = None,
    building_id: uuid.UUID | None = None,
    unit_id: uuid.UUID | None = None,
    room_id: uuid.UUID | None = None,
    bed_id: uuid.UUID | None = None,
    tenant_id: uuid.UUID | None = None,
    household_id: uuid.UUID | None = None,
    category: MaintenanceCategory | None = None,
    priority: MaintenancePriority | None = None,
    status: MaintenanceStatus | None = None,
    assigned_to_user_id: uuid.UUID | None = None,
    reported_by_user_id: uuid.UUID | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    search: str | None = None,
    page: int = 1,
    limit: int = 10,
) -> MaintenanceListResponse:
    """List maintenance requests filtered by user scope, property, category, and priority."""
    page, limit = validate_page(page, limit)

    query = select(MaintenanceRequest)

    # Scoping by role
    if not is_admin(user):
        if user.has_role("tenant"):
            tenant = _get_tenant_for_user(db, user)
            t_id = tenant.id if tenant else uuid.uuid4()
            query = query.where(
                or_(
                    MaintenanceRequest.reported_by_user_id == user.id,
                    MaintenanceRequest.tenant_id == t_id,
                )
            )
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
                return MaintenanceListResponse(
                    items=[], total=0, page=page, limit=limit, pages=0
                )
            query = query.where(MaintenanceRequest.property_id.in_(all_props))

    if property_id is not None:
        query = query.where(MaintenanceRequest.property_id == property_id)
    if building_id is not None:
        query = query.where(MaintenanceRequest.building_id == building_id)
    if unit_id is not None:
        query = query.where(MaintenanceRequest.unit_id == unit_id)
    if room_id is not None:
        query = query.where(MaintenanceRequest.room_id == room_id)
    if bed_id is not None:
        query = query.where(MaintenanceRequest.bed_id == bed_id)
    if tenant_id is not None:
        query = query.where(MaintenanceRequest.tenant_id == tenant_id)
    if household_id is not None:
        query = query.where(MaintenanceRequest.household_id == household_id)
    if category is not None:
        query = query.where(MaintenanceRequest.category == category)
    if priority is not None:
        query = query.where(MaintenanceRequest.priority == priority)
    if status is not None:
        query = query.where(MaintenanceRequest.status == status)
    if assigned_to_user_id is not None:
        query = query.where(MaintenanceRequest.assigned_to_user_id == assigned_to_user_id)
    if reported_by_user_id is not None:
        query = query.where(MaintenanceRequest.reported_by_user_id == reported_by_user_id)
    if date_from is not None:
        query = query.where(MaintenanceRequest.reported_at >= date_from)
    if date_to is not None:
        query = query.where(MaintenanceRequest.reported_at <= date_to)

    if search:
        term = f"%{search.strip()}%"
        query = query.where(
            or_(
                MaintenanceRequest.title.ilike(term),
                MaintenanceRequest.description.ilike(term),
            )
        )

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    pages = (total + limit - 1) // limit if limit > 0 else 0

    requests = db.scalars(
        query.order_by(MaintenanceRequest.reported_at.desc())
        .offset((page - 1) * limit)
        .limit(limit)
    ).all()

    items = [_build_maintenance_response(r, db) for r in requests]

    return MaintenanceListResponse(
        items=items, total=total, page=page, limit=limit, pages=pages
    )


def update_maintenance_request(
    db: Session, user: User, request_id: uuid.UUID, payload: MaintenanceUpdate
) -> MaintenanceResponse:
    """Update title, description, category, priority, or costs."""
    req = require_maintenance_request_access(db, user, request_id)

    is_mgr = is_admin(user) or can_manage_property(db, user, req.property)

    # Tenant restrictions: cannot change costs or reassign
    if not is_mgr and (
        payload.estimated_cost is not None or payload.actual_cost is not None
    ):
        raise ForbiddenError("Tenants cannot modify maintenance costs.")

    if payload.title is not None:
        req.title = payload.title.strip()
    if payload.description is not None:
        req.description = payload.description.strip()
    if payload.category is not None:
        req.category = payload.category
    if payload.priority is not None:
        req.priority = payload.priority

    # Re-validate location if changed
    if (
        payload.building_id is not None
        or payload.unit_id is not None
        or payload.room_id is not None
        or payload.bed_id is not None
    ):
        new_b = payload.building_id if payload.building_id is not None else req.building_id
        new_u = payload.unit_id if payload.unit_id is not None else req.unit_id
        new_r = payload.room_id if payload.room_id is not None else req.room_id
        new_bed = payload.bed_id if payload.bed_id is not None else req.bed_id
        _validate_location_hierarchy(db, req.property_id, new_b, new_u, new_r, new_bed)
        req.building_id = new_b
        req.unit_id = new_u
        req.room_id = new_r
        req.bed_id = new_bed

    if is_mgr:
        if payload.estimated_cost is not None:
            req.estimated_cost = payload.estimated_cost.quantize(Decimal("0.01"))
        if payload.actual_cost is not None:
            req.actual_cost = payload.actual_cost.quantize(Decimal("0.01"))

    db.commit()
    db.refresh(req)

    return _build_maintenance_response(req, db)


def transition_maintenance_status(
    db: Session, user: User, request_id: uuid.UUID, payload: MaintenanceStatusUpdate
) -> MaintenanceResponse:
    """Execute status transition with state machine validation and lifecycle timestamps."""
    req = require_maintenance_request_access(db, user, request_id)

    new_status = payload.status
    current_status = req.status

    if new_status == current_status:
        return _build_maintenance_response(req, db)

    is_mgr = is_admin(user) or can_manage_property(db, user, req.property)

    # Tenant can only CANCEL an OPEN/ACKNOWLEDGED request
    if not is_mgr:
        if new_status != MaintenanceStatus.CANCELLED:
            raise ForbiddenError("Tenants cannot advance maintenance status.")
        if current_status not in {MaintenanceStatus.OPEN, MaintenanceStatus.ACKNOWLEDGED}:
            raise ConflictError("Cannot cancel request once work is in progress.")

    # Validate transition
    allowed = VALID_TRANSITIONS.get(current_status, set())
    if new_status not in allowed:
        msg = f"Invalid maintenance status transition from {current_status} to {new_status}."
        raise ConflictError(msg)

    # Record timestamps
    now = _utc_now()
    if new_status == MaintenanceStatus.ACKNOWLEDGED and req.acknowledged_at is None:
        req.acknowledged_at = now
    elif new_status == MaintenanceStatus.IN_PROGRESS and req.started_at is None:
        req.started_at = now
    elif new_status == MaintenanceStatus.RESOLVED:
        req.resolved_at = now
    elif new_status == MaintenanceStatus.CLOSED:
        req.closed_at = now

    req.status = new_status

    status_recipients: set[uuid.UUID] = set()
    if req.reported_by_user_id and req.reported_by_user_id != user.id:
        status_recipients.add(req.reported_by_user_id)
    if req.tenant_id:
        t_user_id = notification_service.get_tenant_user_id(db, req.tenant_id)
        if t_user_id and t_user_id != user.id:
            status_recipients.add(t_user_id)

    if status_recipients:
        notification_service.notify_maintenance_status_changed(
            db, req.id, new_status.value, req.title, status_recipients
        )

    db.commit()
    db.refresh(req)

    return _build_maintenance_response(req, db)


def cancel_maintenance_request(
    db: Session, user: User, request_id: uuid.UUID
) -> MaintenanceResponse:
    """Convenience endpoint to cancel a maintenance request."""
    return transition_maintenance_status(
        db, user, request_id, MaintenanceStatusUpdate(status=MaintenanceStatus.CANCELLED)
    )


def assign_maintenance_request(
    db: Session, user: User, request_id: uuid.UUID, payload: MaintenanceAssignment
) -> MaintenanceResponse:
    """Assign or reassign request to an authorized manager/owner/admin user."""
    req = require_maintenance_request_access(db, user, request_id)

    if not (is_admin(user) or can_manage_property(db, user, req.property)):
        raise ForbiddenError("Only property managers can assign maintenance requests.")

    if payload.assigned_to_user_id is not None:
        assigned_user = db.get(User, payload.assigned_to_user_id)
        if assigned_user is None:
            raise NotFoundError("Assigned user not found.")
        if assigned_user.has_role("tenant") and not (
            assigned_user.has_role("admin")
            or assigned_user.has_role("property_manager")
            or assigned_user.has_role("property_owner")
        ):
            raise ConflictError("Cannot assign maintenance request to a tenant.")
        req.assigned_to_user_id = assigned_user.id
    else:
        req.assigned_to_user_id = None

    if req.assigned_to_user_id is not None and req.assigned_to_user_id != user.id:
        notification_service.notify_maintenance_assigned(
            db, req.id, req.assigned_to_user_id, req.title
        )

    db.commit()
    db.refresh(req)

    return _build_maintenance_response(req, db)


def add_maintenance_note(
    db: Session, user: User, request_id: uuid.UUID, payload: MaintenanceNoteCreate
) -> MaintenanceNoteResponse:
    """Add a normal or internal note to a maintenance request."""
    req = require_maintenance_request_access(db, user, request_id)

    is_mgr = is_admin(user) or can_manage_property(db, user, req.property)

    is_internal = payload.is_internal
    if not is_mgr:
        if is_internal:
            raise ForbiddenError("Tenants cannot create internal notes.")
        is_internal = False

    note = MaintenanceNote(
        maintenance_request_id=req.id,
        author_user_id=user.id,
        note=payload.note.strip(),
        is_internal=is_internal,
    )
    db.add(note)
    db.commit()
    db.refresh(note)

    return _build_note_response(note)


def get_maintenance_notes(
    db: Session, user: User, request_id: uuid.UUID
) -> list[MaintenanceNoteResponse]:
    """List notes on a request with role privacy filtering."""
    req = require_maintenance_request_access(db, user, request_id)
    detail = _build_detail_response(req, user, db)
    return detail.notes


def get_maintenance_stats(
    db: Session, user: User, property_id: uuid.UUID | None = None
) -> MaintenanceStatsResponse:
    """Get high-level status counts for maintenance operational dashboards."""
    list_res = list_maintenance_requests(db, user, property_id=property_id, limit=1000)
    items = list_res.items

    total = len(items)
    open_cnt = sum(1 for r in items if r.status == MaintenanceStatus.OPEN)
    in_progress_cnt = sum(1 for r in items if r.status == MaintenanceStatus.IN_PROGRESS)
    high_urgent_cnt = sum(
        1 for r in items if r.priority in {MaintenancePriority.HIGH, MaintenancePriority.URGENT}
    )
    resolved_cnt = sum(1 for r in items if r.status == MaintenanceStatus.RESOLVED)
    closed_cnt = sum(1 for r in items if r.status == MaintenanceStatus.CLOSED)

    return MaintenanceStatsResponse(
        total=total,
        open=open_cnt,
        in_progress=in_progress_cnt,
        high_urgent=high_urgent_cnt,
        resolved=resolved_cnt,
        closed=closed_cnt,
    )


def get_my_maintenance_requests(
    db: Session, user: User, page: int = 1, limit: int = 10
) -> MaintenanceListResponse:
    """Get maintenance requests reported by the current user or tenant."""
    return list_maintenance_requests(db, user, page=page, limit=limit)
