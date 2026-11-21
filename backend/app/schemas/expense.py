"""Pydantic schemas for Phase 7 Shared Expenses and Settlements."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import (
    ExpenseCategory,
    ExpenseSplitType,
    ExpenseStatus,
    SettlementStatus,
)


class ParticipantSplitInput(BaseModel):
    """Input specification for an expense participant split."""

    tenant_id: uuid.UUID
    custom_amount: Decimal | None = Field(
        None, ge=0, max_digits=12, decimal_places=2
    )
    percentage: Decimal | None = Field(
        None, ge=0, le=100, max_digits=5, decimal_places=2
    )


class ExpenseCreate(BaseModel):
    """Schema for creating a new shared expense."""

    household_id: uuid.UUID
    payer_tenant_id: uuid.UUID
    title: str = Field(..., min_length=1, max_length=150)
    description: str | None = Field(None, max_length=2000)
    category: ExpenseCategory = ExpenseCategory.OTHER
    total_amount: Decimal = Field(..., gt=0, max_digits=12, decimal_places=2)
    expense_date: date
    split_type: ExpenseSplitType = ExpenseSplitType.EQUAL
    participants: list[ParticipantSplitInput] = Field(..., min_length=1)


class ExpenseUpdate(BaseModel):
    """Schema for updating an active shared expense."""

    title: str | None = Field(None, min_length=1, max_length=150)
    description: str | None = Field(None, max_length=2000)
    category: ExpenseCategory | None = None
    total_amount: Decimal | None = Field(None, gt=0, max_digits=12, decimal_places=2)
    expense_date: date | None = None
    split_type: ExpenseSplitType | None = None
    participants: list[ParticipantSplitInput] | None = Field(None, min_length=1)


class ExpenseParticipantResponse(BaseModel):
    """Schema for an expense participant response."""

    id: uuid.UUID
    expense_id: uuid.UUID
    tenant_id: uuid.UUID
    tenant_name: str | None = None
    split_type: ExpenseSplitType
    share_amount: Decimal
    share_percentage: Decimal | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class ExpenseResponse(BaseModel):
    """Schema for a shared expense response."""

    id: uuid.UUID
    household_id: uuid.UUID
    payer_tenant_id: uuid.UUID
    payer_name: str | None = None
    title: str
    description: str | None = None
    category: ExpenseCategory
    total_amount: Decimal
    expense_date: date
    status: ExpenseStatus
    created_by_user_id: uuid.UUID
    created_at: datetime | None = None
    updated_at: datetime | None = None
    participants: list[ExpenseParticipantResponse] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


class ExpenseListResponse(BaseModel):
    """Paginated response for shared expenses."""

    items: list[ExpenseResponse]
    total: int
    page: int
    limit: int
    pages: int


class TenantBalanceItem(BaseModel):
    """Calculated balance summary for an individual household member."""

    tenant_id: uuid.UUID
    tenant_name: str
    total_paid: Decimal
    total_share: Decimal
    net_balance: Decimal  # Positive = owed to tenant (credit), Negative = owes (debt)
    status_label: str  # "You owe ₹X", "You are owed ₹X", or "Settled"


class HouseholdBalanceResponse(BaseModel):
    """Combined household balance summary for all active household members."""

    household_id: uuid.UUID
    household_name: str
    total_expenses: Decimal
    balances: list[TenantBalanceItem]
    net_sum: Decimal = Decimal("0.00")


class SettlementSuggestionResponse(BaseModel):
    """Suggested payment settlement between two household members."""

    household_id: uuid.UUID
    from_tenant_id: uuid.UUID
    from_tenant_name: str
    to_tenant_id: uuid.UUID
    to_tenant_name: str
    amount: Decimal


class SettlementCreate(BaseModel):
    """Schema for recording a debt settlement."""

    household_id: uuid.UUID
    from_tenant_id: uuid.UUID
    to_tenant_id: uuid.UUID
    amount: Decimal = Field(..., gt=0, max_digits=12, decimal_places=2)
    settlement_date: date | None = None
    notes: str | None = Field(None, max_length=2000)


class SettlementResponse(BaseModel):
    """Schema for a settlement record response."""

    id: uuid.UUID
    household_id: uuid.UUID
    from_tenant_id: uuid.UUID
    from_tenant_name: str | None = None
    to_tenant_id: uuid.UUID
    to_tenant_name: str | None = None
    amount: Decimal
    status: SettlementStatus
    settlement_date: date | None = None
    notes: str | None = None
    created_by_user_id: uuid.UUID
    created_at: datetime | None = None
    updated_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)


class SettlementListResponse(BaseModel):
    """Paginated response for settlements."""

    items: list[SettlementResponse]
    total: int
    page: int
    limit: int
    pages: int
