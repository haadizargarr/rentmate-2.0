"""Maintenance Management API endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, get_db, require_permission
from app.models.enums import (
    MaintenanceCategory,
    MaintenancePriority,
    MaintenanceStatus,
)
from app.models.user import User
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
from app.services import maintenance_service

router = APIRouter(prefix="/maintenance", tags=["Maintenance"])
property_router = APIRouter(prefix="/properties", tags=["Properties"])
household_router = APIRouter(prefix="/households", tags=["Households & Roommates"])
tenant_router = APIRouter(prefix="/tenants/me", tags=["Tenants & Tenancies"])


@router.post("", response_model=MaintenanceResponse, status_code=status.HTTP_201_CREATED)
def create_maintenance_request(
    payload: MaintenanceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("maintenance.create")),
) -> MaintenanceResponse:
    """Create a new maintenance request with location hierarchy validation."""
    return maintenance_service.create_maintenance_request(db, current_user, payload)


@router.get("/stats", response_model=MaintenanceStatsResponse)
def get_maintenance_stats(
    property_id: uuid.UUID | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> MaintenanceStatsResponse:
    """Get high-level status counts for maintenance operational dashboards."""
    return maintenance_service.get_maintenance_stats(db, current_user, property_id=property_id)


@router.get("", response_model=MaintenanceListResponse)
def list_maintenance_requests(
    property_id: uuid.UUID | None = Query(None),
    building_id: uuid.UUID | None = Query(None),
    unit_id: uuid.UUID | None = Query(None),
    room_id: uuid.UUID | None = Query(None),
    bed_id: uuid.UUID | None = Query(None),
    tenant_id: uuid.UUID | None = Query(None),
    household_id: uuid.UUID | None = Query(None),
    category: MaintenanceCategory | None = Query(None),
    priority: MaintenancePriority | None = Query(None),
    status: MaintenanceStatus | None = Query(None),
    assigned_to_user_id: uuid.UUID | None = Query(None),
    reported_by_user_id: uuid.UUID | None = Query(None),
    date_from: datetime | None = Query(None),
    date_to: datetime | None = Query(None),
    search: str | None = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> MaintenanceListResponse:
    """List maintenance requests with comprehensive filtering and pagination."""
    return maintenance_service.list_maintenance_requests(
        db,
        current_user,
        property_id=property_id,
        building_id=building_id,
        unit_id=unit_id,
        room_id=room_id,
        bed_id=bed_id,
        tenant_id=tenant_id,
        household_id=household_id,
        category=category,
        priority=priority,
        status=status,
        assigned_to_user_id=assigned_to_user_id,
        reported_by_user_id=reported_by_user_id,
        date_from=date_from,
        date_to=date_to,
        search=search,
        page=page,
        limit=limit,
    )


@router.get("/{request_id}", response_model=MaintenanceDetailResponse)
def get_maintenance_request(
    request_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> MaintenanceDetailResponse:
    """Get single maintenance request detail including notes (with role privacy)."""
    return maintenance_service.get_maintenance_request(db, current_user, request_id)


@router.patch("/{request_id}", response_model=MaintenanceResponse)
def update_maintenance_request(
    request_id: uuid.UUID,
    payload: MaintenanceUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> MaintenanceResponse:
    """Update maintenance request details, costs, or location hierarchy."""
    return maintenance_service.update_maintenance_request(
        db, current_user, request_id, payload
    )


@router.post("/{request_id}/status", response_model=MaintenanceResponse)
def transition_maintenance_status(
    request_id: uuid.UUID,
    payload: MaintenanceStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> MaintenanceResponse:
    """Advance or update maintenance status with lifecycle transition validation."""
    return maintenance_service.transition_maintenance_status(
        db, current_user, request_id, payload
    )


@router.post("/{request_id}/cancel", response_model=MaintenanceResponse)
def cancel_maintenance_request(
    request_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> MaintenanceResponse:
    """Cancel a maintenance request."""
    return maintenance_service.cancel_maintenance_request(db, current_user, request_id)


@router.post("/{request_id}/assign", response_model=MaintenanceResponse)
def assign_maintenance_request(
    request_id: uuid.UUID,
    payload: MaintenanceAssignment,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> MaintenanceResponse:
    """Assign maintenance request to an authorized staff/manager user."""
    return maintenance_service.assign_maintenance_request(
        db, current_user, request_id, payload
    )


@router.get("/{request_id}/notes", response_model=list[MaintenanceNoteResponse])
def get_maintenance_notes(
    request_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[MaintenanceNoteResponse]:
    """Get chronological progress notes for a maintenance request."""
    return maintenance_service.get_maintenance_notes(db, current_user, request_id)


@router.post(
    "/{request_id}/notes",
    response_model=MaintenanceNoteResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_maintenance_note(
    request_id: uuid.UUID,
    payload: MaintenanceNoteCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> MaintenanceNoteResponse:
    """Add a normal or internal progress note to a maintenance request."""
    return maintenance_service.add_maintenance_note(
        db, current_user, request_id, payload
    )


# Contextual Subroutes

@property_router.get("/{property_id}/maintenance", response_model=MaintenanceListResponse)
def list_property_maintenance(
    property_id: uuid.UUID,
    status: MaintenanceStatus | None = Query(None),
    priority: MaintenancePriority | None = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> MaintenanceListResponse:
    """List maintenance requests for a specific property."""
    return maintenance_service.list_maintenance_requests(
        db,
        current_user,
        property_id=property_id,
        status=status,
        priority=priority,
        page=page,
        limit=limit,
    )


@household_router.get("/{household_id}/maintenance", response_model=MaintenanceListResponse)
def list_household_maintenance(
    household_id: uuid.UUID,
    status: MaintenanceStatus | None = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> MaintenanceListResponse:
    """List maintenance requests for a specific household."""
    return maintenance_service.list_maintenance_requests(
        db,
        current_user,
        household_id=household_id,
        status=status,
        page=page,
        limit=limit,
    )


@tenant_router.get("/maintenance", response_model=MaintenanceListResponse)
def get_my_maintenance_requests(
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> MaintenanceListResponse:
    """List maintenance requests reported by the current tenant user."""
    return maintenance_service.get_my_maintenance_requests(
        db, current_user, page=page, limit=limit
    )
