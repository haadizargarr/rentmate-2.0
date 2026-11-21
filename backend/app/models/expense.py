"""Shared Expense, ExpenseParticipant, and Settlement ORM models."""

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
    ExpenseCategory,
    ExpenseSplitType,
    ExpenseStatus,
    SettlementStatus,
)
from app.models.household import Household
from app.models.tenant import Tenant
from app.models.user import User


class SharedExpense(BaseModel):
    """A shared household expense paid by one member and split among participants."""

    __tablename__ = "shared_expenses"
    __table_args__ = (
        CheckConstraint("total_amount > 0", name="chk_shared_expense_amount_positive"),
        CheckConstraint("length(title) > 0", name="chk_shared_expense_title_not_empty"),
        Index("ix_shared_expenses_household_id", "household_id"),
        Index("ix_shared_expenses_payer_tenant_id", "payer_tenant_id"),
        Index("ix_shared_expenses_category", "category"),
        Index("ix_shared_expenses_expense_date", "expense_date"),
        Index("ix_shared_expenses_status", "status"),
    )

    household_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("households.id", ondelete="CASCADE"),
        nullable=False,
    )
    payer_tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[ExpenseCategory] = mapped_column(
        String(50), default=ExpenseCategory.OTHER, nullable=False
    )
    total_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False
    )
    expense_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[ExpenseStatus] = mapped_column(
        String(32), default=ExpenseStatus.ACTIVE, nullable=False
    )
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Relationships
    household: Mapped[Household] = relationship()
    payer: Mapped[Tenant] = relationship()
    created_by_user: Mapped[User] = relationship()

    participants: Mapped[list[ExpenseParticipant]] = relationship(
        back_populates="expense",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"<SharedExpense id={self.id} title={self.title} "
            f"total={self.total_amount} status={self.status}>"
        )



class ExpenseParticipant(BaseModel):
    """Share obligation of a specific household tenant in a shared expense."""

    __tablename__ = "expense_participants"
    __table_args__ = (
        CheckConstraint("share_amount >= 0", name="chk_participant_share_amount_non_negative"),
        CheckConstraint(
            "share_percentage IS NULL OR (share_percentage >= 0 AND share_percentage <= 100)",
            name="chk_participant_share_percentage_valid",
        ),
        UniqueConstraint("expense_id", "tenant_id", name="uq_expense_participant_tenant"),
        Index("ix_expense_participants_expense_id", "expense_id"),
        Index("ix_expense_participants_tenant_id", "tenant_id"),
    )

    expense_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("shared_expenses.id", ondelete="CASCADE"),
        nullable=False,
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
    )
    split_type: Mapped[ExpenseSplitType] = mapped_column(
        String(32), nullable=False
    )
    share_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False
    )
    share_percentage: Mapped[Decimal | None] = mapped_column(
        Numeric(5, 2), nullable=True
    )

    # Relationships
    expense: Mapped[SharedExpense] = relationship(back_populates="participants")
    tenant: Mapped[Tenant] = relationship()

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"<ExpenseParticipant id={self.id} tenant_id={self.tenant_id} "
            f"share={self.share_amount}>"
        )



class Settlement(BaseModel):
    """Debt settlement payment between two household tenants."""

    __tablename__ = "settlements"
    __table_args__ = (
        CheckConstraint("amount > 0", name="chk_settlement_amount_positive"),
        CheckConstraint("from_tenant_id != to_tenant_id", name="chk_settlement_distinct_tenants"),
        Index("ix_settlements_household_id", "household_id"),
        Index("ix_settlements_from_tenant_id", "from_tenant_id"),
        Index("ix_settlements_to_tenant_id", "to_tenant_id"),
        Index("ix_settlements_status", "status"),
    )

    household_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("households.id", ondelete="CASCADE"),
        nullable=False,
    )
    from_tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
    )
    to_tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
    )
    amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), nullable=False
    )
    status: Mapped[SettlementStatus] = mapped_column(
        String(32), default=SettlementStatus.PENDING, nullable=False
    )
    settlement_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Relationships
    household: Mapped[Household] = relationship()
    from_tenant: Mapped[Tenant] = relationship(foreign_keys=[from_tenant_id])
    to_tenant: Mapped[Tenant] = relationship(foreign_keys=[to_tenant_id])
    created_by_user: Mapped[User] = relationship()

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"<Settlement id={self.id} from={self.from_tenant_id} "
            f"to={self.to_tenant_id} amount={self.amount} status={self.status}>"
        )

