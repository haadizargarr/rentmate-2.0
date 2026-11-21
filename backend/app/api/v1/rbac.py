"""Role Management, Central Permissions, Overrides, Delegation & Audit Log API endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models import RoleName, User
from app.schemas.rbac import (
    DelegationPolicyItemOut,
    DelegationPolicyUpdateRequest,
    ManagerTenantPermissionUpdateRequest,
    ManagerTenantSummaryOut,
    MyPermissionsResponse,
    PermissionModuleGroupOut,
    RbacAuditLogListResponse,
    RoleCreateRequest,
    RoleDetailOut,
    RoleDuplicateRequest,
    RolePermissionsUpdateRequest,
    RoleSummaryOut,
    RoleUpdateRequest,
    UserAccessDetailOut,
    UserPermissionOverrideIn,
    UserRoleAssignRequest,
)
from app.services import rbac_service

router = APIRouter(prefix="/rbac", tags=["Role & Permission Management"])


# --- Current User Dynamic Permissions -----------------------------------------


@router.get(
    "/me/permissions",
    response_model=MyPermissionsResponse,
    summary="Get the authenticated user's dynamically resolved effective permissions",
)
def get_my_permissions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MyPermissionsResponse:
    granted, _ = rbac_service.resolve_effective_permissions(db, current_user)
    return MyPermissionsResponse(
        user_id=current_user.id,
        is_superadmin=current_user.has_role(RoleName.ADMIN.value),
        roles=[r.name for r in current_user.roles if r.is_active],
        effective_permissions=sorted(granted),
    )


# --- Central Permission Catalogue ---------------------------------------------


@router.get(
    "/permissions",
    response_model=list[PermissionModuleGroupOut],
    summary="List all permissions grouped by the 29 RentMate modules",
)
def list_permissions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[PermissionModuleGroupOut]:
    return rbac_service.list_permission_groups(db, current_user)


# --- Role Management ----------------------------------------------------------


@router.get(
    "/roles",
    response_model=list[RoleSummaryOut],
    summary="List roles (all for Owner/Superadmin; delegatable tenant roles for Managers)",
)
def list_roles(
    category: str | None = Query(default=None),
    include_inactive: bool = Query(default=True),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[RoleSummaryOut]:
    return rbac_service.list_roles(
        db, current_user, category=category, include_inactive=include_inactive
    )


@router.post(
    "/roles",
    response_model=RoleDetailOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a custom role with permissions",
)
def create_role(
    data: RoleCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RoleDetailOut:
    return rbac_service.create_role(db, current_user, data)


@router.get(
    "/roles/{role_id}",
    response_model=RoleDetailOut,
    summary="Get detailed role definition, permissions, assigned users, and recent audit logs",
)
def get_role(
    role_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RoleDetailOut:
    return rbac_service.get_role_detail(db, current_user, role_id)


@router.patch(
    "/roles/{role_id}",
    response_model=RoleDetailOut,
    summary="Edit role metadata or activate/deactivate a custom role",
)
def update_role(
    role_id: uuid.UUID,
    data: RoleUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RoleDetailOut:
    return rbac_service.update_role(db, current_user, role_id, data)


@router.post(
    "/roles/{role_id}/duplicate",
    response_model=RoleDetailOut,
    status_code=status.HTTP_201_CREATED,
    summary="Duplicate an existing role into a new custom role",
)
def duplicate_role(
    role_id: uuid.UUID,
    data: RoleDuplicateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RoleDetailOut:
    return rbac_service.duplicate_role(db, current_user, role_id, data)


@router.put(
    "/roles/{role_id}/permissions",
    response_model=RoleDetailOut,
    summary="Update permissions for a role (dynamically propagates to all assigned users)",
)
def update_role_permissions(
    role_id: uuid.UUID,
    data: RolePermissionsUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RoleDetailOut:
    return rbac_service.update_role_permissions(db, current_user, role_id, data)


@router.delete(
    "/roles/{role_id}",
    summary="Delete an unused custom role",
)
def delete_role(
    role_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    return rbac_service.delete_role(db, current_user, role_id)


# --- User Role Assignment & Per-User Overrides --------------------------------


@router.get(
    "/users/{user_id}/access",
    response_model=UserAccessDetailOut,
    summary="Inspect a user's roles, overrides, and effective permissions with source origin",
)
def get_user_access(
    user_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserAccessDetailOut:
    return rbac_service.get_user_access_detail(db, current_user, user_id)


@router.put(
    "/users/{user_id}/roles",
    response_model=UserAccessDetailOut,
    summary="Assign one or more active roles to an existing user",
)
def assign_user_roles(
    user_id: uuid.UUID,
    data: UserRoleAssignRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserAccessDetailOut:
    return rbac_service.assign_user_roles(db, current_user, user_id, data)


@router.put(
    "/users/{user_id}/overrides",
    response_model=UserAccessDetailOut,
    summary="Set or remove an explicit ALLOW/DENY per-user permission override",
)
def set_user_override(
    user_id: uuid.UUID,
    data: UserPermissionOverrideIn,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserAccessDetailOut:
    return rbac_service.set_user_permission_override(db, current_user, user_id, data)


@router.delete(
    "/users/{user_id}/overrides",
    response_model=UserAccessDetailOut,
    summary="Reset all per-user overrides and restore role defaults",
)
def reset_user_overrides(
    user_id: uuid.UUID,
    reason: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserAccessDetailOut:
    return rbac_service.reset_user_overrides(db, current_user, user_id, reason=reason)


# --- Owner Delegation Policy --------------------------------------------------


@router.get(
    "/delegation-policy",
    response_model=list[DelegationPolicyItemOut],
    summary="View Owner-defined limits on which tenant permissions Property Managers may manage",
)
def get_delegation_policy(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[DelegationPolicyItemOut]:
    return rbac_service.get_delegation_policy(db, current_user)


@router.put(
    "/delegation-policy",
    response_model=list[DelegationPolicyItemOut],
    summary="Update Owner-defined Property Manager delegation limits",
)
def update_delegation_policy(
    data: DelegationPolicyUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[DelegationPolicyItemOut]:
    return rbac_service.update_delegation_policy(db, current_user, data)


# --- Property Manager Delegated Tenant Permission Endpoints -------------------


@router.get(
    "/manager/tenants",
    response_model=list[ManagerTenantSummaryOut],
    summary="List tenants in the Property Manager's assigned properties",
)
def list_manager_tenants(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ManagerTenantSummaryOut]:
    return rbac_service.list_manager_delegated_tenants(db, current_user)


@router.get(
    "/manager/tenants/{tenant_user_id}/access",
    response_model=UserAccessDetailOut,
    summary="Inspect a managed tenant's editable vs protected permissions",
)
def get_manager_tenant_access(
    tenant_user_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserAccessDetailOut:
    return rbac_service.get_manager_tenant_access(db, current_user, tenant_user_id)


@router.put(
    "/manager/tenants/{tenant_user_id}/access",
    response_model=UserAccessDetailOut,
    summary="Update a managed tenant's delegated role or permission overrides",
)
def update_manager_tenant_access(
    tenant_user_id: uuid.UUID,
    data: ManagerTenantPermissionUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserAccessDetailOut:
    return rbac_service.manager_update_tenant_access(db, current_user, tenant_user_id, data)


# --- Immutable Audit Logs -----------------------------------------------------


@router.get(
    "/audit-logs",
    response_model=RbacAuditLogListResponse,
    summary="List immutable RBAC and permission-change audit logs",
)
def list_audit_logs(
    search: str | None = Query(default=None),
    action: str | None = Query(default=None),
    target_type: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=50, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RbacAuditLogListResponse:
    items, total = rbac_service.list_audit_logs(
        db,
        current_user,
        search=search,
        action=action,
        target_type=target_type,
        page=page,
        limit=limit,
    )
    return RbacAuditLogListResponse(data=items, total=total, page=page, limit=limit)
