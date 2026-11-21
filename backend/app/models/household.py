"""Household and HouseholdMembership ORM models."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel
from app.models.enums import (
    HouseholdMemberRole,
    HouseholdMembershipStatus,
    HouseholdStatus,
)
from app.models.property import Building, Property, Room, Unit
from app.models.tenant import Tenancy, Tenant


class Household(BaseModel):
    """Group of tenants sharing a living arrangement (apartment, PG room, unit, etc.)."""

    __tablename__ = "households"
    __table_args__ = (
        CheckConstraint("length(name) > 0", name="chk_household_name_not_empty"),
        Index("ix_households_workspace_id", "workspace_id"),
        Index("ix_households_owner_id", "owner_id"),
        Index("ix_households_property_id", "property_id"),
        Index("ix_households_status", "status"),
    )

    workspace_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=True,
    )
    owner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    property_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("properties.id", ondelete="CASCADE"),
        nullable=False,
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
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[HouseholdStatus] = mapped_column(
        String(32), default=HouseholdStatus.ACTIVE, nullable=False
    )

    # Relationships
    property: Mapped[Property] = relationship()
    building: Mapped[Building | None] = relationship()
    unit: Mapped[Unit | None] = relationship()
    room: Mapped[Room | None] = relationship()

    memberships: Mapped[list[HouseholdMembership]] = relationship(
        back_populates="household",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Household id={self.id} name={self.name} status={self.status}>"


class HouseholdMembership(BaseModel):
    """Membership of a tenant in a household with role and status (ACTIVE/ENDED)."""

    __tablename__ = "household_memberships"
    __table_args__ = (
        Index("ix_household_memberships_household_id", "household_id"),
        Index("ix_household_memberships_tenant_id", "tenant_id"),
        Index("ix_household_memberships_tenancy_id", "tenancy_id"),
        Index("ix_household_memberships_status", "status"),
        Index(
            "uq_active_tenant_household_membership",
            "tenant_id",
            unique=True,
            postgresql_where=text("status = 'ACTIVE'"),
            sqlite_where=text("status = 'ACTIVE'"),
        ),
    )

    household_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("households.id", ondelete="CASCADE"),
        nullable=False,
    )
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tenants.id", ondelete="CASCADE"),
        nullable=False,
    )
    tenancy_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenancies.id", ondelete="SET NULL"),
        nullable=True,
    )
    role: Mapped[HouseholdMemberRole] = mapped_column(
        String(32), default=HouseholdMemberRole.MEMBER, nullable=False
    )
    status: Mapped[HouseholdMembershipStatus] = mapped_column(
        String(32), default=HouseholdMembershipStatus.ACTIVE, nullable=False
    )
    joined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    left_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Relationships
    household: Mapped[Household] = relationship(back_populates="memberships")
    tenant: Mapped[Tenant] = relationship()
    tenancy: Mapped[Tenancy | None] = relationship()

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"<HouseholdMembership id={self.id} household_id={self.household_id} "
            f"tenant_id={self.tenant_id} role={self.role} status={self.status}>"
        )
