"""Pydantic schemas for the property hierarchy (properties → beds)."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.enums import (
    BedStatus,
    PropertyStatus,
    PropertyType,
    RentCycle,
    RoomStatus,
    RoomType,
)

# Occupancy-driven statuses that must NOT be settable by clients.
_ROOM_SETTABLE_STATUSES = (
    RoomStatus.AVAILABLE,
    RoomStatus.MAINTENANCE,
    RoomStatus.INACTIVE,
)
_BED_SETTABLE_STATUSES = (BedStatus.AVAILABLE, BedStatus.MAINTENANCE, BedStatus.INACTIVE)


class PropertyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    property_type: PropertyType = PropertyType.OTHER
    description: str | None = Field(None, max_length=4000)
    address: str | None = Field(None, max_length=255)
    city: str | None = Field(None, max_length=100)
    state: str | None = Field(None, max_length=100)
    country: str | None = Field(None, max_length=100)
    postal_code: str | None = Field(None, max_length=20)
    currency: str = Field(default="INR", min_length=3, max_length=3)
    rent_cycle: RentCycle = RentCycle.MONTHLY

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        return value.strip()


class PropertyUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=200)
    property_type: PropertyType | None = None
    description: str | None = Field(None, max_length=4000)
    address: str | None = Field(None, max_length=255)
    city: str | None = Field(None, max_length=100)
    state: str | None = Field(None, max_length=100)
    country: str | None = Field(None, max_length=100)
    postal_code: str | None = Field(None, max_length=20)
    currency: str | None = Field(None, min_length=3, max_length=3)
    rent_cycle: RentCycle | None = None
    status: PropertyStatus | None = None


class PropertyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    owner_id: uuid.UUID
    name: str
    property_type: PropertyType
    description: str | None
    address: str | None
    city: str | None
    state: str | None
    country: str | None
    postal_code: str | None
    currency: str
    rent_cycle: RentCycle
    status: PropertyStatus
    created_at: datetime
    updated_at: datetime
    rooms_count: int = 0
    beds_count: int = 0
    buildings_count: int = 0
    units_count: int = 0


class BuildingCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = Field(None, max_length=4000)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        return value.strip()


class BuildingUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = Field(None, max_length=4000)


class BuildingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    property_id: uuid.UUID
    name: str
    description: str | None
    created_at: datetime
    updated_at: datetime
    rooms_count: int = 0
    units_count: int = 0


class UnitCreate(BaseModel):
    number: str = Field(min_length=1, max_length=50)
    name: str | None = Field(None, max_length=200)
    floor: str | None = Field(None, max_length=50)

    @field_validator("number")
    @classmethod
    def strip_and_validate_number(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Unit number cannot be blank or whitespace-only.")
        return stripped

    @field_validator("name", "floor")
    @classmethod
    def strip_optional_str(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped if stripped else None


class UnitUpdate(BaseModel):
    number: str | None = Field(None, min_length=1, max_length=50)
    name: str | None = Field(None, max_length=200)
    floor: str | None = Field(None, max_length=50)

    @field_validator("number")
    @classmethod
    def strip_and_validate_number(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("Unit number cannot be blank or whitespace-only.")
        return stripped

    @field_validator("name", "floor")
    @classmethod
    def strip_optional_str(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped if stripped else None


class UnitOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    property_id: uuid.UUID
    building_id: uuid.UUID | None
    number: str
    name: str | None
    floor: str | None
    created_at: datetime
    updated_at: datetime
    rooms_count: int = 0


class BedCreate(BaseModel):
    number: str = Field(min_length=1, max_length=50)
    bed_type: str | None = Field(None, max_length=32)
    rent_amount: Decimal | None = Field(None, ge=0, max_digits=12, decimal_places=2)

    @field_validator("number")
    @classmethod
    def strip_and_validate_number(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Bed number cannot be blank or whitespace-only.")
        return stripped

    @field_validator("bed_type")
    @classmethod
    def strip_bed_type(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped if stripped else None


class BedUpdate(BaseModel):
    number: str | None = Field(None, min_length=1, max_length=50)
    bed_type: str | None = Field(None, max_length=32)
    rent_amount: Decimal | None = Field(None, ge=0, max_digits=12, decimal_places=2)
    status: BedStatus | None = None

    @field_validator("number")
    @classmethod
    def strip_and_validate_number(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("Bed number cannot be blank or whitespace-only.")
        return stripped

    @field_validator("bed_type")
    @classmethod
    def strip_bed_type(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped if stripped else None

    @field_validator("status")
    @classmethod
    def reject_occupied(cls, value: BedStatus | None) -> BedStatus | None:
        if value is not None and value not in _BED_SETTABLE_STATUSES:
            raise ValueError(
                "OCCUPIED is derived from active tenancies and cannot be set directly."
            )
        return value


class BedOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    room_id: uuid.UUID
    property_id: uuid.UUID
    number: str
    bed_type: str | None
    rent_amount: Decimal | None
    status: BedStatus
    created_at: datetime
    updated_at: datetime


class RoomCreate(BaseModel):
    number: str = Field(min_length=1, max_length=50)
    name: str | None = Field(None, max_length=200)
    room_type: RoomType = RoomType.OTHER
    capacity: int = Field(default=1, ge=1, le=50)
    monthly_rent: Decimal = Field(default=Decimal("0"), ge=0, max_digits=12, decimal_places=2)
    deposit_amount: Decimal = Field(
        default=Decimal("0"), ge=0, max_digits=12, decimal_places=2
    )
    amenities: list[str] = Field(default_factory=list, max_length=50)
    status: RoomStatus = RoomStatus.AVAILABLE
    notes: str | None = Field(None, max_length=4000)
    building_id: uuid.UUID | None = None
    unit_id: uuid.UUID | None = None

    @field_validator("number")
    @classmethod
    def strip_and_validate_number(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Room number cannot be blank or whitespace-only.")
        return stripped

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped if stripped else None

    @field_validator("amenities")
    @classmethod
    def clean_amenities(cls, values: list[str]) -> list[str]:
        return [v.strip() for v in values if v and v.strip()]

    @field_validator("status")
    @classmethod
    def reject_derived_status(cls, value: RoomStatus) -> RoomStatus:
        if value not in _ROOM_SETTABLE_STATUSES:
            raise ValueError(
                "PARTIALLY_OCCUPIED and FULL are derived from active tenancies "
                "and cannot be set directly."
            )
        return value

    @model_validator(mode="after")
    def building_and_unit_are_exclusive(self) -> RoomCreate:
        if self.building_id is not None and self.unit_id is not None:
            raise ValueError("A room cannot belong to both a building and a unit.")
        return self


class RoomUpdate(BaseModel):
    number: str | None = Field(None, min_length=1, max_length=50)
    name: str | None = Field(None, max_length=200)
    room_type: RoomType | None = None
    capacity: int | None = Field(None, ge=1, le=50)
    monthly_rent: Decimal | None = Field(None, ge=0, max_digits=12, decimal_places=2)
    deposit_amount: Decimal | None = Field(
        None, ge=0, max_digits=12, decimal_places=2
    )
    amenities: list[str] | None = Field(None, max_length=50)
    status: RoomStatus | None = None
    notes: str | None = Field(None, max_length=4000)

    @field_validator("number")
    @classmethod
    def strip_and_validate_number(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        if not stripped:
            raise ValueError("Room number cannot be blank or whitespace-only.")
        return stripped

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped if stripped else None

    @field_validator("status")
    @classmethod
    def reject_derived_status(cls, value: RoomStatus | None) -> RoomStatus | None:
        if value is not None and value not in _ROOM_SETTABLE_STATUSES:
            raise ValueError(
                "PARTIALLY_OCCUPIED and FULL are derived from active tenancies "
                "and cannot be set directly."
            )
        return value


class ManagerAssign(BaseModel):
    user_id: uuid.UUID


class RoomOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    property_id: uuid.UUID
    building_id: uuid.UUID | None
    unit_id: uuid.UUID | None
    number: str
    name: str | None
    room_type: RoomType
    capacity: int
    monthly_rent: Decimal
    deposit_amount: Decimal
    amenities: list[str]
    status: RoomStatus
    notes: str | None
    created_at: datetime
    updated_at: datetime
    beds_count: int = 0
    occupied_count: int = 0
    vacant_count: int = 0


# --- Hierarchy tree responses -------------------------------------------------


class BedTree(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    number: str
    bed_type: str | None
    rent_amount: Decimal | None
    status: BedStatus


class RoomTree(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    number: str
    name: str | None
    room_type: RoomType
    capacity: int
    monthly_rent: Decimal
    deposit_amount: Decimal
    status: RoomStatus
    occupied_count: int
    beds: list[BedTree]


class UnitTree(BaseModel):
    id: uuid.UUID
    number: str
    name: str | None
    floor: str | None
    rooms: list[RoomTree]


class BuildingTree(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None
    units: list[UnitTree]
    rooms: list[RoomTree]


class PropertyTree(BaseModel):
    id: uuid.UUID
    name: str
    property_type: PropertyType
    status: PropertyStatus
    currency: str
    city: str | None
    buildings: list[BuildingTree]
    units: list[UnitTree]
    rooms: list[RoomTree]
    total_buildings: int = 0
    total_units: int = 0
    total_rooms: int = 0
    total_beds: int = 0
