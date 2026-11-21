"""Pydantic schemas for workspaces, multi-tenancy memberships and support sessions."""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class WorkspaceBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=150)
    slug: str | None = Field(default=None, max_length=160)


class WorkspaceCreate(WorkspaceBase):
    pass


class WorkspaceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=150)
    is_active: bool | None = None


class WorkspaceMembershipOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    workspace_id: uuid.UUID
    user_id: uuid.UUID
    role_name: str
    is_active: bool
    created_at: datetime


class WorkspaceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    owner_id: uuid.UUID
    is_active: bool
    created_at: datetime
    updated_at: datetime
    role_name: str | None = None
    property_count: int | None = None
    member_count: int | None = None


class WorkspaceSwitchRequest(BaseModel):
    workspace_id: uuid.UUID


class WorkspaceSwitchResponse(BaseModel):
    workspace: WorkspaceOut
    active_role: str
    message: str


class SupportSessionCreate(BaseModel):
    workspace_id: uuid.UUID
    reason: str = Field(..., min_length=5, max_length=1000)
    is_read_only: bool = True
    duration_minutes: int = Field(default=60, ge=5, le=480)


class SupportSessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    admin_user_id: uuid.UUID
    workspace_id: uuid.UUID
    workspace_name: str | None = None
    reason: str
    is_read_only: bool
    is_active: bool
    started_at: datetime
    expires_at: datetime


class PlatformStatsOut(BaseModel):
    total_workspaces: int
    active_workspaces: int
    total_users: int
    total_properties: int
    total_tenancies: int
    active_support_sessions: int
