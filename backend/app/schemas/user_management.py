"""Pydantic schemas for user management and role-scoped invitations."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.schemas.auth import _PASSWORD_PATTERN, PASSWORD_MIN_LENGTH, RoleOut, UserOut


class AssignedPropertySummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str


class ManagedUserOut(BaseModel):
    """User record returned by user-management endpoints (never exposes password hashes)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    full_name: str
    phone: str | None = None
    is_active: bool
    is_verified: bool
    status: str
    roles: list[RoleOut] = []
    assigned_properties: list[AssignedPropertySummary] = []
    tenant_profile_id: uuid.UUID | None = None
    created_at: datetime | None = None


class ManagedUserListResponse(BaseModel):
    data: list[ManagedUserOut]
    total: int
    page: int
    limit: int


class ManagedUserCreate(BaseModel):
    """Payload for Owner/Admin (or Manager for tenants) creating a user account directly."""

    email: EmailStr
    full_name: str = Field(min_length=1, max_length=200)
    password: str = Field(min_length=PASSWORD_MIN_LENGTH, max_length=128)
    phone: str | None = Field(None, max_length=32)
    role: str = Field(min_length=1, max_length=64)
    property_ids: list[uuid.UUID] = Field(default_factory=list)
    tenant_id: uuid.UUID | None = None

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("full_name")
    @classmethod
    def trim_full_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Full name cannot be empty.")
        return cleaned

    @field_validator("role")
    @classmethod
    def normalize_role(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        if not _PASSWORD_PATTERN.match(value):
            raise ValueError(
                "Password must contain at least one uppercase letter, "
                "one lowercase letter and one digit."
            )
        return value


class ManagedUserUpdate(BaseModel):
    """Payload for Owner/Admin updating user profile, active status, or role."""

    full_name: str | None = Field(None, min_length=1, max_length=200)
    phone: str | None = Field(None, max_length=32)
    is_active: bool | None = None
    role: str | None = Field(None, min_length=1, max_length=64)

    @field_validator("full_name")
    @classmethod
    def trim_full_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Full name cannot be empty.")
        return cleaned

    @field_validator("role")
    @classmethod
    def normalize_role(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip().lower()


class AssignPropertiesRequest(BaseModel):
    property_ids: list[uuid.UUID] = Field(default_factory=list)


class UserInvitationCreate(BaseModel):
    """Payload to create a single-use account invitation link/token."""

    email: EmailStr
    full_name: str = Field(min_length=1, max_length=200)
    phone: str | None = Field(None, max_length=32)
    role: str = Field(min_length=1, max_length=64)
    property_id: uuid.UUID | None = None
    tenant_id: uuid.UUID | None = None
    expires_in_days: int = Field(default=7, ge=1, le=30)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("full_name")
    @classmethod
    def trim_full_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Full name cannot be empty.")
        return cleaned

    @field_validator("role")
    @classmethod
    def normalize_role(cls, value: str) -> str:
        return value.strip().lower()


class UserInvitationOut(BaseModel):
    """Invitation metadata returned in lists (never exposes token_hash)."""

    id: uuid.UUID
    email: EmailStr
    full_name: str
    phone: str | None = None
    role_name: str
    property_id: uuid.UUID | None = None
    property_name: str | None = None
    tenant_id: uuid.UUID | None = None
    status: str  # PENDING | ACCEPTED | REVOKED | EXPIRED
    expires_at: datetime
    accepted_at: datetime | None = None
    revoked_at: datetime | None = None
    created_at: datetime


class UserInvitationCreateResponse(BaseModel):
    invitation: UserInvitationOut
    invite_token: str
    invite_url: str
    message: str


class InvitationValidateResponse(BaseModel):
    valid: bool
    email: EmailStr
    full_name: str
    phone: str | None = None
    role_name: str
    property_name: str | None = None
    expires_at: datetime


class InvitationAcceptRequest(BaseModel):
    token: str = Field(min_length=1, max_length=256)
    password: str = Field(min_length=PASSWORD_MIN_LENGTH, max_length=128)
    full_name: str | None = Field(None, min_length=1, max_length=200)
    phone: str | None = Field(None, max_length=32)

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        if not _PASSWORD_PATTERN.match(value):
            raise ValueError(
                "Password must contain at least one uppercase letter, "
                "one lowercase letter and one digit."
            )
        return value


class InvitationAcceptResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut
    message: str
