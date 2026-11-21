"""Settlements API endpoints."""

from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, get_db
from app.models.enums import SettlementStatus
from app.models.user import User
from app.schemas.expense import (
    SettlementCreate,
    SettlementListResponse,
    SettlementResponse,
)
from app.services import expense_service

router = APIRouter(prefix="/settlements", tags=["Settlements"])


@router.post("", response_model=SettlementResponse, status_code=status.HTTP_201_CREATED)
def create_settlement(
    payload: SettlementCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SettlementResponse:
    """Create a new debt settlement transaction record between two household members."""
    return expense_service.create_settlement(db, current_user, payload)


@router.get("", response_model=SettlementListResponse)
def list_settlements(
    household_id: uuid.UUID | None = Query(None),
    from_tenant_id: uuid.UUID | None = Query(None),
    to_tenant_id: uuid.UUID | None = Query(None),
    status: SettlementStatus | None = Query(None),
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SettlementListResponse:
    """List debt settlements with filtering and pagination."""
    return expense_service.list_settlements(
        db,
        current_user,
        household_id=household_id,
        from_tenant_id=from_tenant_id,
        to_tenant_id=to_tenant_id,
        status=status,
        date_from=date_from,
        date_to=date_to,
        page=page,
        limit=limit,
    )


@router.get("/{settlement_id}", response_model=SettlementResponse)
def get_settlement_detail(
    settlement_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SettlementResponse:
    """Get details of a single settlement record."""
    return expense_service.get_settlement_detail(db, current_user, settlement_id)


@router.post("/{settlement_id}/complete", response_model=SettlementResponse)
def complete_settlement(
    settlement_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SettlementResponse:
    """Mark a pending debt settlement as COMPLETED."""
    return expense_service.complete_settlement(db, current_user, settlement_id)


@router.post("/{settlement_id}/cancel", response_model=SettlementResponse)
def cancel_settlement(
    settlement_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SettlementResponse:
    """Cancel a pending debt settlement."""
    return expense_service.cancel_settlement(db, current_user, settlement_id)
