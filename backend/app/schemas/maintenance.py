"""Pydantic schemas for Phase 8 Maintenance Management."""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import (
    MaintenanceCategory,
    MaintenancePriority,
    MaintenanceStatus,
)


class MaintenanceNoteCreate(BaseModel):
    """Schema for adding a note to a maintenance request."""

    note: str = Field(..., min_length=1, max_length=4000)
    is_internal: bool = False


class MaintenanceNoteResponse(BaseModel):
    """Schema for a maintenance note response."""

    id: uuid.UUID
    maintenance_request_id: uuid.UUID
    author_user_id: uuid.UUID
    author_name: str | None = None
    note: str
    is_internal: bool
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class MaintenanceCreate(BaseModel):
    """Schema for creating a maintenance request."""

    property_id: uuid.UUID
    building_id: uuid.UUID | None = None
    unit_id: uuid.UUID | None = None
    room_id: uuid.UUID | None = None
    bed_id: uuid.UUID | None = None
    tenant_id: uuid.UUID | None = None
    tenancy_id: uuid.UUID | None = None
    household_id: uuid.UUID | None = None
    title: str = Field(..., min_length=1, max_length=150)
    description: str = Field(..., min_length=1, max_length=5000)
    category: MaintenanceCategory = MaintenanceCategory.OTHER
    priority: MaintenancePriority = MaintenancePriority.MEDIUM
    estimated_cost: Decimal | None = Field(
        None, ge=0, max_digits=12, decimal_places=2
    )
    actual_cost: Decimal | None = Field(
        None, ge=0, max_digits=12, decimal_places=2
    )


class MaintenanceUpdate(BaseModel):
    """Schema for updating a maintenance request."""

    title: str | None = Field(None, min_length=1, max_length=150)
    description: str | None = Field(None, min_length=1, max_length=5000)
    category: MaintenanceCategory | None = None
    priority: MaintenancePriority | None = None
    building_id: uuid.UUID | None = None
    unit_id: uuid.UUID | None = None
    room_id: uuid.UUID | None = None
    bed_id: uuid.UUID | None = None
    estimated_cost: Decimal | None = Field(
        None, ge=0, max_digits=12, decimal_places=2
    )
    actual_cost: Decimal | None = Field(
        None, ge=0, max_digits=12, decimal_places=2
    )


class MaintenanceStatusUpdate(BaseModel):
    """Schema for transitioning the status of a maintenance request."""

    status: MaintenanceStatus


class MaintenanceAssignment(BaseModel):
    """Schema for assigning/reassigning a maintenance request."""

    assigned_to_user_id: uuid.UUID | None = None


class MaintenanceResponse(BaseModel):
    """Schema for maintenance request response."""

    id: uuid.UUID
    property_id: uuid.UUID
    property_name: str | None = None
    building_id: uuid.UUID | None = None
    building_name: str | None = None
    unit_id: uuid.UUID | None = None
    unit_name: str | None = None
    room_id: uuid.UUID | None = None
    room_number: str | None = None
    bed_id: uuid.UUID | None = None
    bed_label: str | None = None
    tenant_id: uuid.UUID | None = None
    tenant_name: str | None = None
    tenancy_id: uuid.UUID | None = None
    household_id: uuid.UUID | None = None
    household_name: str | None = None
    title: str
    description: str
    category: MaintenanceCategory
    priority: MaintenancePriority
    status: MaintenanceStatus
    reported_by_user_id: uuid.UUID
    reported_by_name: str | None = None
    assigned_to_user_id: uuid.UUID | None = None
    assigned_to_name: str | None = None
    estimated_cost: Decimal | None = None
    actual_cost: Decimal | None = None
    reported_at: datetime
    acknowledged_at: datetime | None = None
    started_at: datetime | None = None
    resolved_at: datetime | None = None
    closed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class MaintenanceDetailResponse(MaintenanceResponse):
    """Detailed maintenance response including permitted notes."""

    notes: list[MaintenanceNoteResponse] = Field(default_factory=list)


class MaintenanceListResponse(BaseModel):
    """Paginated list of maintenance requests."""

    items: list[MaintenanceResponse]
    total: int
    page: int
    limit: int
    pages: int


class MaintenanceStatsResponse(BaseModel):
    """High-level status counts for maintenance operational dashboards."""

    total: int
    open: int
    in_progress: int
    high_urgent: int
    resolved: int
    closed: int
