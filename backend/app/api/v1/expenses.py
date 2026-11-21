"""Shared Expenses API endpoints."""

from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, get_db, require_permission
from app.models.enums import ExpenseCategory, ExpenseStatus
from app.models.user import User
from app.schemas.expense import (
    ExpenseCreate,
    ExpenseListResponse,
    ExpenseParticipantResponse,
    ExpenseResponse,
    ExpenseUpdate,
    HouseholdBalanceResponse,
    SettlementSuggestionResponse,
)
from app.services import expense_service

router = APIRouter(prefix="/expenses", tags=["Shared Expenses"])
household_router = APIRouter(prefix="/households", tags=["Households & Roommates"])
tenant_router = APIRouter(prefix="/tenants/me", tags=["Tenants & Tenancies"])


@router.post("", response_model=ExpenseResponse, status_code=status.HTTP_201_CREATED)
def create_expense(
    payload: ExpenseCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("shared_expenses.create")),
) -> ExpenseResponse:
    """Create a new shared household expense and calculate participant split shares."""
    return expense_service.create_expense(db, current_user, payload)


@router.get("", response_model=ExpenseListResponse)
def list_expenses(
    household_id: uuid.UUID | None = Query(None),
    category: ExpenseCategory | None = Query(None),
    status: ExpenseStatus | None = Query(None),
    payer_tenant_id: uuid.UUID | None = Query(None),
    participant_tenant_id: uuid.UUID | None = Query(None),
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    search: str | None = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ExpenseListResponse:
    """List shared expenses with filters and pagination."""
    return expense_service.list_expenses(
        db,
        current_user,
        household_id=household_id,
        category=category,
        status=status,
        payer_tenant_id=payer_tenant_id,
        participant_tenant_id=participant_tenant_id,
        date_from=date_from,
        date_to=date_to,
        search=search,
        page=page,
        limit=limit,
    )


@router.get("/{expense_id}", response_model=ExpenseResponse)
def get_expense_detail(
    expense_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ExpenseResponse:
    """Get detailed information for a single shared expense."""
    return expense_service.get_expense_detail(db, current_user, expense_id)


@router.patch("/{expense_id}", response_model=ExpenseResponse)
def update_expense(
    expense_id: uuid.UUID,
    payload: ExpenseUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ExpenseResponse:
    """Update active shared expense details and recalculate participant split shares."""
    return expense_service.update_expense(db, current_user, expense_id, payload)


@router.post("/{expense_id}/cancel", response_model=ExpenseResponse)
def cancel_expense(
    expense_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ExpenseResponse:
    """Cancel an active shared expense to remove it from active balance calculations."""
    return expense_service.cancel_expense(db, current_user, expense_id)


@router.get("/{expense_id}/participants", response_model=list[ExpenseParticipantResponse])
def get_expense_participants(
    expense_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ExpenseParticipantResponse]:
    """Get list of participant obligations for a shared expense."""
    detail = expense_service.get_expense_detail(db, current_user, expense_id)
    return detail.participants


# Household Subroutes

@household_router.get("/{household_id}/expenses", response_model=ExpenseListResponse)
def list_household_expenses(
    household_id: uuid.UUID,
    category: ExpenseCategory | None = Query(None),
    status: ExpenseStatus | None = Query(None),
    payer_tenant_id: uuid.UUID | None = Query(None),
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ExpenseListResponse:
    """Get all shared expenses for a specific household."""
    return expense_service.list_expenses(
        db,
        current_user,
        household_id=household_id,
        category=category,
        status=status,
        payer_tenant_id=payer_tenant_id,
        date_from=date_from,
        date_to=date_to,
        page=page,
        limit=limit,
    )


@household_router.get("/{household_id}/balances", response_model=HouseholdBalanceResponse)
def get_household_balances(
    household_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HouseholdBalanceResponse:
    """Calculate current household net balances across all active members."""
    return expense_service.calculate_household_balances(db, current_user, household_id)


@household_router.get(
    "/{household_id}/settlement-suggestions",
    response_model=list[SettlementSuggestionResponse],
)
def get_household_settlement_suggestions(
    household_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[SettlementSuggestionResponse]:
    """Get optimized debt settlement suggestions matching debtors to creditors."""
    return expense_service.get_settlement_suggestions(db, current_user, household_id)


# Tenant Subroutes

@tenant_router.get("/expenses", response_model=ExpenseListResponse)
def get_my_expenses(
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ExpenseListResponse:
    """Get shared expenses for the currently logged in tenant."""
    return expense_service.get_my_expenses(db, current_user, page=page, limit=limit)


@tenant_router.get("/balances", response_model=HouseholdBalanceResponse | None)
def get_my_balances(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HouseholdBalanceResponse | None:
    """Get active household balance summary for the currently logged in tenant."""
    return expense_service.get_my_balances(db, current_user)
