"""Rent charge API endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, require_permission
from app.models.enums import RentChargeStatus
from app.models.finance import RentCharge
from app.models.property import Property
from app.models.tenant import Tenancy, Tenant
from app.models.user import User
from app.schemas.common import Page, PaginationMeta
from app.schemas.finance import (
    RentChargeCreate,
    RentChargeGenerate,
    RentChargeOut,
    RentChargeUpdate,
)
from app.services import finance_service

router = APIRouter(prefix="/rent-charges", tags=["Rent Charges"])


def _to_rent_charge_out(db: Session, charge: RentCharge) -> RentChargeOut:
    out = RentChargeOut.model_validate(charge)
    tenant = db.get(Tenant, charge.tenant_id)
    prop = db.get(Property, charge.property_id)
    tenancy = db.get(Tenancy, charge.tenancy_id)

    if tenant:
        out.tenant_name = tenant.full_name
    if prop:
        out.property_name = prop.name
    if tenancy:
        out.location_summary = f"Property: {prop.name if prop else 'N/A'}"
    return out


@router.post("", response_model=RentChargeOut, status_code=status.HTTP_201_CREATED)
def create_rent_charge(
    payload: RentChargeCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("rent_charges.create")),
) -> RentChargeOut:
    """Create a new rent charge for a tenancy."""
    charge = finance_service.create_rent_charge(db, current_user, payload)
    return _to_rent_charge_out(db, charge)


@router.post("/generate", response_model=RentChargeOut, status_code=status.HTTP_201_CREATED)
def generate_monthly_rent_charge(
    payload: RentChargeGenerate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("rent_charges.create")),
) -> RentChargeOut:
    """Generate a monthly rent charge for a tenancy."""
    charge = finance_service.generate_rent_charge_for_month(db, current_user, payload)
    return _to_rent_charge_out(db, charge)


@router.get("", response_model=Page[RentChargeOut])
def list_rent_charges(
    property_id: uuid.UUID | None = Query(None),
    tenancy_id: uuid.UUID | None = Query(None),
    tenant_id: uuid.UUID | None = Query(None),
    status: RentChargeStatus | None = Query(None),
    overdue_only: bool = Query(False),
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("rent_charges.view")),
) -> Page[RentChargeOut]:
    """List rent charges with filtering & RBAC scoping."""
    charges, total = finance_service.list_rent_charges(
        db,
        current_user,
        property_id=property_id,
        tenancy_id=tenancy_id,
        tenant_id=tenant_id,
        status=status,
        overdue_only=overdue_only,
        page=page,
        limit=limit,
    )
    items = [_to_rent_charge_out(db, c) for c in charges]
    return Page(data=items, meta=PaginationMeta.build(page, limit, total))


@router.get("/{charge_id}", response_model=RentChargeOut)
def get_rent_charge(
    charge_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("rent_charges.view")),
) -> RentChargeOut:
    """Get a specific rent charge."""
    charge = finance_service.get_rent_charge(db, current_user, charge_id)
    return _to_rent_charge_out(db, charge)


@router.patch("/{charge_id}", response_model=RentChargeOut)
def update_rent_charge(
    charge_id: uuid.UUID,
    payload: RentChargeUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("rent_charges.edit")),
) -> RentChargeOut:
    """Update allowed fields of a rent charge."""
    charge = finance_service.update_rent_charge(db, current_user, charge_id, payload)
    return _to_rent_charge_out(db, charge)


@router.post("/{charge_id}/cancel", response_model=RentChargeOut)
def cancel_rent_charge(
    charge_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("rent_charges.delete")),
) -> RentChargeOut:
    """Cancel a rent charge."""
    charge = finance_service.cancel_rent_charge(db, current_user, charge_id)
    return _to_rent_charge_out(db, charge)
