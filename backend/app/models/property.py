"""Property hierarchy models.

Hierarchy (each level optional except property):

    Property
      └── Building        (optional; e.g. PG floors/hostel blocks)
      └── Unit            (optional; e.g. apartment 101)
          └── Room        (may sit under property, a building, or a unit)
              └── Bed     (optional; e.g. PG/hostel bed spaces)

Every node carries a ``property_id`` foreign key so that authorization can be
resolved with a single indexed lookup and IDOR is prevented by construction.

Occupancy is NOT stored on rooms; it is derived from active tenancies
(Phase 4). Room/Bed statuses like FULL/PARTIALLY_OCCUPIED/OCCUPIED are
computed values that the client may not set directly.
"""

from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy import (
    JSON,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel
from app.models.enums import (
    BedStatus,
    PropertyStatus,
    PropertyType,
    RentCycle,
    RoomStatus,
    RoomType,
)
from app.models.workspace import Workspace


class Property(BaseModel):
    """A rental property owned by a user (e.g. an apartment, house or PG)."""

    __tablename__ = "properties"
    __table_args__ = (
        CheckConstraint("length(name) > 0", name="chk_property_name_not_empty"),
    )

    workspace_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    owner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    property_type: Mapped[PropertyType] = mapped_column(
        String(32), default=PropertyType.OTHER, nullable=False
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    address: Mapped[str | None] = mapped_column(String(255), nullable=True)
    city: Mapped[str | None] = mapped_column(String(100), nullable=True)
    state: Mapped[str | None] = mapped_column(String(100), nullable=True)
    country: Mapped[str | None] = mapped_column(String(100), nullable=True)
    postal_code: Mapped[str | None] = mapped_column(String(20), nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="INR", nullable=False)
    rent_cycle: Mapped[RentCycle] = mapped_column(
        String(16), default=RentCycle.MONTHLY, nullable=False
    )
    status: Mapped[PropertyStatus] = mapped_column(
        String(32), default=PropertyStatus.ACTIVE, nullable=False
    )

    workspace: Mapped[Workspace] = relationship("Workspace", back_populates="properties")
    buildings: Mapped[list[Building]] = relationship(
        back_populates="property",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    units: Mapped[list[Unit]] = relationship(
        back_populates="property",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    rooms: Mapped[list[Room]] = relationship(
        back_populates="property",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    managers: Mapped[list[PropertyManager]] = relationship(
        back_populates="property",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def __repr__(self) -> str:  # pragma: no cover - debug helper
        return f"<Property id={self.id} name={self.name} status={self.status}>"


class PropertyManager(BaseModel):
    """Assignment of a Property Manager user to a property they may manage.

    A manager can act on a property only when this row exists (or they own it).
    """

    __tablename__ = "property_managers"
    __table_args__ = (
        UniqueConstraint("property_id", "user_id", name="uq_property_manager"),
    )

    property_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("properties.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    property: Mapped[Property] = relationship(back_populates="managers")


class Building(BaseModel):
    """An optional building/floor/block within a property.

    Examples: a PG's "Floor 1", a hostel's "Block A".
    """

    __tablename__ = "buildings"
    __table_args__ = (
        UniqueConstraint("property_id", "name", name="uq_building_name_in_property"),
    )

    property_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("properties.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    property: Mapped[Property] = relationship(back_populates="buildings")
    units: Mapped[list[Unit]] = relationship(
        back_populates="building",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    rooms: Mapped[list[Room]] = relationship(
        back_populates="building",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class Unit(BaseModel):
    """An optional unit within a property (or inside a building/floor).

    Example: apartment "101" directly under a property, or unit "A-2" under
    Floor 1 of a building.
    """

    __tablename__ = "units"
    __table_args__ = (
        CheckConstraint("length(number) > 0", name="chk_unit_number_not_empty"),
    )

    property_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("properties.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    building_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("buildings.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    number: Mapped[str] = mapped_column(String(50), nullable=False)
    name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    floor: Mapped[str | None] = mapped_column(String(50), nullable=True)

    property: Mapped[Property] = relationship(back_populates="units")
    building: Mapped[Building | None] = relationship(back_populates="units")
    rooms: Mapped[list[Room]] = relationship(
        back_populates="unit",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class Room(BaseModel):
    """A rentable room.

    A room lives at exactly one level of the hierarchy:
      * directly under a property (house/apartment without units), or
      * inside a building (PG floor), or
      * inside a unit (apartment).
    ``building_id`` and ``unit_id`` are mutually exclusive; both may be NULL
    for a property-level room.
    """

    __tablename__ = "rooms"
    __table_args__ = (
        CheckConstraint("capacity > 0", name="chk_room_capacity_positive"),
        CheckConstraint("monthly_rent >= 0", name="chk_room_rent_non_negative"),
        CheckConstraint("deposit_amount >= 0", name="chk_room_deposit_non_negative"),
        CheckConstraint("length(number) > 0", name="chk_room_number_not_empty"),
        Index("ix_rooms_container_lookup", "property_id", "building_id", "unit_id"),
    )

    property_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("properties.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    building_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("buildings.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    unit_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("units.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    number: Mapped[str] = mapped_column(String(50), nullable=False)
    name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    room_type: Mapped[RoomType] = mapped_column(
        String(32), default=RoomType.OTHER, nullable=False
    )
    capacity: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    monthly_rent: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0"), nullable=False
    )
    deposit_amount: Mapped[Decimal] = mapped_column(
        Numeric(12, 2), default=Decimal("0"), nullable=False
    )
    amenities: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    status: Mapped[RoomStatus] = mapped_column(
        String(32), default=RoomStatus.AVAILABLE, nullable=False
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    property: Mapped[Property] = relationship(back_populates="rooms")
    building: Mapped[Building | None] = relationship(back_populates="rooms")
    unit: Mapped[Unit | None] = relationship(back_populates="rooms")
    beds: Mapped[list[Bed]] = relationship(
        back_populates="room",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class Bed(BaseModel):
    """An optional bed/seat within a room (PG, hostel, shared rooms).

    Beds exist only inside a room. The bed's ``property_id`` mirrors its
    room's property so authorization checks stay uniform and cheap.
    """

    __tablename__ = "beds"
    __table_args__ = (
        UniqueConstraint("room_id", "number", name="uq_bed_number_in_room"),
        CheckConstraint("length(number) > 0", name="chk_bed_number_not_empty"),
        CheckConstraint(
            "rent_amount IS NULL OR rent_amount >= 0",
            name="chk_bed_rent_non_negative",
        ),
    )

    room_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("rooms.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    property_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("properties.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    number: Mapped[str] = mapped_column(String(50), nullable=False)
    bed_type: Mapped[str | None] = mapped_column(String(32), nullable=True)
    rent_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    status: Mapped[BedStatus] = mapped_column(
        String(32), default=BedStatus.AVAILABLE, nullable=False
    )

    room: Mapped[Room] = relationship(back_populates="beds")
