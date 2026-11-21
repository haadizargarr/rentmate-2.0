"""Tenancy lease & occupancy API routes."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import require_roles
from app.models import Tenancy, User
from app.schemas.common import PaginationMeta
from app.schemas.tenant import (
    TenancyCreate,
    TenancyEnd,
    TenancyOut,
    TenancyTransfer,
    TenancyUpdate,
)
from app.services import tenant_service

router = APIRouter(tags=["Tenancies"])

MANAGE_ROLES = ("admin", "property_owner", "property_manager")
_manage_guard = require_roles(*MANAGE_ROLES)


def _to_tenancy_out(db: Session, tenancy: Tenancy) -> TenancyOut:
    out = TenancyOut.model_validate(tenancy)
    prop_name = tenancy.property.name if tenancy.property else None

    # Construct readable location summary
    loc_parts = []
    if tenancy.building:
        loc_parts.append(tenancy.building.name)
    if tenancy.unit:
        loc_parts.append(f"Unit {tenancy.unit.number}")
    if tenancy.room:
        loc_parts.append(f"Room {tenancy.room.number}")
    if tenancy.bed:
        loc_parts.append(f"Bed {tenancy.bed.number}")
    loc_summary = " • ".join(loc_parts) if loc_parts else "Property-level"

    return out.model_copy(
        update={
            "property_name": prop_name,
            "location_summary": loc_summary,
        }
    )


@router.get(
    "/tenancies",
    response_model=dict,
    summary="List tenancies",
)
def list_tenancies(
    page: int = Query(1, ge=1),
    limit: int = Query(25, ge=1, le=100),
    property_id: uuid.UUID | None = None,
    tenant_id: uuid.UUID | None = None,
    status: str | None = Query(None, pattern="^(UPCOMING|ACTIVE|ENDED|CANCELLED)$"),
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> dict:
    rows, total = tenant_service.list_tenancies(
        db, current_user, page, limit, property_id=property_id, tenant_id=tenant_id, status=status
    )
    items = [_to_tenancy_out(db, t) for t in rows]
    return {
        "data": items,
        "meta": PaginationMeta.build(page, limit, total).model_dump(),
    }


@router.post(
    "/tenancies",
    response_model=TenancyOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a tenancy lease",
)
def create_tenancy(
    data: TenancyCreate,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> TenancyOut:
    tenancy = tenant_service.create_tenancy(db, current_user, data)
    return _to_tenancy_out(db, tenancy)


@router.get(
    "/tenancies/{tenancy_id}",
    response_model=TenancyOut,
    summary="Get tenancy details",
)
def get_tenancy(
    tenancy_id: uuid.UUID,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> TenancyOut:
    tenancy = tenant_service.get_tenancy(db, current_user, tenancy_id)
    return _to_tenancy_out(db, tenancy)


@router.patch(
    "/tenancies/{tenancy_id}",
    response_model=TenancyOut,
    summary="Update tenancy details",
)
def update_tenancy(
    tenancy_id: uuid.UUID,
    data: TenancyUpdate,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> TenancyOut:
    tenancy = tenant_service.update_tenancy(db, current_user, tenancy_id, data)
    return _to_tenancy_out(db, tenancy)


@router.post(
    "/tenancies/{tenancy_id}/end",
    response_model=TenancyOut,
    summary="End an active tenancy",
)
def end_tenancy(
    tenancy_id: uuid.UUID,
    data: TenancyEnd,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> TenancyOut:
    tenancy = tenant_service.end_tenancy(db, current_user, tenancy_id, data)
    return _to_tenancy_out(db, tenancy)


@router.post(
    "/tenancies/{tenancy_id}/cancel",
    response_model=TenancyOut,
    summary="Cancel an upcoming tenancy",
)
def cancel_tenancy(
    tenancy_id: uuid.UUID,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> TenancyOut:
    tenancy = tenant_service.cancel_tenancy(db, current_user, tenancy_id)
    return _to_tenancy_out(db, tenancy)


@router.post(
    "/tenancies/{tenancy_id}/transfer",
    response_model=TenancyOut,
    summary="Transfer tenant to a new room/bed",
)
def transfer_tenancy(
    tenancy_id: uuid.UUID,
    data: TenancyTransfer,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> TenancyOut:
    new_tenancy = tenant_service.transfer_tenancy(db, current_user, tenancy_id, data)
    return _to_tenancy_out(db, new_tenancy)
