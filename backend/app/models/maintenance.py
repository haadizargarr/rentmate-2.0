"""MaintenanceRequest and MaintenanceNote ORM models."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel
from app.models.enums import (
    MaintenanceCategory,
    MaintenancePriority,
    MaintenanceStatus,
)
from app.models.household import Household
from app.models.property import Bed, Building, Property, Room, Unit
from app.models.tenant import Tenancy, Tenant
from app.models.user import User


class MaintenanceRequest(BaseModel):
    """A maintenance issue reported on a property hierarchy node."""

    __tablename__ = "maintenance_requests"
    __table_args__ = (
        CheckConstraint("length(title) > 0", name="chk_maintenance_title_not_empty"),
        CheckConstraint("length(description) > 0", name="chk_maintenance_desc_not_empty"),
        CheckConstraint(
            "estimated_cost IS NULL OR estimated_cost >= 0",
            name="chk_maintenance_estimated_cost_non_negative",
        ),
        CheckConstraint(
            "actual_cost IS NULL OR actual_cost >= 0",
            name="chk_maintenance_actual_cost_non_negative",
        ),
        Index("ix_maintenance_requests_property_id", "property_id"),
        Index("ix_maintenance_requests_building_id", "building_id"),
        Index("ix_maintenance_requests_unit_id", "unit_id"),
        Index("ix_maintenance_requests_room_id", "room_id"),
        Index("ix_maintenance_requests_bed_id", "bed_id"),
        Index("ix_maintenance_requests_tenant_id", "tenant_id"),
        Index("ix_maintenance_requests_tenancy_id", "tenancy_id"),
        Index("ix_maintenance_requests_household_id", "household_id"),
        Index("ix_maintenance_requests_status", "status"),
        Index("ix_maintenance_requests_priority", "priority"),
        Index("ix_maintenance_requests_category", "category"),
        Index("ix_maintenance_requests_assigned_to", "assigned_to_user_id"),
        Index("ix_maintenance_requests_reported_at", "reported_at"),
    )

    property_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("properties.id", ondelete="CASCADE"),
        nullable=False,
    )
    building_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("buildings.id", ondelete="SET NULL"),
        nullable=True,
    )
    unit_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("units.id", ondelete="SET NULL"),
        nullable=True,
    )
    room_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("rooms.id", ondelete="SET NULL"),
        nullable=True,
    )
    bed_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("beds.id", ondelete="SET NULL"),
        nullable=True,
    )
    tenant_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenants.id", ondelete="SET NULL"),
        nullable=True,
    )
    tenancy_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenancies.id", ondelete="SET NULL"),
        nullable=True,
    )
    household_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("households.id", ondelete="SET NULL"),
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[MaintenanceCategory] = mapped_column(
        String(50), default=MaintenanceCategory.OTHER, nullable=False
    )
    priority: Mapped[MaintenancePriority] = mapped_column(
        String(32), default=MaintenancePriority.MEDIUM, nullable=False
    )
    status: Mapped[MaintenanceStatus] = mapped_column(
        String(32), default=MaintenanceStatus.OPEN, nullable=False
    )
    reported_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    assigned_to_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    estimated_cost: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 2), nullable=True
    )
    actual_cost: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 2), nullable=True
    )
    reported_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    acknowledged_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    closed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Relationships
    property: Mapped[Property] = relationship()
    building: Mapped[Building | None] = relationship()
    unit: Mapped[Unit | None] = relationship()
    room: Mapped[Room | None] = relationship()
    bed: Mapped[Bed | None] = relationship()
    tenant: Mapped[Tenant | None] = relationship()
    tenancy: Mapped[Tenancy | None] = relationship()
    household: Mapped[Household | None] = relationship()
    reported_by_user: Mapped[User] = relationship(foreign_keys=[reported_by_user_id])
    assigned_to_user: Mapped[User | None] = relationship(foreign_keys=[assigned_to_user_id])

    notes: Mapped[list[MaintenanceNote]] = relationship(
        back_populates="maintenance_request",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="MaintenanceNote.created_at.asc()",
    )

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"<MaintenanceRequest id={self.id} title={self.title} "
            f"status={self.status} priority={self.priority}>"
        )


class MaintenanceNote(BaseModel):
    """A progress or diagnostic note attached to a maintenance request."""

    __tablename__ = "maintenance_notes"
    __table_args__ = (
        CheckConstraint("length(note) > 0", name="chk_maintenance_note_not_empty"),
        Index("ix_maintenance_notes_request_id", "maintenance_request_id"),
        Index("ix_maintenance_notes_author_id", "author_user_id"),
    )

    maintenance_request_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("maintenance_requests.id", ondelete="CASCADE"),
        nullable=False,
    )
    author_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    note: Mapped[str] = mapped_column(Text, nullable=False)
    is_internal: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Relationships
    maintenance_request: Mapped[MaintenanceRequest] = relationship(back_populates="notes")
    author_user: Mapped[User] = relationship()

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"<MaintenanceNote id={self.id} request_id={self.maintenance_request_id} "
            f"internal={self.is_internal}>"
        )
