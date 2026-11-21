"""Payments API endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, require_permission
from app.models.finance import Payment
from app.models.property import Property
from app.models.tenant import Tenancy, Tenant
from app.models.user import User
from app.schemas.common import Page, PaginationMeta
from app.schemas.finance import PaymentCreate, PaymentOut, ReceiptOut
from app.services import finance_service

router = APIRouter(prefix="/payments", tags=["Payments"])


def _to_payment_out(db: Session, payment: Payment) -> PaymentOut:
    out = PaymentOut.model_validate(payment)
    tenant = db.get(Tenant, payment.tenant_id)
    tenancy = db.get(Tenancy, payment.tenancy_id)
    prop = db.get(Property, tenancy.property_id) if tenancy else None

    if tenant:
        out.tenant_name = tenant.full_name
    if prop:
        out.property_name = prop.name
    return out


@router.post("", response_model=PaymentOut, status_code=status.HTTP_201_CREATED)
def record_payment(
    payload: PaymentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("payments.create")),
) -> PaymentOut:
    """Record a new payment transaction."""
    payment = finance_service.record_payment(db, current_user, payload)
    return _to_payment_out(db, payment)


@router.get("", response_model=Page[PaymentOut])
def list_payments(
    property_id: uuid.UUID | None = Query(None),
    tenancy_id: uuid.UUID | None = Query(None),
    tenant_id: uuid.UUID | None = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("payments.view")),
) -> Page[PaymentOut]:
    """List payment records."""
    payments, total = finance_service.list_payments(
        db,
        current_user,
        property_id=property_id,
        tenancy_id=tenancy_id,
        tenant_id=tenant_id,
        page=page,
        limit=limit,
    )
    items = [_to_payment_out(db, p) for p in payments]
    return Page(data=items, meta=PaginationMeta.build(page, limit, total))


@router.get("/{payment_id}", response_model=PaymentOut)
def get_payment(
    payment_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("payments.view")),
) -> PaymentOut:
    """Get specific payment details."""
    payment = finance_service.get_payment(db, current_user, payment_id)
    return _to_payment_out(db, payment)


@router.get("/{payment_id}/receipt", response_model=ReceiptOut)
def get_payment_receipt(
    payment_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("payments.view")),
) -> ReceiptOut:
    """Get printable receipt details for a payment."""
    return finance_service.get_payment_receipt(db, current_user, payment_id)
