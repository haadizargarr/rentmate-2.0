"""Tenant and Tenancy ORM models."""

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
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel
from app.models.enums import TenancyStatus, TenantStatus
from app.models.property import Bed, Building, Property, Room, Unit


class Tenant(BaseModel):
    """A tenant profile (renter). Holds personal & contact details."""

    __tablename__ = "tenants"
    __table_args__ = (
        CheckConstraint("length(first_name) > 0", name="chk_tenant_first_name_not_empty"),
        CheckConstraint("length(last_name) > 0", name="chk_tenant_last_name_not_empty"),
    )

    workspace_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    owner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    last_name: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    date_of_birth: Mapped[date | None] = mapped_column(Date, nullable=True)
    gender: Mapped[str | None] = mapped_column(String(32), nullable=True)
    identification_number: Mapped[str | None] = mapped_column(String(100), nullable=True)
    emergency_contact_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    emergency_contact_phone: Mapped[str | None] = mapped_column(String(32), nullable=True)
    emergency_contact_relationship: Mapped[str | None] = mapped_column(String(100), nullable=True)
    status: Mapped[TenantStatus] = mapped_column(
        String(32), default=TenantStatus.ACTIVE, nullable=False
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Relationships
    tenancies: Mapped[list[Tenancy]] = relationship(
        back_populates="tenant",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Tenant id={self.id} name={self.full_name} status={self.status}>"


class Tenancy(BaseModel):
    """An occupancy / lease record for a tenant in a property/building/unit/room/bed."""

    __tablename__ = "tenancies"
    __table_args__ = (
        CheckConstraint("monthly_rent >= 0", name="chk_tenancy_rent_non_negative"),
        CheckConstraint("security_deposit >= 0", name="chk_tenancy_deposit_non_negative"),
        CheckConstraint(
            "end_date IS NULL OR end_date >= start_date",
            name="chk_tenancy_dates_valid",
        ),
        Index("ix_tenancies_occupancy_lookup", "property_id", "room_id", "bed_id", "status"),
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
    building_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("buildings.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    unit_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("units.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    room_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("rooms.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    bed_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("beds.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    status: Mapped[TenancyStatus] = mapped_column(
        String(32), default=TenancyStatus.ACTIVE, nullable=False
    )
    monthly_rent: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0"), nullable=False
    )
    security_deposit: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0"), nullable=False
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Relationships
    tenant: Mapped[Tenant] = relationship(back_populates="tenancies")
    property: Mapped[Property] = relationship()
    building: Mapped[Building | None] = relationship()
    unit: Mapped[Unit | None] = relationship()
    room: Mapped[Room | None] = relationship()
    bed: Mapped[Bed | None] = relationship()

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Tenancy id={self.id} tenant_id={self.tenant_id} status={self.status}>"
