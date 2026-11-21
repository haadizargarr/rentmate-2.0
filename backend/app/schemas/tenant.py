"""Pydantic schemas for Tenant and Tenancy management."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.models.enums import TenancyStatus, TenantStatus


class TenantCreate(BaseModel):
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    phone: str | None = Field(None, max_length=32)
    date_of_birth: date | None = None
    gender: str | None = Field(None, max_length=32)
    identification_number: str | None = Field(None, max_length=100)
    emergency_contact_name: str | None = Field(None, max_length=200)
    emergency_contact_phone: str | None = Field(None, max_length=32)
    emergency_contact_relationship: str | None = Field(None, max_length=100)
    notes: str | None = Field(None, max_length=4000)

    @field_validator("first_name", "last_name")
    @classmethod
    def strip_names(cls, value: str) -> str:
        return value.strip()


class TenantUpdate(BaseModel):
    first_name: str | None = Field(None, min_length=1, max_length=100)
    last_name: str | None = Field(None, min_length=1, max_length=100)
    email: EmailStr | None = None
    phone: str | None = Field(None, max_length=32)
    date_of_birth: date | None = None
    gender: str | None = Field(None, max_length=32)
    identification_number: str | None = Field(None, max_length=100)
    emergency_contact_name: str | None = Field(None, max_length=200)
    emergency_contact_phone: str | None = Field(None, max_length=32)
    emergency_contact_relationship: str | None = Field(None, max_length=100)
    status: TenantStatus | None = None
    notes: str | None = Field(None, max_length=4000)


class TenancyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    tenant_id: uuid.UUID
    property_id: uuid.UUID
    building_id: uuid.UUID | None
    unit_id: uuid.UUID | None
    room_id: uuid.UUID | None
    bed_id: uuid.UUID | None
    start_date: date
    end_date: date | None
    status: TenancyStatus
    monthly_rent: Decimal
    security_deposit: Decimal
    notes: str | None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    property_name: str | None = None
    location_summary: str | None = None


class TenantOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    owner_id: uuid.UUID
    first_name: str
    last_name: str
    full_name: str
    email: str
    phone: str | None
    date_of_birth: date | None
    gender: str | None
    identification_number: str | None
    emergency_contact_name: str | None
    emergency_contact_phone: str | None
    emergency_contact_relationship: str | None
    status: TenantStatus
    notes: str | None
    created_at: datetime | None = None
    updated_at: datetime | None = None
    current_tenancy: TenancyOut | None = None


class TenancyCreate(BaseModel):
    tenant_id: uuid.UUID
    property_id: uuid.UUID
    building_id: uuid.UUID | None = None
    unit_id: uuid.UUID | None = None
    room_id: uuid.UUID | None = None
    bed_id: uuid.UUID | None = None
    start_date: date
    end_date: date | None = None
    monthly_rent: Decimal = Field(default=Decimal("0"), ge=0, max_digits=12, decimal_places=2)
    security_deposit: Decimal = Field(default=Decimal("0"), ge=0, max_digits=12, decimal_places=2)
    notes: str | None = Field(None, max_length=4000)

    @model_validator(mode="after")
    def validate_dates(self) -> TenancyCreate:
        if self.end_date is not None and self.end_date < self.start_date:
            raise ValueError("Tenancy end_date cannot be earlier than start_date.")
        return self


class TenancyUpdate(BaseModel):
    start_date: date | None = None
    end_date: date | None = None
    monthly_rent: Decimal | None = Field(None, ge=0, max_digits=12, decimal_places=2)
    security_deposit: Decimal | None = Field(None, ge=0, max_digits=12, decimal_places=2)
    status: TenancyStatus | None = None
    notes: str | None = Field(None, max_length=4000)

    @model_validator(mode="after")
    def validate_dates(self) -> TenancyUpdate:
        if (
            self.start_date is not None
            and self.end_date is not None
            and self.end_date < self.start_date
        ):
            raise ValueError("Tenancy end_date cannot be earlier than start_date.")
        return self


class TenancyEnd(BaseModel):
    end_date: date | None = None


class TenancyTransfer(BaseModel):
    new_property_id: uuid.UUID
    new_building_id: uuid.UUID | None = None
    new_unit_id: uuid.UUID | None = None
    new_room_id: uuid.UUID | None = None
    new_bed_id: uuid.UUID | None = None
    transfer_date: date
    new_monthly_rent: Decimal | None = Field(None, ge=0, max_digits=12, decimal_places=2)
    new_security_deposit: Decimal | None = Field(None, ge=0, max_digits=12, decimal_places=2)
    notes: str | None = Field(None, max_length=4000)
