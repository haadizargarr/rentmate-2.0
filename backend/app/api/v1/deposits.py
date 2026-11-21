"""Security Deposits API endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, require_permission
from app.models.user import User
from app.schemas.finance import (
    DepositSummaryOut,
    DepositTransactionCreate,
    DepositTransactionOut,
)
from app.services import finance_service

router = APIRouter(prefix="/deposits", tags=["Security Deposits"])


@router.post("", response_model=DepositTransactionOut, status_code=status.HTTP_201_CREATED)
def record_deposit_transaction(
    payload: DepositTransactionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("deposits.create")),
) -> DepositTransactionOut:
    """Record a security deposit transaction (payment, refund, or retention)."""
    tx = finance_service.record_deposit_transaction(db, current_user, payload)
    return DepositTransactionOut.model_validate(tx)


@router.get("/tenancy/{tenancy_id}", response_model=DepositSummaryOut)
def get_tenancy_deposit_summary(
    tenancy_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("deposits.view")),
) -> DepositSummaryOut:
    """Get security deposit breakdown and history for a tenancy."""
    return finance_service.get_deposit_summary(db, current_user, tenancy_id)
