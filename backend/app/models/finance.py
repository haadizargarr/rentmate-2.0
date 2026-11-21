"""Financial ORM models: Rent charges, Payments, and Deposit transactions."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel
from app.models.enums import (
    DepositTransactionType,
    PaymentMethod,
    PaymentStatus,
    RentChargeStatus,
)
from app.models.property import Property
from app.models.tenant import Tenancy, Tenant


class RentCharge(BaseModel):
    """Represents a rent amount billed to a tenancy for a specific billing period."""

    __tablename__ = "rent_charges"
    __table_args__ = (
        CheckConstraint("amount >= 0", name="chk_rent_charge_amount_non_negative"),
        CheckConstraint("paid_amount >= 0", name="chk_rent_charge_paid_amount_non_negative"),
        CheckConstraint(
            "billing_period_end >= billing_period_start",
            name="chk_rent_charge_billing_period_valid",
        ),
        UniqueConstraint(
            "tenancy_id",
            "billing_period_start",
            "billing_period_end",
            name="uq_rent_charge_tenancy_billing_period",
        ),
        Index("ix_rent_charges_due_status", "due_date", "status"),
    )

    tenancy_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenancies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    property_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("properties.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    billing_period_start: Mapped[date] = mapped_column(Date, nullable=False)
    billing_period_end: Mapped[date] = mapped_column(Date, nullable=False)
    due_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    paid_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0.00"), nullable=False
    )
    status: Mapped[RentChargeStatus] = mapped_column(
        String(32), default=RentChargeStatus.PENDING, nullable=False, index=True
    )
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    @property
    def outstanding_amount(self) -> Decimal:
        return max(Decimal("0.00"), self.amount - self.paid_amount)

    # Relationships
    tenancy: Mapped[Tenancy] = relationship()
    tenant: Mapped[Tenant] = relationship()
    property: Mapped[Property] = relationship()
    payments: Mapped[list[Payment]] = relationship(
        back_populates="rent_charge",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"<RentCharge id={self.id} tenancy_id={self.tenancy_id} "
            f"amount={self.amount} status={self.status}>"
        )


class Payment(BaseModel):
    """Represents a payment transaction recorded against a rent charge / tenancy."""

    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint("amount > 0", name="chk_payment_amount_positive"),
    )

    rent_charge_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("rent_charges.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    tenancy_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenancies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    payment_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    payment_method: Mapped[PaymentMethod] = mapped_column(
        String(32), default=PaymentMethod.CASH, nullable=False
    )
    reference_number: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    receipt_number: Mapped[str] = mapped_column(
        String(100), nullable=False, unique=True, index=True
    )
    status: Mapped[PaymentStatus] = mapped_column(
        String(32), default=PaymentStatus.COMPLETED, nullable=False, index=True
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Relationships
    rent_charge: Mapped[RentCharge | None] = relationship(back_populates="payments")
    tenancy: Mapped[Tenancy] = relationship()
    tenant: Mapped[Tenant] = relationship()

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"<Payment id={self.id} receipt={self.receipt_number} "
            f"amount={self.amount} status={self.status}>"
        )


class DepositTransaction(BaseModel):
    """Represents a security deposit financial record (Payment, Refund, Retention)."""

    __tablename__ = "deposit_transactions"
    __table_args__ = (
        CheckConstraint("amount > 0", name="chk_deposit_tx_amount_positive"),
    )

    tenancy_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenancies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    transaction_type: Mapped[DepositTransactionType] = mapped_column(
        String(32), nullable=False, index=True
    )
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    transaction_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    payment_method: Mapped[PaymentMethod | None] = mapped_column(String(32), nullable=True)
    reference_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Relationships
    tenancy: Mapped[Tenancy] = relationship()
    tenant: Mapped[Tenant] = relationship()

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"<DepositTransaction id={self.id} type={self.transaction_type} "
            f"amount={self.amount}>"
        )
