"""Central Dynamic RBAC, Permission Resolution, Delegation Policy & Audit Log Service.

All effective permissions are calculated dynamically from active role assignments
and explicit user overrides on every request — never duplicated into stale user fields.
"""

from __future__ import annotations

import logging
import re
import uuid
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.permissions import (
    ALL_PERMISSION_CODES,
    MODULE_LABELS,
    PERMISSION_CATALOGUE,
    PREDEFINED_ROLES,
)
from app.models import (
    ManagerDelegationPolicy,
    Permission,
    Property,
    PropertyManager,
    RbacAuditLog,
    Role,
    RoleName,
    RolePermission,
    Tenancy,
    Tenant,
    User,
    UserPermissionOverride,
    UserRole,
)
from app.models.enums import PermissionOverrideEffect, RoleCategory
from app.schemas.rbac import (
    DelegationPolicyItemOut,
    DelegationPolicyUpdateRequest,
    EffectivePermissionItem,
    ManagerTenantPermissionUpdateRequest,
    ManagerTenantSummaryOut,
    PermissionModuleGroupOut,
    PermissionOut,
    RbacAuditLogOut,
    RoleAssignedUserOut,
    RoleCreateRequest,
    RoleDetailOut,
    RoleDuplicateRequest,
    RolePermissionsUpdateRequest,
    RoleSummaryOut,
    RoleUpdateRequest,
    UserAccessDetailOut,
    UserPermissionOverrideIn,
    UserPermissionOverrideOut,
    UserRoleAssignRequest,
)

logger = logging.getLogger("rentmate.rbac")


# --- Audit Helper -------------------------------------------------------------


def _record_audit(
    db: Session,
    *,
    actor: User,
    action: str,
    target_type: str,
    target_id: str | None = None,
    target_label: str | None = None,
    property_id: uuid.UUID | None = None,
    previous_value: dict[str, Any] | None = None,
    new_value: dict[str, Any] | None = None,
    reason: str | None = None,
) -> RbacAuditLog:
    entry = RbacAuditLog(
        actor_id=actor.id,
        actor_email=actor.email,
        action=action,
        target_type=target_type,
        target_id=target_id,
        target_label=target_label,
        property_id=property_id,
        previous_value=previous_value,
        new_value=new_value,
        reason=reason,
    )
    db.add(entry)
    return entry


def _slugify(display_name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", display_name.strip().lower()).strip("_")
    return slug[:60] or f"custom_role_{uuid.uuid4().hex[:8]}"


def _is_superadmin(user: User) -> bool:
    return user.has_role(RoleName.ADMIN.value)


def _is_owner_or_superadmin(user: User) -> bool:
    return user.has_any_role([RoleName.ADMIN.value, RoleName.PROPERTY_OWNER.value])


# --- Idempotent Seeding -------------------------------------------------------


def seed_permissions_and_roles(db: Session) -> None:
    """Idempotently seed the 29-module permission catalogue and predefined system roles."""
    existing_perms = {p.code: p for p in db.scalars(select(Permission)).all()}
    for pdef in PERMISSION_CATALOGUE:
        perm = existing_perms.get(pdef.code)
        if perm is None:
            perm = Permission(
                code=pdef.code,
                module=pdef.module,
                action=pdef.action,
                label=pdef.label,
                description=pdef.description,
                is_tenant_applicable=pdef.is_tenant_applicable,
                is_delegatable_by_default=pdef.is_delegatable_by_default,
                is_protected=pdef.is_protected,
            )
            db.add(perm)
            existing_perms[pdef.code] = perm
        else:
            perm.module = pdef.module
            perm.action = pdef.action
            perm.label = pdef.label
            perm.description = pdef.description
            perm.is_tenant_applicable = pdef.is_tenant_applicable
            perm.is_delegatable_by_default = pdef.is_delegatable_by_default
            perm.is_protected = pdef.is_protected
    db.flush()

    existing_roles = {r.name: r for r in db.scalars(select(Role)).all()}
    for rdef in PREDEFINED_ROLES:
        role = existing_roles.get(rdef.name)
        is_new_role = role is None
        if role is None:
            role = Role(
                name=rdef.name,
                display_name=rdef.display_name,
                description=rdef.description,
                category=rdef.category,
                is_system=rdef.is_system,
                is_protected=rdef.is_protected,
                is_active=True,
                can_be_delegated=rdef.can_be_delegated,
            )
            db.add(role)
            db.flush()
            existing_roles[rdef.name] = role
        else:
            # Backfill metadata on pre-existing system roles without clobbering Owner custom edits
            if not role.display_name:
                role.display_name = rdef.display_name
            if not role.description:
                role.description = rdef.description
            role.category = rdef.category
            role.is_system = rdef.is_system
            role.is_protected = rdef.is_protected
            if rdef.can_be_delegated and not role.can_be_delegated:
                role.can_be_delegated = True

        # Seed default permissions if role currently has no RolePermission rows,
        # OR always guarantee Superadmin (admin) holds all permissions.
        existing_rp_ids = set(
            db.scalars(
                select(RolePermission.permission_id).where(RolePermission.role_id == role.id)
            ).all()
        )
        if is_new_role or not existing_rp_ids or rdef.name == RoleName.ADMIN.value:
            for code in rdef.permissions:
                perm_row = existing_perms.get(code)
                if perm_row is not None and perm_row.id not in existing_rp_ids:
                    db.add(RolePermission(role_id=role.id, permission_id=perm_row.id))
                    existing_rp_ids.add(perm_row.id)

    db.commit()


def _ensure_seeded(db: Session) -> None:
    """Lazy safety check ensuring catalogue is seeded even in fresh test transactions."""
    count = db.scalar(select(func.count()).select_from(Permission)) or 0
    if count < len(PERMISSION_CATALOGUE):
        seed_permissions_and_roles(db)


# --- Dynamic Permission Resolution Engine -------------------------------------


def resolve_effective_permissions(
    db: Session,
    user: User,
    *,
    delegatable_codes: set[str] | None = None,
) -> tuple[set[str], list[EffectivePermissionItem]]:
    """Dynamically compute a user's effective permissions & origin from active roles + overrides."""
    _ensure_seeded(db)
    all_perms = list(
        db.scalars(select(Permission).order_by(Permission.module, Permission.action)).all()
    )
    is_super = _is_superadmin(user)

    # 1. Superadmin is protected and unconditionally holds every permission
    if is_super:
        items = [
            EffectivePermissionItem(
                code=p.code,
                module=p.module,
                action=p.action,
                label=p.label,
                granted=True,
                source="PROTECTED_SYSTEM",
                is_protected=p.is_protected,
                is_tenant_applicable=p.is_tenant_applicable,
                can_manager_edit=False,
            )
            for p in all_perms
        ]
        return set(ALL_PERMISSION_CODES), items

    # 2. Query active role permissions fresh from DB (guarantees immediate propagation!)
    active_roles = list(
        db.scalars(
            select(Role)
            .join(UserRole, UserRole.role_id == Role.id)
            .where(UserRole.user_id == user.id, Role.is_active.is_(True))
        ).all()
    )
    active_role_ids = [r.id for r in active_roles]
    role_name_map = {r.id: (r.display_name or r.name) for r in active_roles}

    role_grant_source: dict[uuid.UUID, str] = {}
    if active_role_ids:
        rp_rows = db.execute(
            select(RolePermission.permission_id, RolePermission.role_id).where(
                RolePermission.role_id.in_(active_role_ids)
            )
        ).all()
        for perm_id, role_id in rp_rows:
            if perm_id not in role_grant_source:
                role_grant_source[perm_id] = f"ROLE:{role_name_map.get(role_id, 'Role')}"

    # 3. Query per-user explicit overrides (ALLOW / DENY)
    overrides = {
        ov.permission_id: ov
        for ov in db.scalars(
            select(UserPermissionOverride).where(UserPermissionOverride.user_id == user.id)
        ).all()
    }

    granted_codes: set[str] = set()
    items = []
    for p in all_perms:
        ov = overrides.get(p.id)
        if ov is not None:
            if ov.effect == PermissionOverrideEffect.DENY.value:
                granted = False
                source = "OVERRIDE_DENY"
            else:
                granted = True
                source = "OVERRIDE_ALLOW"
        elif p.id in role_grant_source:
            granted = True
            source = role_grant_source[p.id]
        else:
            granted = False
            source = "NONE"

        if granted:
            granted_codes.add(p.code)

        can_mgr_edit = bool(
            delegatable_codes is not None
            and p.code in delegatable_codes
            and p.is_tenant_applicable
            and not p.is_protected
        )
        items.append(
            EffectivePermissionItem(
                code=p.code,
                module=p.module,
                action=p.action,
                label=p.label,
                granted=granted,
                source=source,
                is_protected=p.is_protected,
                is_tenant_applicable=p.is_tenant_applicable,
                can_manager_edit=can_mgr_edit,
            )
        )

    return granted_codes, items


def user_has_permission(db: Session, user: User, permission_code: str) -> bool:
    """Centralized backend permission check used by FastAPI dependencies & services."""
    if not user.is_active:
        return False
    if _is_superadmin(user):
        return True
    granted, _ = resolve_effective_permissions(db, user)
    return permission_code in granted


def user_has_any_permission(db: Session, user: User, permission_codes: list[str]) -> bool:
    if not user.is_active:
        return False
    if _is_superadmin(user):
        return True
    granted, _ = resolve_effective_permissions(db, user)
    return any(code in granted for code in permission_codes)


def require_rbac_admin(db: Session, actor: User, permission_code: str = "roles.manage") -> None:
    """Require Owner/Superadmin or explicit RBAC management permission."""
    if not user_has_permission(db, actor, permission_code):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Missing required permission: '{permission_code}'.",
        )


# --- Permission Catalogue Listing ---------------------------------------------


def list_permission_groups(db: Session, actor: User) -> list[PermissionModuleGroupOut]:
    _ensure_seeded(db)
    if not user_has_any_permission(
        db, actor, ["permissions.view", "roles.view", "tenants.manage_permissions"]
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions to view permission catalogue.",
        )

    perms = list(
        db.scalars(select(Permission).order_by(Permission.module, Permission.action)).all()
    )
    grouped: dict[str, list[PermissionOut]] = {}
    for p in perms:
        grouped.setdefault(p.module, []).append(PermissionOut.model_validate(p))

    result: list[PermissionModuleGroupOut] = []
    for mod in MODULE_LABELS:
        if mod in grouped:
            result.append(
                PermissionModuleGroupOut(
                    module=mod,
                    module_label=MODULE_LABELS[mod],
                    permissions=grouped[mod],
                )
            )
    return result


# --- Role Management CRUD -----------------------------------------------------


def _serialize_role_summary(db: Session, role: Role) -> RoleSummaryOut:
    assigned_count = (
        db.scalar(select(func.count()).select_from(UserRole).where(UserRole.role_id == role.id))
        or 0
    )
    perms_count = (
        db.scalar(
            select(func.count())
            .select_from(RolePermission)
            .where(RolePermission.role_id == role.id)
        )
        or 0
    )

    # Count distinct properties across which users with this role operate
    user_ids = list(db.scalars(select(UserRole.user_id).where(UserRole.role_id == role.id)).all())
    props_count = 0
    if user_ids:
        pm_props = set(
            db.scalars(
                select(PropertyManager.property_id).where(PropertyManager.user_id.in_(user_ids))
            ).all()
        )
        owned_props = set(
            db.scalars(select(Property.id).where(Property.owner_id.in_(user_ids))).all()
        )
        props_count = len(pm_props | owned_props)

    return RoleSummaryOut(
        id=role.id,
        name=role.name,
        display_name=role.display_name or role.name.replace("_", " ").title(),
        description=role.description,
        category=role.category,
        is_system=role.is_system,
        is_protected=role.is_protected,
        is_active=role.is_active,
        can_be_delegated=role.can_be_delegated,
        assigned_users_count=assigned_count,
        permissions_count=perms_count,
        properties_used_count=props_count,
        updated_at=role.updated_at,
    )


def list_roles(
    db: Session,
    actor: User,
    *,
    category: str | None = None,
    include_inactive: bool = True,
) -> list[RoleSummaryOut]:
    _ensure_seeded(db)
    can_view_all = user_has_any_permission(db, actor, ["roles.view", "roles.manage"])
    can_view_delegated = user_has_permission(db, actor, "tenants.manage_permissions")

    if not can_view_all and not can_view_delegated:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions to view roles.",
        )

    stmt = select(Role).order_by(Role.is_system.desc(), Role.display_name, Role.name)
    if not can_view_all:
        # Property Manager only sees active delegatable tenant roles
        stmt = stmt.where(
            Role.can_be_delegated.is_(True),
            Role.category == RoleCategory.TENANT.value,
            Role.is_active.is_(True),
        )
    else:
        if category:
            stmt = stmt.where(Role.category == category.upper())
        if not include_inactive:
            stmt = stmt.where(Role.is_active.is_(True))

    roles = list(db.scalars(stmt).all())
    return [_serialize_role_summary(db, r) for r in roles]


def get_role_detail(db: Session, actor: User, role_id: uuid.UUID) -> RoleDetailOut:
    _ensure_seeded(db)
    require_rbac_admin(db, actor, "roles.view")
    role = db.get(Role, role_id)
    if role is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role not found.")

    summary = _serialize_role_summary(db, role)
    perm_codes = sorted(
        db.scalars(
            select(Permission.code)
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .where(RolePermission.role_id == role.id)
        ).all()
    )
    users = list(
        db.scalars(
            select(User)
            .join(UserRole, UserRole.user_id == User.id)
            .where(UserRole.role_id == role.id)
            .order_by(User.full_name)
        ).all()
    )
    logs = list(
        db.scalars(
            select(RbacAuditLog)
            .where(RbacAuditLog.target_type == "ROLE", RbacAuditLog.target_id == str(role.id))
            .order_by(RbacAuditLog.created_at.desc())
            .limit(15)
        ).all()
    )

    return RoleDetailOut(
        **summary.model_dump(),
        permission_codes=perm_codes,
        assigned_users=[
            RoleAssignedUserOut(
                id=u.id, email=u.email, full_name=u.full_name, is_active=u.is_active
            )
            for u in users
        ],
        recent_audit_logs=[RbacAuditLogOut.model_validate(log) for log in logs],
    )


def _resolve_permission_rows(
    db: Session, codes: list[str], *, allow_protected: bool = True
) -> list[Permission]:
    unique_codes = list(dict.fromkeys(c.strip() for c in codes if c.strip()))
    if not unique_codes:
        return []
    rows = list(db.scalars(select(Permission).where(Permission.code.in_(unique_codes))).all())
    found = {p.code for p in rows}
    unknown = sorted(set(unique_codes) - found)
    if unknown:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown permission code(s): {', '.join(unknown)}",
        )
    if not allow_protected:
        protected = [p.code for p in rows if p.is_protected]
        if protected:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Cannot include protected permissions: {', '.join(protected)}",
            )
    return rows


def create_role(db: Session, actor: User, data: RoleCreateRequest) -> RoleDetailOut:
    _ensure_seeded(db)
    require_rbac_admin(db, actor, "roles.create")

    slug = data.name or _slugify(data.display_name)
    existing = db.scalar(select(Role).where(func.lower(Role.name) == slug.lower()))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"A role with identifier '{slug}' already exists.",
        )

    perm_rows = _resolve_permission_rows(
        db, data.permission_codes, allow_protected=_is_owner_or_superadmin(actor)
    )

    role = Role(
        name=slug,
        display_name=data.display_name,
        description=data.description,
        category=data.category.value,
        is_system=False,
        is_protected=False,
        is_active=True,
        can_be_delegated=data.can_be_delegated,
        owner_id=actor.id,
    )
    db.add(role)
    db.flush()

    for p in perm_rows:
        db.add(RolePermission(role_id=role.id, permission_id=p.id))

    _record_audit(
        db,
        actor=actor,
        action="ROLE_CREATED",
        target_type="ROLE",
        target_id=str(role.id),
        target_label=role.display_name or role.name,
        new_value={
            "name": role.name,
            "display_name": role.display_name,
            "category": role.category,
            "permissions": sorted(p.code for p in perm_rows),
        },
        reason=data.reason,
    )
    db.commit()
    return get_role_detail(db, actor, role.id)


def update_role(
    db: Session, actor: User, role_id: uuid.UUID, data: RoleUpdateRequest
) -> RoleDetailOut:
    _ensure_seeded(db)
    require_rbac_admin(db, actor, "roles.edit")

    role = db.get(Role, role_id)
    if role is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role not found.")

    if role.is_protected and data.is_active is False:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Protected system roles cannot be deactivated.",
        )

    prev = {
        "display_name": role.display_name,
        "description": role.description,
        "category": role.category,
        "is_active": role.is_active,
        "can_be_delegated": role.can_be_delegated,
    }

    action = "ROLE_UPDATED"
    if data.display_name is not None:
        role.display_name = data.display_name.strip()
    if data.description is not None:
        role.description = data.description.strip() or None
    if data.category is not None and not role.is_system:
        role.category = data.category.value
    if data.can_be_delegated is not None and not role.is_protected:
        role.can_be_delegated = data.can_be_delegated
    if data.is_active is not None:
        if role.is_system and not data.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    "Predefined system roles cannot be deactivated; "
                    "deactivate custom roles only."
                ),
            )
        role.is_active = data.is_active
        action = "ROLE_ACTIVATED" if data.is_active else "ROLE_DEACTIVATED"

    _record_audit(
        db,
        actor=actor,
        action=action,
        target_type="ROLE",
        target_id=str(role.id),
        target_label=role.display_name or role.name,
        previous_value=prev,
        new_value={
            "display_name": role.display_name,
            "description": role.description,
            "category": role.category,
            "is_active": role.is_active,
            "can_be_delegated": role.can_be_delegated,
        },
        reason=data.reason,
    )
    db.commit()
    return get_role_detail(db, actor, role.id)


def duplicate_role(
    db: Session, actor: User, role_id: uuid.UUID, data: RoleDuplicateRequest
) -> RoleDetailOut:
    _ensure_seeded(db)
    require_rbac_admin(db, actor, "roles.create")

    source_role = db.get(Role, role_id)
    if source_role is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source role not found.")

    base_slug = _slugify(data.display_name)
    slug = base_slug
    counter = 1
    while db.scalar(select(Role).where(func.lower(Role.name) == slug.lower())) is not None:
        slug = f"{base_slug}_{counter}"
        counter += 1

    # Duplicating a protected role creates a non-protected custom clone
    source_perm_ids = list(
        db.scalars(
            select(RolePermission.permission_id).where(RolePermission.role_id == source_role.id)
        ).all()
    )
    new_role = Role(
        name=slug,
        display_name=data.display_name.strip(),
        description=(
            data.description
            if data.description is not None
            else f"Cloned from {source_role.display_name or source_role.name}"
        ),
        category=RoleCategory.CUSTOM.value,
        is_system=False,
        is_protected=False,
        is_active=True,
        can_be_delegated=source_role.can_be_delegated,
        owner_id=actor.id,
    )
    db.add(new_role)
    db.flush()

    for pid in source_perm_ids:
        db.add(RolePermission(role_id=new_role.id, permission_id=pid))

    _record_audit(
        db,
        actor=actor,
        action="ROLE_DUPLICATED",
        target_type="ROLE",
        target_id=str(new_role.id),
        target_label=new_role.display_name or new_role.name,
        previous_value={"source_role": source_role.name},
        new_value={"name": new_role.name, "permissions_count": len(source_perm_ids)},
        reason=data.reason,
    )
    db.commit()
    return get_role_detail(db, actor, new_role.id)


def delete_role(db: Session, actor: User, role_id: uuid.UUID) -> dict[str, str]:
    _ensure_seeded(db)
    require_rbac_admin(db, actor, "roles.delete")

    role = db.get(Role, role_id)
    if role is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role not found.")
    if role.is_system or role.is_protected:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="System and protected roles cannot be deleted.",
        )

    assigned = (
        db.scalar(select(func.count()).select_from(UserRole).where(UserRole.role_id == role.id))
        or 0
    )
    if assigned > 0:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Cannot delete role '{role.display_name or role.name}' while "
                f"{assigned} user(s) are still assigned to it. "
                "Reassign users or deactivate instead."
            ),
        )

    label = role.display_name or role.name
    _record_audit(
        db,
        actor=actor,
        action="ROLE_DELETED",
        target_type="ROLE",
        target_id=str(role.id),
        target_label=label,
        previous_value={"name": role.name, "display_name": role.display_name},
    )
    db.delete(role)
    db.commit()
    return {"message": f"Role '{label}' deleted successfully."}


def update_role_permissions(
    db: Session,
    actor: User,
    role_id: uuid.UUID,
    data: RolePermissionsUpdateRequest,
) -> RoleDetailOut:
    """Atomically replace a role's permissions — propagates dynamically to all assigned users."""
    _ensure_seeded(db)
    require_rbac_admin(db, actor, "permissions.edit")

    role = db.get(Role, role_id)
    if role is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Role not found.")

    if role.name == RoleName.ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Superadmin permissions are protected and cannot be modified or reduced.",
        )

    target_perms = _resolve_permission_rows(
        db, data.permission_codes, allow_protected=_is_owner_or_superadmin(actor)
    )
    target_ids = {p.id for p in target_perms}

    # Prevent Owner from stripping critical role/permission admin powers from Property Owner role
    if role.name == RoleName.PROPERTY_OWNER.value:
        essential = {"roles.view", "roles.manage", "permissions.view", "permissions.edit"}
        provided_codes = {p.code for p in target_perms}
        missing = sorted(essential - provided_codes)
        if missing:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Cannot strip essential owner authority: {', '.join(missing)}",
            )

    existing_rows = list(
        db.scalars(select(RolePermission).where(RolePermission.role_id == role.id)).all()
    )
    prev_codes = sorted(
        db.scalars(
            select(Permission.code)
            .join(RolePermission, RolePermission.permission_id == Permission.id)
            .where(RolePermission.role_id == role.id)
        ).all()
    )
    existing_map = {row.permission_id: row for row in existing_rows}

    for pid, row in existing_map.items():
        if pid not in target_ids:
            db.delete(row)

    for pid in target_ids:
        if pid not in existing_map:
            db.add(RolePermission(role_id=role.id, permission_id=pid))

    new_codes = sorted(p.code for p in target_perms)
    added = sorted(set(new_codes) - set(prev_codes))
    removed = sorted(set(prev_codes) - set(new_codes))

    _record_audit(
        db,
        actor=actor,
        action="ROLE_PERMISSIONS_UPDATED",
        target_type="ROLE",
        target_id=str(role.id),
        target_label=role.display_name or role.name,
        previous_value={"permissions_count": len(prev_codes), "removed": removed},
        new_value={"permissions_count": len(new_codes), "added": added},
        reason=data.reason,
    )
    db.commit()
    return get_role_detail(db, actor, role.id)


# --- User Role Assignment & Per-User Overrides --------------------------------


def get_user_access_detail(
    db: Session,
    actor: User,
    target_user_id: uuid.UUID,
) -> UserAccessDetailOut:
    _ensure_seeded(db)
    require_rbac_admin(db, actor, "permissions.view")

    target = db.get(User, target_user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    granted, effective_items = resolve_effective_permissions(db, target)
    overrides = list(
        db.scalars(
            select(UserPermissionOverride).where(UserPermissionOverride.user_id == target.id)
        ).all()
    )
    assigned_prop_ids = list(
        db.scalars(
            select(PropertyManager.property_id).where(PropertyManager.user_id == target.id)
        ).all()
    )

    return UserAccessDetailOut(
        user_id=target.id,
        email=target.email,
        full_name=target.full_name,
        is_active=target.is_active,
        is_superadmin=_is_superadmin(target),
        roles=[_serialize_role_summary(db, r) for r in target.roles],
        assigned_property_ids=assigned_prop_ids,
        overrides=[
            UserPermissionOverrideOut(
                id=ov.id,
                permission_code=ov.permission.code,
                permission_label=ov.permission.label,
                module=ov.permission.module,
                effect=ov.effect,
                property_id=ov.property_id,
                granted_by_id=ov.granted_by_id,
                reason=ov.reason,
                updated_at=ov.updated_at,
            )
            for ov in overrides
        ],
        effective_permissions=effective_items,
        effective_permission_codes=sorted(granted),
    )


def assign_user_roles(
    db: Session,
    actor: User,
    target_user_id: uuid.UUID,
    data: UserRoleAssignRequest,
) -> UserAccessDetailOut:
    _ensure_seeded(db)
    require_rbac_admin(db, actor, "roles.assign")

    target = db.get(User, target_user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    unique_role_ids = list(dict.fromkeys(data.role_ids))
    new_roles = list(db.scalars(select(Role).where(Role.id.in_(unique_role_ids))).all())
    if len(new_roles) != len(unique_role_ids):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="One or more roles were not found."
        )

    for r in new_roles:
        if not r.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot assign inactive role '{r.display_name or r.name}'.",
            )
        if r.name == RoleName.ADMIN.value and not _is_superadmin(actor):
            _record_audit(
                db,
                actor=actor,
                action="UNAUTHORIZED_ESCALATION_ATTEMPT",
                target_type="USER",
                target_id=str(target.id),
                target_label=target.email,
                new_value={"attempted_role": r.name},
                reason="Non-superadmin attempted to assign Superadmin role",
            )
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Only an existing Superadmin can assign the Superadmin role.",
            )

    prev_role_names = sorted(r.name for r in target.roles)
    new_role_names = sorted(r.name for r in new_roles)

    # Protect final Superadmin account from losing Superadmin authority!
    if RoleName.ADMIN.value in prev_role_names and RoleName.ADMIN.value not in new_role_names:
        admin_role = db.scalar(select(Role).where(Role.name == RoleName.ADMIN.value))
        if admin_role is not None:
            other_admins = (
                db.scalar(
                    select(func.count())
                    .select_from(UserRole)
                    .join(User, User.id == UserRole.user_id)
                    .where(
                        UserRole.role_id == admin_role.id,
                        UserRole.user_id != target.id,
                        User.is_active.is_(True),
                    )
                )
                or 0
            )
            if other_admins == 0 or target.id == actor.id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=(
                        "Cannot remove Superadmin privileges from your own or "
                        "the final active Superadmin account."
                    ),
                )

    target.roles = new_roles
    _record_audit(
        db,
        actor=actor,
        action="USER_ROLE_ASSIGNED",
        target_type="USER",
        target_id=str(target.id),
        target_label=target.email,
        previous_value={"roles": prev_role_names},
        new_value={"roles": new_role_names},
        reason=data.reason,
    )
    db.commit()
    db.refresh(target)
    return get_user_access_detail(db, actor, target.id)


def set_user_permission_override(
    db: Session,
    actor: User,
    target_user_id: uuid.UUID,
    data: UserPermissionOverrideIn,
) -> UserAccessDetailOut:
    _ensure_seeded(db)
    require_rbac_admin(db, actor, "permissions.edit")

    target = db.get(User, target_user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    if _is_superadmin(target):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Superadmin permissions are protected and cannot be overridden.",
        )

    perm = db.scalar(select(Permission).where(Permission.code == data.permission_code.strip()))
    if perm is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown permission '{data.permission_code}'.",
        )

    existing = db.scalar(
        select(UserPermissionOverride).where(
            UserPermissionOverride.user_id == target.id,
            UserPermissionOverride.permission_id == perm.id,
        )
    )
    prev_effect = existing.effect if existing else None

    if data.effect is None:
        if existing is not None:
            db.delete(existing)
    else:
        if existing is None:
            db.add(
                UserPermissionOverride(
                    user_id=target.id,
                    permission_id=perm.id,
                    effect=data.effect.value,
                    property_id=data.property_id,
                    granted_by_id=actor.id,
                    reason=data.reason,
                )
            )
        else:
            existing.effect = data.effect.value
            existing.property_id = data.property_id
            existing.granted_by_id = actor.id
            existing.reason = data.reason

    _record_audit(
        db,
        actor=actor,
        action="USER_OVERRIDE_SET",
        target_type="USER",
        target_id=str(target.id),
        target_label=target.email,
        property_id=data.property_id,
        previous_value={"permission": perm.code, "effect": prev_effect},
        new_value={"permission": perm.code, "effect": data.effect.value if data.effect else None},
        reason=data.reason,
    )
    db.commit()
    return get_user_access_detail(db, actor, target.id)


def reset_user_overrides(
    db: Session,
    actor: User,
    target_user_id: uuid.UUID,
    *,
    reason: str | None = None,
) -> UserAccessDetailOut:
    _ensure_seeded(db)
    require_rbac_admin(db, actor, "permissions.edit")

    target = db.get(User, target_user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    rows = list(
        db.scalars(
            select(UserPermissionOverride).where(UserPermissionOverride.user_id == target.id)
        ).all()
    )
    removed = [{"permission": r.permission.code, "effect": r.effect} for r in rows]
    for r in rows:
        db.delete(r)

    _record_audit(
        db,
        actor=actor,
        action="USER_OVERRIDES_RESET",
        target_type="USER",
        target_id=str(target.id),
        target_label=target.email,
        previous_value={"overrides": removed},
        new_value={"overrides": []},
        reason=reason or "Reset user overrides to role defaults",
    )
    db.commit()
    return get_user_access_detail(db, actor, target.id)


# --- Owner Delegation Policy for Property Managers ----------------------------


def _get_effective_delegatable_codes_for_owner(db: Session, owner_id: uuid.UUID) -> set[str]:
    """Return set of tenant-applicable, non-protected permission codes managers may toggle."""
    _ensure_seeded(db)
    tenant_perms = list(
        db.scalars(
            select(Permission).where(
                Permission.is_tenant_applicable.is_(True),
                Permission.is_protected.is_(False),
            )
        ).all()
    )
    policies = {
        pol.permission_id: pol.can_manager_manage
        for pol in db.scalars(
            select(ManagerDelegationPolicy).where(ManagerDelegationPolicy.owner_id == owner_id)
        ).all()
    }
    allowed: set[str] = set()
    for p in tenant_perms:
        if p.id in policies:
            if policies[p.id]:
                allowed.add(p.code)
        elif p.is_delegatable_by_default:
            allowed.add(p.code)
    return allowed


def get_delegation_policy(db: Session, actor: User) -> list[DelegationPolicyItemOut]:
    _ensure_seeded(db)
    require_rbac_admin(db, actor, "permissions.configure")

    tenant_perms = list(
        db.scalars(
            select(Permission)
            .where(Permission.is_tenant_applicable.is_(True))
            .order_by(Permission.module, Permission.action)
        ).all()
    )
    policies = {
        pol.permission_id: pol.can_manager_manage
        for pol in db.scalars(
            select(ManagerDelegationPolicy).where(ManagerDelegationPolicy.owner_id == actor.id)
        ).all()
    }

    items: list[DelegationPolicyItemOut] = []
    for p in tenant_perms:
        if p.is_protected:
            can_manage = False
        elif p.id in policies:
            can_manage = policies[p.id]
        else:
            can_manage = p.is_delegatable_by_default

        items.append(
            DelegationPolicyItemOut(
                permission_id=p.id,
                code=p.code,
                module=p.module,
                label=p.label,
                description=p.description,
                is_protected=p.is_protected,
                can_manager_manage=can_manage,
            )
        )
    return items


def update_delegation_policy(
    db: Session,
    actor: User,
    data: DelegationPolicyUpdateRequest,
) -> list[DelegationPolicyItemOut]:
    _ensure_seeded(db)
    require_rbac_admin(db, actor, "permissions.configure")

    changes: list[dict[str, Any]] = []
    for item in data.items:
        perm = db.scalar(select(Permission).where(Permission.code == item.permission_code.strip()))
        if perm is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unknown permission '{item.permission_code}'.",
            )
        if perm.is_protected and item.can_manager_manage:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Protected permission '{perm.code}' cannot be delegated to managers.",
            )
        if not perm.is_tenant_applicable and item.can_manager_manage:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Permission '{perm.code}' is not tenant-applicable.",
            )

        existing = db.scalar(
            select(ManagerDelegationPolicy).where(
                ManagerDelegationPolicy.owner_id == actor.id,
                ManagerDelegationPolicy.permission_id == perm.id,
            )
        )
        prev = (
            existing.can_manager_manage
            if existing is not None
            else perm.is_delegatable_by_default
        )
        if existing is None:
            db.add(
                ManagerDelegationPolicy(
                    owner_id=actor.id,
                    permission_id=perm.id,
                    can_manager_manage=item.can_manager_manage,
                )
            )
        else:
            existing.can_manager_manage = item.can_manager_manage

        if prev != item.can_manager_manage:
            changes.append(
                {
                    "permission": perm.code,
                    "previous": prev,
                    "new": item.can_manager_manage,
                }
            )

    if changes:
        _record_audit(
            db,
            actor=actor,
            action="DELEGATION_POLICY_UPDATED",
            target_type="DELEGATION_POLICY",
            target_id=str(actor.id),
            target_label=f"Delegation policy ({actor.email})",
            new_value={"changes": changes},
            reason=data.reason,
        )
    db.commit()
    return get_delegation_policy(db, actor)


# --- Property Manager Delegated Tenant Permission Control ---------------------


def _get_manager_scope_context(
    db: Session, manager: User
) -> tuple[list[Property], set[uuid.UUID], set[str]]:
    """Resolve properties assigned to ``manager``, visible tenant user IDs, & delegatable perms."""
    managed_props = list(
        db.scalars(
            select(Property)
            .join(PropertyManager, PropertyManager.property_id == Property.id)
            .where(PropertyManager.user_id == manager.id)
        ).all()
    )
    if not managed_props:
        return [], set(), set()

    prop_ids = [p.id for p in managed_props]
    owner_ids = {p.owner_id for p in managed_props}

    # Intersection of delegatable permissions across owners of manager's assigned properties
    delegatable: set[str] | None = None
    for oid in owner_ids:
        owner_set = _get_effective_delegatable_codes_for_owner(db, oid)
        delegatable = owner_set if delegatable is None else (delegatable & owner_set)
    final_delegatable = delegatable or set()

    # Tenants linked to manager's assigned properties (tenancies or owner's tenants)
    tenancy_emails = set(
        db.scalars(
            select(func.lower(Tenant.email))
            .join(Tenancy, Tenancy.tenant_id == Tenant.id)
            .where(Tenancy.property_id.in_(prop_ids))
        ).all()
    )
    owner_tenant_emails = set(
        db.scalars(
            select(func.lower(Tenant.email)).where(Tenant.owner_id.in_(owner_ids))
        ).all()
    )
    all_emails = tenancy_emails | owner_tenant_emails

    tenant_user_ids: set[uuid.UUID] = set()
    if all_emails:
        users = list(db.scalars(select(User).where(func.lower(User.email).in_(all_emails))).all())
        for u in users:
            # Strictly ONLY pure tenant-category users (never Owners, Admins, or other Managers!)
            has_staff_role = any(
                r.category in (RoleCategory.SYSTEM.value, RoleCategory.MANAGEMENT.value)
                for r in u.roles
            )
            if not has_staff_role:
                tenant_user_ids.add(u.id)

    return managed_props, tenant_user_ids, final_delegatable


def list_manager_delegated_tenants(db: Session, manager: User) -> list[ManagerTenantSummaryOut]:
    _ensure_seeded(db)
    if not user_has_permission(db, manager, "tenants.manage_permissions"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to manage tenant permissions.",
        )

    managed_props, tenant_user_ids, _ = _get_manager_scope_context(db, manager)
    if not tenant_user_ids:
        return []

    prop_names = [p.name for p in managed_props]
    users = list(
        db.scalars(
            select(User).where(User.id.in_(tenant_user_ids)).order_by(User.full_name)
        ).all()
    )
    result: list[ManagerTenantSummaryOut] = []
    for u in users:
        ov_count = (
            db.scalar(
                select(func.count())
                .select_from(UserPermissionOverride)
                .where(UserPermissionOverride.user_id == u.id)
            )
            or 0
        )
        result.append(
            ManagerTenantSummaryOut(
                user_id=u.id,
                email=u.email,
                full_name=u.full_name,
                is_active=u.is_active,
                role_names=[r.name for r in u.roles],
                role_display_names=[r.display_name or r.name for r in u.roles],
                overrides_count=ov_count,
                property_names=prop_names,
            )
        )
    return result


def get_manager_tenant_access(
    db: Session,
    manager: User,
    tenant_user_id: uuid.UUID,
) -> UserAccessDetailOut:
    _ensure_seeded(db)
    if not user_has_permission(db, manager, "tenants.manage_permissions"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to manage tenant permissions.",
        )

    _, tenant_user_ids, delegatable_codes = _get_manager_scope_context(db, manager)
    if tenant_user_id not in tenant_user_ids:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Target user is not a tenant within your assigned properties.",
        )

    target = db.get(User, tenant_user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Tenant user not found.")

    granted, effective_items = resolve_effective_permissions(
        db, target, delegatable_codes=delegatable_codes
    )
    # Show ONLY tenant-applicable permissions in Manager's delegated tenant screen
    tenant_items = [item for item in effective_items if item.is_tenant_applicable]
    overrides = list(
        db.scalars(
            select(UserPermissionOverride).where(UserPermissionOverride.user_id == target.id)
        ).all()
    )

    return UserAccessDetailOut(
        user_id=target.id,
        email=target.email,
        full_name=target.full_name,
        is_active=target.is_active,
        is_superadmin=False,
        roles=[_serialize_role_summary(db, r) for r in target.roles],
        assigned_property_ids=[],
        overrides=[
            UserPermissionOverrideOut(
                id=ov.id,
                permission_code=ov.permission.code,
                permission_label=ov.permission.label,
                module=ov.permission.module,
                effect=ov.effect,
                property_id=ov.property_id,
                granted_by_id=ov.granted_by_id,
                reason=ov.reason,
                updated_at=ov.updated_at,
            )
            for ov in overrides
        ],
        effective_permissions=tenant_items,
        effective_permission_codes=sorted(granted),
    )


def manager_update_tenant_access(
    db: Session,
    manager: User,
    tenant_user_id: uuid.UUID,
    data: ManagerTenantPermissionUpdateRequest,
) -> UserAccessDetailOut:
    """Apply delegated tenant role or permission overrides with strict non-escalation checks."""
    _ensure_seeded(db)
    if not user_has_permission(db, manager, "tenants.manage_permissions"):
        _record_audit(
            db,
            actor=manager,
            action="UNAUTHORIZED_ESCALATION_ATTEMPT",
            target_type="USER",
            target_id=str(tenant_user_id),
            reason="Actor lacks tenants.manage_permissions",
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to manage tenant permissions.",
        )

    managed_props, tenant_user_ids, delegatable_codes = _get_manager_scope_context(db, manager)
    managed_prop_ids = {p.id for p in managed_props}

    if data.property_id is not None and data.property_id not in managed_prop_ids:
        _record_audit(
            db,
            actor=manager,
            action="UNAUTHORIZED_ESCALATION_ATTEMPT",
            target_type="USER",
            target_id=str(tenant_user_id),
            property_id=data.property_id,
            reason="Manager attempted tenant permission update on unmanaged property",
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You cannot manage permissions for an unassigned property.",
        )

    target = db.get(User, tenant_user_id)
    if target is None or tenant_user_id not in tenant_user_ids:
        _record_audit(
            db,
            actor=manager,
            action="UNAUTHORIZED_ESCALATION_ATTEMPT",
            target_type="USER",
            target_id=str(tenant_user_id),
            target_label=target.email if target else None,
            reason="Manager attempted to edit non-tenant or out-of-scope user permissions",
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You may only edit permissions of tenants within your assigned properties.",
        )

    # 1. Optional approved tenant role assignment
    if data.role_id is not None:
        role = db.get(Role, data.role_id)
        if (
            role is None
            or not role.is_active
            or not role.can_be_delegated
            or role.category != RoleCategory.TENANT.value
            or role.is_protected
        ):
            _record_audit(
                db,
                actor=manager,
                action="UNAUTHORIZED_ESCALATION_ATTEMPT",
                target_type="USER",
                target_id=str(target.id),
                target_label=target.email,
                new_value={"attempted_role_id": str(data.role_id)},
                reason="Manager attempted to assign non-delegatable or privileged role",
            )
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Managers may only assign Owner-approved active tenant roles.",
            )
        prev_roles = sorted(r.name for r in target.roles)
        target.roles = [role]
        _record_audit(
            db,
            actor=manager,
            action="USER_ROLE_ASSIGNED",
            target_type="USER",
            target_id=str(target.id),
            target_label=target.email,
            property_id=data.property_id,
            previous_value={"roles": prev_roles},
            new_value={"roles": [role.name]},
            reason=data.reason or "Delegated tenant role assignment by Property Manager",
        )

    # 2. Validate & apply delegated permission overrides (strict non-escalation!)
    for ov_in in data.overrides:
        perm = db.scalar(select(Permission).where(Permission.code == ov_in.permission_code.strip()))
        if perm is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unknown permission '{ov_in.permission_code}'.",
            )
        if perm.is_protected or not perm.is_tenant_applicable or perm.code not in delegatable_codes:
            _record_audit(
                db,
                actor=manager,
                action="UNAUTHORIZED_ESCALATION_ATTEMPT",
                target_type="USER",
                target_id=str(target.id),
                target_label=target.email,
                property_id=data.property_id,
                new_value={
                    "attempted_permission": perm.code,
                    "effect": ov_in.effect.value if ov_in.effect else None,
                },
                reason="Manager attempted to modify protected or non-delegated permission",
            )
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"Permission '{perm.code}' is protected by the Property Owner "
                    "and cannot be modified by a Property Manager."
                ),
            )

        existing = db.scalar(
            select(UserPermissionOverride).where(
                UserPermissionOverride.user_id == target.id,
                UserPermissionOverride.permission_id == perm.id,
            )
        )
        prev_effect = existing.effect if existing else None

        if ov_in.effect is None:
            if existing is not None:
                db.delete(existing)
        else:
            if existing is None:
                db.add(
                    UserPermissionOverride(
                        user_id=target.id,
                        permission_id=perm.id,
                        effect=ov_in.effect.value,
                        property_id=data.property_id,
                        granted_by_id=manager.id,
                        reason=ov_in.reason or data.reason,
                    )
                )
            else:
                existing.effect = ov_in.effect.value
                existing.property_id = data.property_id
                existing.granted_by_id = manager.id
                existing.reason = ov_in.reason or data.reason

        _record_audit(
            db,
            actor=manager,
            action="USER_OVERRIDE_SET",
            target_type="USER",
            target_id=str(target.id),
            target_label=target.email,
            property_id=data.property_id,
            previous_value={"permission": perm.code, "effect": prev_effect},
            new_value={
                "permission": perm.code,
                "effect": ov_in.effect.value if ov_in.effect else None,
            },
            reason=ov_in.reason or data.reason,
        )

    db.commit()
    return get_manager_tenant_access(db, manager, target.id)


# --- Audit Logs ---------------------------------------------------------------


def list_audit_logs(
    db: Session,
    actor: User,
    *,
    search: str | None = None,
    action: str | None = None,
    target_type: str | None = None,
    page: int = 1,
    limit: int = 50,
) -> tuple[list[RbacAuditLogOut], int]:
    _ensure_seeded(db)
    can_view_all = user_has_permission(db, actor, "audit_logs.view")
    can_view_own_delegation = user_has_permission(db, actor, "tenants.manage_permissions")

    if not can_view_all and not can_view_own_delegation:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions to view audit logs.",
        )

    stmt = select(RbacAuditLog)
    if not can_view_all:
        # Property Manager sees only their own permission-change history
        stmt = stmt.where(RbacAuditLog.actor_id == actor.id)

    if action and action.strip():
        stmt = stmt.where(RbacAuditLog.action == action.strip().upper())
    if target_type and target_type.strip():
        stmt = stmt.where(RbacAuditLog.target_type == target_type.strip().upper())
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                RbacAuditLog.actor_email.ilike(pattern),
                RbacAuditLog.target_label.ilike(pattern),
                RbacAuditLog.action.ilike(pattern),
                RbacAuditLog.reason.ilike(pattern),
            )
        )

    all_rows = list(db.scalars(stmt.order_by(RbacAuditLog.created_at.desc())).all())
    total = len(all_rows)
    safe_page = max(1, page)
    safe_limit = min(max(1, limit), 100)
    start = (safe_page - 1) * safe_limit
    slice_rows = all_rows[start : start + safe_limit]

    return [RbacAuditLogOut.model_validate(r) for r in slice_rows], total
