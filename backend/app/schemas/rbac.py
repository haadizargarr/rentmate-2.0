"""Pydantic schemas for Role Management, Central Permissions, Overrides, Delegation & Audit."""

from __future__ import annotations

import re
import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import PermissionOverrideEffect, RoleCategory

_SLUG_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]{1,62}$")


class PermissionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    code: str
    module: str
    action: str
    label: str
    description: str | None = None
    is_tenant_applicable: bool
    is_delegatable_by_default: bool
    is_protected: bool


class PermissionModuleGroupOut(BaseModel):
    module: str
    module_label: str
    permissions: list[PermissionOut]


class RoleAssignedUserOut(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    is_active: bool


class RoleSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    display_name: str
    description: str | None = None
    category: str
    is_system: bool
    is_protected: bool
    is_active: bool
    can_be_delegated: bool
    assigned_users_count: int = 0
    permissions_count: int = 0
    properties_used_count: int = 0
    updated_at: datetime | None = None


class RoleDetailOut(RoleSummaryOut):
    permission_codes: list[str] = []
    assigned_users: list[RoleAssignedUserOut] = []
    recent_audit_logs: list[RbacAuditLogOut] = []


class RoleCreateRequest(BaseModel):
    name: str | None = Field(default=None, max_length=64)
    display_name: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=255)
    category: RoleCategory = Field(default=RoleCategory.CUSTOM)
    can_be_delegated: bool = False
    permission_codes: list[str] = Field(default_factory=list)
    reason: str | None = Field(default=None, max_length=300)

    @field_validator("display_name")
    @classmethod
    def clean_display_name(cls, v: str) -> str:
        cleaned = v.strip()
        if len(cleaned) < 2:
            raise ValueError("Role display name must be at least 2 characters.")
        return cleaned

    @field_validator("name")
    @classmethod
    def clean_slug(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        slug = v.strip().lower().replace(" ", "_")
        if not _SLUG_PATTERN.match(slug):
            raise ValueError(
                "Role identifier must use lowercase letters, digits, underscores, or hyphens."
            )
        return slug


class RoleUpdateRequest(BaseModel):
    display_name: str | None = Field(default=None, min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=255)
    category: RoleCategory | None = None
    is_active: bool | None = None
    can_be_delegated: bool | None = None
    reason: str | None = Field(default=None, max_length=300)


class RoleDuplicateRequest(BaseModel):
    display_name: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=255)
    reason: str | None = Field(default=None, max_length=300)


class RolePermissionsUpdateRequest(BaseModel):
    permission_codes: list[str] = Field(default_factory=list)
    reason: str | None = Field(default=None, max_length=300)


class UserRoleAssignRequest(BaseModel):
    role_ids: list[uuid.UUID] = Field(min_length=1)
    reason: str | None = Field(default=None, max_length=300)


class UserPermissionOverrideIn(BaseModel):
    permission_code: str = Field(min_length=1, max_length=100)
    effect: PermissionOverrideEffect | None = None  # ALLOW | DENY | None (remove override)
    property_id: uuid.UUID | None = None
    reason: str | None = Field(default=None, max_length=255)


class UserPermissionOverrideOut(BaseModel):
    id: uuid.UUID
    permission_code: str
    permission_label: str
    module: str
    effect: str
    property_id: uuid.UUID | None = None
    granted_by_id: uuid.UUID | None = None
    reason: str | None = None
    updated_at: datetime | None = None


class EffectivePermissionItem(BaseModel):
    code: str
    module: str
    action: str
    label: str
    granted: bool
    source: str  # PROTECTED_SYSTEM | ROLE:<Name> | OVERRIDE_ALLOW | OVERRIDE_DENY | NONE
    is_protected: bool = False
    is_tenant_applicable: bool = False
    can_manager_edit: bool = False


class UserAccessDetailOut(BaseModel):
    user_id: uuid.UUID
    email: str
    full_name: str
    is_active: bool
    is_superadmin: bool
    roles: list[RoleSummaryOut]
    assigned_property_ids: list[uuid.UUID] = []
    overrides: list[UserPermissionOverrideOut] = []
    effective_permissions: list[EffectivePermissionItem] = []
    effective_permission_codes: list[str] = []


class DelegationPolicyItemOut(BaseModel):
    permission_id: uuid.UUID
    code: str
    module: str
    label: str
    description: str | None = None
    is_protected: bool
    can_manager_manage: bool


class DelegationPolicyUpdateItem(BaseModel):
    permission_code: str
    can_manager_manage: bool


class DelegationPolicyUpdateRequest(BaseModel):
    items: list[DelegationPolicyUpdateItem]
    reason: str | None = Field(default=None, max_length=300)


class ManagerTenantPermissionUpdateRequest(BaseModel):
    role_id: uuid.UUID | None = None
    overrides: list[UserPermissionOverrideIn] = Field(default_factory=list)
    property_id: uuid.UUID | None = None
    reason: str | None = Field(default=None, max_length=300)


class ManagerTenantSummaryOut(BaseModel):
    user_id: uuid.UUID
    email: str
    full_name: str
    is_active: bool
    role_names: list[str]
    role_display_names: list[str]
    overrides_count: int
    property_names: list[str] = []


class RbacAuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    actor_id: uuid.UUID | None = None
    actor_email: str
    action: str
    target_type: str
    target_id: str | None = None
    target_label: str | None = None
    property_id: uuid.UUID | None = None
    previous_value: dict[str, Any] | None = None
    new_value: dict[str, Any] | None = None
    reason: str | None = None
    created_at: datetime


class RbacAuditLogListResponse(BaseModel):
    data: list[RbacAuditLogOut]
    total: int
    page: int
    limit: int


class MyPermissionsResponse(BaseModel):
    user_id: uuid.UUID
    is_superadmin: bool
    roles: list[str]
    effective_permissions: list[str]
