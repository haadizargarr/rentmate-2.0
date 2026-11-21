"""Pydantic schemas for Phase 6 Households and Household Memberships."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import (
    HouseholdMemberRole,
    HouseholdMembershipStatus,
    HouseholdStatus,
)


class HouseholdCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=150, description="Household name")
    description: str | None = Field(None, max_length=1000)
    property_id: uuid.UUID
    building_id: uuid.UUID | None = None
    unit_id: uuid.UUID | None = None
    room_id: uuid.UUID | None = None


class HouseholdUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=150)
    description: str | None = Field(None, max_length=1000)
    building_id: uuid.UUID | None = None
    unit_id: uuid.UUID | None = None
    room_id: uuid.UUID | None = None


class HouseholdMemberCreate(BaseModel):
    tenant_id: uuid.UUID
    tenancy_id: uuid.UUID | None = None
    role: HouseholdMemberRole = HouseholdMemberRole.MEMBER
    notes: str | None = Field(None, max_length=500)


class HouseholdMemberUpdate(BaseModel):
    role: HouseholdMemberRole | None = None
    notes: str | None = Field(None, max_length=500)


class HouseholdMemberResponse(BaseModel):
    id: uuid.UUID
    household_id: uuid.UUID
    tenant_id: uuid.UUID
    tenancy_id: uuid.UUID | None = None
    tenant_name: str | None = None
    tenant_email: str | None = None
    tenant_phone: str | None = None
    role: HouseholdMemberRole
    status: HouseholdMembershipStatus
    joined_at: datetime
    left_at: datetime | None = None
    notes: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class HouseholdResponse(BaseModel):
    id: uuid.UUID
    owner_id: uuid.UUID
    property_id: uuid.UUID
    property_name: str | None = None
    building_id: uuid.UUID | None = None
    building_name: str | None = None
    unit_id: uuid.UUID | None = None
    unit_name: str | None = None
    room_id: uuid.UUID | None = None
    room_number: str | None = None
    name: str
    description: str | None = None
    status: HouseholdStatus
    active_member_count: int = 0
    primary_member: HouseholdMemberResponse | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class HouseholdDetailResponse(HouseholdResponse):
    members: list[HouseholdMemberResponse] = []


class HouseholdListResponse(BaseModel):
    items: list[HouseholdResponse]
    total: int
    page: int
    limit: int
    pages: int
