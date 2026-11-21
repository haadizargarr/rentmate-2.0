"""Pydantic schemas for Phase 9 Documents & Agreements."""

from __future__ import annotations

import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import (
    DocumentAction,
    DocumentCategory,
    DocumentVerificationStatus,
    DocumentVisibility,
)


class DocumentHistoryResponse(BaseModel):
    """Schema for document audit history entries."""

    id: uuid.UUID
    document_id: uuid.UUID
    actor_user_id: uuid.UUID
    actor_name: str | None = None
    action: DocumentAction
    details: str | None = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DocumentCreate(BaseModel):
    """Schema for document metadata creation."""

    title: str = Field(..., min_length=1, max_length=255)
    description: str | None = Field(None, max_length=2000)
    category: DocumentCategory = DocumentCategory.OTHER
    visibility: DocumentVisibility = DocumentVisibility.AUTHORIZED_PARTIES
    property_id: uuid.UUID | None = None
    building_id: uuid.UUID | None = None
    unit_id: uuid.UUID | None = None
    room_id: uuid.UUID | None = None
    bed_id: uuid.UUID | None = None
    tenant_id: uuid.UUID | None = None
    tenancy_id: uuid.UUID | None = None
    household_id: uuid.UUID | None = None
    maintenance_request_id: uuid.UUID | None = None
    rent_charge_id: uuid.UUID | None = None
    payment_id: uuid.UUID | None = None
    expiry_date: date | None = None
    requires_verification: bool = True


class DocumentUpdate(BaseModel):
    """Schema for updating document metadata."""

    title: str | None = Field(None, min_length=1, max_length=255)
    description: str | None = Field(None, max_length=2000)
    category: DocumentCategory | None = None
    visibility: DocumentVisibility | None = None
    expiry_date: date | None = None


class DocumentVerifyRequest(BaseModel):
    """Schema for verifying a document."""

    notes: str | None = Field(None, max_length=500)


class DocumentRejectRequest(BaseModel):
    """Schema for rejecting a document."""

    reason: str = Field(..., min_length=1, max_length=500)


class DocumentResponse(BaseModel):
    """Schema for document representation in responses."""

    id: uuid.UUID
    owner_user_id: uuid.UUID
    property_id: uuid.UUID | None = None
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
    maintenance_request_id: uuid.UUID | None = None
    maintenance_title: str | None = None
    rent_charge_id: uuid.UUID | None = None
    payment_id: uuid.UUID | None = None
    title: str
    description: str | None = None
    category: DocumentCategory
    original_filename: str
    mime_type: str
    file_extension: str
    file_size_bytes: int
    visibility: DocumentVisibility
    verification_status: DocumentVerificationStatus
    expiry_date: date | None = None
    is_expired: bool = False
    uploaded_by_user_id: uuid.UUID
    uploaded_by_name: str | None = None
    verified_by_user_id: uuid.UUID | None = None
    verified_by_name: str | None = None
    verified_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    archived_at: datetime | None = None
    is_archived: bool = False

    model_config = ConfigDict(from_attributes=True)


class DocumentDetailResponse(DocumentResponse):
    """Detailed document response including audit history."""

    history: list[DocumentHistoryResponse] = Field(default_factory=list)


class DocumentListResponse(BaseModel):
    """Paginated list of documents."""

    items: list[DocumentResponse]
    total: int
    page: int
    limit: int
    pages: int


class DocumentStatsResponse(BaseModel):
    """Aggregated statistics for documents dashboard."""

    total: int
    pending_verification: int
    verified: int
    rejected: int
    expired: int
    archived: int
