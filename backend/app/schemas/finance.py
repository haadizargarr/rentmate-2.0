"""Pydantic schemas for Phase 5 Finance: Rent charges, Payments, Deposits & Summaries."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import (
    DepositStatus,
    DepositTransactionType,
    PaymentMethod,
    PaymentStatus,
    RentChargeStatus,
)


class RentChargeCreate(BaseModel):
    tenancy_id: uuid.UUID
    billing_period_start: date
    billing_period_end: date
    due_date: date
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    description: str | None = Field(None, max_length=255)
    notes: str | None = Field(None, max_length=4000)

    @model_validator(mode="after")
    def validate_dates(self) -> RentChargeCreate:
        if self.billing_period_end < self.billing_period_start:
            raise ValueError("billing_period_end cannot be earlier than billing_period_start.")
        return self


class RentChargeGenerate(BaseModel):
    tenancy_id: uuid.UUID
    year: int = Field(ge=2000, le=2100)
    month: int = Field(ge=1, le=12)
    due_date: date | None = None
    prorate: bool = False


class RentChargeUpdate(BaseModel):
    due_date: date | None = None
    description: str | None = Field(None, max_length=255)
    notes: str | None = Field(None, max_length=4000)


class RentChargeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tenancy_id: uuid.UUID
    tenant_id: uuid.UUID
    property_id: uuid.UUID
    billing_period_start: date
    billing_period_end: date
    due_date: date
    amount: Decimal
    paid_amount: Decimal
    outstanding_amount: Decimal
    status: RentChargeStatus
    description: str | None
    notes: str | None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    tenant_name: str | None = None
    property_name: str | None = None
    location_summary: str | None = None


class PaymentCreate(BaseModel):
    rent_charge_id: uuid.UUID | None = None
    tenancy_id: uuid.UUID
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    payment_date: date
    payment_method: PaymentMethod = PaymentMethod.CASH
    reference_number: str | None = Field(None, max_length=100)
    notes: str | None = Field(None, max_length=4000)


class PaymentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    rent_charge_id: uuid.UUID | None
    tenancy_id: uuid.UUID
    tenant_id: uuid.UUID
    amount: Decimal
    payment_date: date
    payment_method: PaymentMethod
    reference_number: str | None
    receipt_number: str
    status: PaymentStatus
    notes: str | None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    tenant_name: str | None = None
    property_name: str | None = None


class ReceiptOut(BaseModel):
    receipt_number: str
    payment_id: uuid.UUID
    payment_date: date
    amount: Decimal
    payment_method: PaymentMethod
    reference_number: str | None
    status: PaymentStatus
    tenant_id: uuid.UUID
    tenant_name: str
    tenant_email: str
    property_id: uuid.UUID
    property_name: str
    location_summary: str | None = None
    rent_charge_id: uuid.UUID | None = None
    rent_charge_description: str | None = None
    billing_period_summary: str | None = None
    remaining_charge_balance: Decimal = Decimal("0.00")
    notes: str | None = None


class DepositTransactionCreate(BaseModel):
    tenancy_id: uuid.UUID
    transaction_type: DepositTransactionType
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    transaction_date: date
    payment_method: PaymentMethod | None = None
    reference_number: str | None = Field(None, max_length=100)
    notes: str | None = Field(None, max_length=4000)


class DepositTransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tenancy_id: uuid.UUID
    tenant_id: uuid.UUID
    transaction_type: DepositTransactionType
    amount: Decimal
    transaction_date: date
    payment_method: PaymentMethod | None
    reference_number: str | None
    notes: str | None
    created_at: datetime | None = None


class DepositSummaryOut(BaseModel):
    tenancy_id: uuid.UUID
    tenant_id: uuid.UUID
    tenant_name: str
    property_name: str
    agreed_deposit: Decimal
    total_received: Decimal
    total_refunded: Decimal
    total_retained: Decimal
    current_held: Decimal
    outstanding_balance: Decimal
    status: DepositStatus
    transactions: list[DepositTransactionOut] = Field(default_factory=list)


class FinancialSummaryOut(BaseModel):
    total_rent_charged: Decimal
    total_rent_paid: Decimal
    total_outstanding: Decimal
    total_overdue: Decimal
    deposit_agreed: Decimal
    deposit_held: Decimal
    deposit_outstanding: Decimal
    pending_charges_count: int
    overdue_charges_count: int
