"""User management and role-scoped account invitation service.

Enforces strict RBAC and anti-IDOR checks on the backend:
- Owners/Admins manage managers and tenants within their portfolio.
- Managers may create/invite tenants for properties they manage, without owner-only
  administrative privileges (cannot create managers/owners, edit users, or deactivate accounts).
- Tenants have no access to user management endpoints (403 Forbidden).
- Public registration remains strictly lowest-privilege (tenant only).
"""

from __future__ import annotations

import hashlib
import logging
import secrets
import uuid
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models import (
    Property,
    PropertyManager,
    Role,
    RoleName,
    Tenancy,
    Tenant,
    User,
    UserInvitation,
)
from app.models.enums import RoleCategory, TenantStatus, UserStatus
from app.schemas.auth import RoleOut
from app.schemas.user_management import (
    AssignedPropertySummary,
    InvitationAcceptRequest,
    InvitationValidateResponse,
    ManagedUserCreate,
    ManagedUserOut,
    ManagedUserUpdate,
    UserInvitationCreate,
    UserInvitationOut,
)
from app.services.access import can_manage_property, is_admin
from app.services.auth_service import ensure_default_roles, issue_token

logger = logging.getLogger("rentmate.users")

ALLOWED_OWNER_CREATE_ROLES = {RoleName.PROPERTY_MANAGER.value, RoleName.TENANT.value}
ALLOWED_ADMIN_CREATE_ROLES = {
    RoleName.PROPERTY_OWNER.value,
    RoleName.PROPERTY_MANAGER.value,
    RoleName.TENANT.value,
}
ALLOWED_MANAGER_CREATE_ROLES = {RoleName.TENANT.value}


def _is_owner_or_admin(user: User) -> bool:
    return user.has_any_role([RoleName.ADMIN.value, RoleName.PROPERTY_OWNER.value])


def _is_staff(user: User) -> bool:
    return user.has_any_role(
        [
            RoleName.ADMIN.value,
            RoleName.PROPERTY_OWNER.value,
            RoleName.SENIOR_PROPERTY_MANAGER.value,
            RoleName.PROPERTY_MANAGER.value,
        ]
    )


def _split_name(full_name: str) -> tuple[str, str]:
    parts = full_name.strip().split(None, 1)
    first = parts[0] if parts else "Tenant"
    last = parts[1] if len(parts) > 1 else "-"
    return first[:100], last[:100]


def _resolve_target_role(db: Session, actor: User, role_name: str) -> Role:
    """Validate that ``actor`` is permitted to assign ``role_name`` and return Role."""
    clean = role_name.strip().lower()
    ensure_default_roles(db)

    role_obj = db.scalar(select(Role).where(func.lower(Role.name) == clean))
    if role_obj is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid role '{role_name}'.",
        )
    if not role_obj.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Role '{role_obj.name}' is currently inactive and cannot be assigned.",
        )

    if is_admin(actor):
        if role_obj.name == RoleName.ADMIN.value:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Superadmin accounts cannot be created via standard user provisioning.",
            )
    elif actor.has_role(RoleName.PROPERTY_OWNER.value):
        if role_obj.is_protected or role_obj.name in {
            RoleName.ADMIN.value,
            RoleName.PROPERTY_OWNER.value,
        }:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Your role is not permitted to create or assign the '{clean}' role.",
            )
        if role_obj.owner_id is not None and role_obj.owner_id != actor.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not own the requested custom role.",
            )
    elif actor.has_any_role(
        [RoleName.PROPERTY_MANAGER.value, RoleName.SENIOR_PROPERTY_MANAGER.value]
    ):
        if not (role_obj.can_be_delegated and role_obj.category == RoleCategory.TENANT):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Your role is not permitted to create or assign the '{clean}' role.",
            )
    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to create or invite users.",
        )

    return role_obj


def _validate_actor_properties(
    db: Session,
    actor: User,
    property_ids: list[uuid.UUID],
    *,
    require_ownership: bool = False,
) -> list[Property]:
    """Ensure every referenced property exists and ``actor`` is authorized for it."""
    if not property_ids:
        return []
    unique_ids = list(dict.fromkeys(property_ids))
    props: list[Property] = []
    for pid in unique_ids:
        prop = db.get(Property, pid)
        if prop is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Referenced property not found.",
            )
        if require_ownership:
            if not is_admin(actor) and prop.owner_id != actor.id:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="You do not own the referenced property.",
                )
        else:
            if not can_manage_property(db, actor, prop):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="You do not have access to the referenced property.",
                )
        props.append(prop)
    return props


def _ensure_tenant_profile_for_user(
    db: Session,
    *,
    owner_id: uuid.UUID,
    email: str,
    full_name: str,
    phone: str | None,
    tenant_id: uuid.UUID | None = None,
) -> Tenant:
    """Link an existing Tenant profile or create one so the tenant user integrates end-to-end."""
    if tenant_id is not None:
        existing_by_id = db.get(Tenant, tenant_id)
        if existing_by_id is not None:
            return existing_by_id

    existing = db.scalar(
        select(Tenant).where(
            Tenant.owner_id == owner_id,
            func.lower(Tenant.email) == email.lower(),
        )
    )
    if existing is not None:
        return existing

    first_name, last_name = _split_name(full_name)
    tenant = Tenant(
        owner_id=owner_id,
        first_name=first_name,
        last_name=last_name,
        email=email.lower(),
        phone=phone,
        status=TenantStatus.ACTIVE,
    )
    db.add(tenant)
    db.flush()
    return tenant


def _resolve_tenant_owner_id(
    db: Session,
    actor: User,
    prop: Property | None,
) -> uuid.UUID:
    """Resolve the owner_id under which a new Tenant profile should be created."""
    if prop is not None:
        return prop.owner_id
    if _is_owner_or_admin(actor):
        return actor.id
    # Manager without explicit property_id: use owner of their first managed property if any
    managed_prop = db.scalar(
        select(Property)
        .join(PropertyManager, PropertyManager.property_id == Property.id)
        .where(PropertyManager.user_id == actor.id)
        .limit(1)
    )
    if managed_prop is not None:
        return managed_prop.owner_id
    return actor.id


def _serialize_managed_user(db: Session, user: User) -> ManagedUserOut:
    """Build ManagedUserOut including assigned properties and tenant profile ID."""
    pm_rows = db.scalars(
        select(Property)
        .join(PropertyManager, PropertyManager.property_id == Property.id)
        .where(PropertyManager.user_id == user.id)
        .order_by(Property.name)
    ).all()
    assigned_props = [AssignedPropertySummary(id=p.id, name=p.name) for p in pm_rows]

    tenant_profile = db.scalar(
        select(Tenant).where(func.lower(Tenant.email) == user.email.lower()).limit(1)
    )

    return ManagedUserOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone=user.phone,
        is_active=user.is_active,
        is_verified=user.is_verified,
        status=str(user.status),
        roles=[RoleOut.model_validate(r) for r in user.roles],
        assigned_properties=assigned_props,
        tenant_profile_id=tenant_profile.id if tenant_profile else None,
        created_at=user.created_at,
    )


def _get_visible_user_ids_for_owner(db: Session, owner: User) -> set[uuid.UUID]:
    """Return user IDs visible to a non-admin property owner."""
    visible: set[uuid.UUID] = {owner.id}

    owner_prop_ids = list(
        db.scalars(select(Property.id).where(Property.owner_id == owner.id)).all()
    )
    if owner_prop_ids:
        mgr_ids = db.scalars(
            select(PropertyManager.user_id).where(PropertyManager.property_id.in_(owner_prop_ids))
        ).all()
        visible.update(mgr_ids)

    tenant_emails = list(
        db.scalars(select(func.lower(Tenant.email)).where(Tenant.owner_id == owner.id)).all()
    )
    if tenant_emails:
        tenant_user_ids = db.scalars(
            select(User.id).where(func.lower(User.email).in_(tenant_emails))
        ).all()
        visible.update(tenant_user_ids)

    invited_user_ids = db.scalars(
        select(UserInvitation.accepted_user_id).where(
            UserInvitation.invited_by_id == owner.id,
            UserInvitation.accepted_user_id.is_not(None),
        )
    ).all()
    visible.update(uid for uid in invited_user_ids if uid is not None)

    return visible


def _get_visible_user_ids_for_manager(db: Session, manager: User) -> set[uuid.UUID]:
    """Return tenant user IDs visible to a property manager (strictly tenant-scoped)."""
    visible: set[uuid.UUID] = set()

    managed_prop_ids = list(
        db.scalars(
            select(PropertyManager.property_id).where(PropertyManager.user_id == manager.id)
        ).all()
    )
    if managed_prop_ids:
        # Tenants with tenancies on managed properties, or owned by the owners of managed properties
        tenancy_emails = list(
            db.scalars(
                select(func.lower(Tenant.email))
                .join(Tenancy, Tenancy.tenant_id == Tenant.id)
                .where(Tenancy.property_id.in_(managed_prop_ids))
            ).all()
        )
        prop_owner_ids = list(
            db.scalars(select(Property.owner_id).where(Property.id.in_(managed_prop_ids))).all()
        )
        owner_tenant_emails = (
            list(
                db.scalars(
                    select(func.lower(Tenant.email)).where(Tenant.owner_id.in_(prop_owner_ids))
                ).all()
            )
            if prop_owner_ids
            else []
        )
        all_emails = set(tenancy_emails) | set(owner_tenant_emails)
        if all_emails:
            users = db.scalars(select(User).where(func.lower(User.email).in_(all_emails))).all()
            for u in users:
                has_tenant_cat = any(
                    r.is_active and r.category == RoleCategory.TENANT for r in u.roles
                )
                if (u.has_role(RoleName.TENANT.value) or has_tenant_cat) and not _is_owner_or_admin(
                    u
                ):
                    visible.add(u.id)

    invited_user_ids = db.scalars(
        select(UserInvitation.accepted_user_id).where(
            UserInvitation.invited_by_id == manager.id,
            UserInvitation.accepted_user_id.is_not(None),
        )
    ).all()
    visible.update(uid for uid in invited_user_ids if uid is not None)

    return visible


def list_users(
    db: Session,
    actor: User,
    *,
    search: str | None = None,
    role: str | None = None,
    is_active: bool | None = None,
    page: int = 1,
    limit: int = 25,
) -> tuple[list[ManagedUserOut], int]:
    """List users authorized for ``actor`` with optional filtering."""
    if not _is_staff(actor):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions to view user directory.",
        )

    stmt = select(User)

    if is_admin(actor):
        pass
    elif actor.has_role(RoleName.PROPERTY_OWNER.value):
        visible_ids = _get_visible_user_ids_for_owner(db, actor)
        if not visible_ids:
            return [], 0
        stmt = stmt.where(User.id.in_(visible_ids))
    else:
        # Property Manager: strictly tenant users in managed scope
        visible_ids = _get_visible_user_ids_for_manager(db, actor)
        if not visible_ids:
            return [], 0
        stmt = stmt.where(User.id.in_(visible_ids))

    if search and search.strip():
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                User.full_name.ilike(pattern),
                User.email.ilike(pattern),
                User.phone.ilike(pattern),
            )
        )

    if is_active is not None:
        stmt = stmt.where(User.is_active == is_active)

    all_matching = list(db.scalars(stmt.order_by(User.created_at.desc())).all())

    if role and role.strip():
        target_role = role.strip().lower()
        all_matching = [u for u in all_matching if u.has_role(target_role)]

    total = len(all_matching)
    safe_page = max(1, page)
    safe_limit = min(max(1, limit), 100)
    start = (safe_page - 1) * safe_limit
    page_items = all_matching[start : start + safe_limit]

    return [_serialize_managed_user(db, u) for u in page_items], total


def get_managed_user(db: Session, actor: User, user_id: uuid.UUID) -> ManagedUserOut:
    """Return a single managed user if authorized for ``actor``."""
    if not _is_staff(actor):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions.",
        )

    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    if not is_admin(actor):
        if actor.has_role(RoleName.PROPERTY_OWNER.value):
            if target.id not in _get_visible_user_ids_for_owner(db, actor):
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND, detail="User not found."
                )
        else:
            if target.id not in _get_visible_user_ids_for_manager(db, actor):
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND, detail="User not found."
                )

    return _serialize_managed_user(db, target)


def create_managed_user(db: Session, actor: User, data: ManagedUserCreate) -> ManagedUserOut:
    """Create a Manager or Tenant account directly with backend RBAC enforcement."""
    role_obj = _resolve_target_role(db, actor, data.role)

    existing = db.scalar(select(User).where(func.lower(User.email) == data.email.lower()))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    # Validate property assignments if provided
    is_management_or_custom = role_obj.category in (RoleCategory.MANAGEMENT, RoleCategory.CUSTOM)
    require_ownership = is_management_or_custom
    props = _validate_actor_properties(
        db, actor, data.property_ids, require_ownership=require_ownership
    )

    user = User(
        email=data.email,
        password_hash=hash_password(data.password),
        full_name=data.full_name,
        phone=data.phone,
        is_active=True,
        is_verified=True,
        status=UserStatus.ACTIVE,
    )
    user.roles.append(role_obj)
    db.add(user)
    db.flush()

    if is_management_or_custom:
        for prop in props:
            db.add(PropertyManager(property_id=prop.id, user_id=user.id))
    elif role_obj.category == RoleCategory.TENANT:
        primary_prop = props[0] if props else None
        owner_id = _resolve_tenant_owner_id(db, actor, primary_prop)
        _ensure_tenant_profile_for_user(
            db,
            owner_id=owner_id,
            email=user.email,
            full_name=user.full_name,
            phone=user.phone,
            tenant_id=data.tenant_id,
        )

    db.commit()
    db.refresh(user)
    logger.info(
        "User %s (%s) created by %s",
        user.email,
        role_obj.name,
        actor.email,
    )
    return _serialize_managed_user(db, user)


def update_managed_user(
    db: Session,
    actor: User,
    user_id: uuid.UUID,
    data: ManagedUserUpdate,
) -> ManagedUserOut:
    """Owner/Admin update of user profile, status, or role."""
    if not _is_owner_or_admin(actor):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only property owners or administrators can edit user accounts.",
        )

    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    if not is_admin(actor):
        if target.id not in _get_visible_user_ids_for_owner(db, actor):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
        if target.has_role(RoleName.ADMIN.value) or (
            target.has_role(RoleName.PROPERTY_OWNER.value) and target.id != actor.id
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cannot modify administrator or other owner accounts.",
            )

    if data.is_active is False and target.id == actor.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot deactivate your own account.",
        )

    if data.full_name is not None:
        target.full_name = data.full_name
    if data.phone is not None:
        target.phone = data.phone.strip() or None
    if data.is_active is not None:
        target.is_active = data.is_active
        target.status = UserStatus.ACTIVE if data.is_active else UserStatus.INACTIVE

    if data.role is not None:
        if target.id == actor.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You cannot change your own role.",
            )
        new_role = _resolve_target_role(db, actor, data.role)
        target.roles = [new_role]

    db.commit()
    db.refresh(target)
    return _serialize_managed_user(db, target)


def assign_manager_properties(
    db: Session,
    actor: User,
    user_id: uuid.UUID,
    property_ids: list[uuid.UUID],
) -> ManagedUserOut:
    """Assign/replace properties managed by a Property Manager (Owner/Admin only)."""
    if not _is_owner_or_admin(actor):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only property owners or administrators can assign properties to managers.",
        )

    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    can_assign_props = any(
        r.is_active and r.category in (RoleCategory.MANAGEMENT, RoleCategory.CUSTOM)
        for r in target.roles
    )
    if not can_assign_props:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Property assignments apply only to Property Manager "
                "or management/custom role accounts."
            ),
        )

    validated_props = _validate_actor_properties(
        db, actor, property_ids, require_ownership=True
    )
    validated_ids = {p.id for p in validated_props}

    # Only touch assignments belonging to properties owned by actor (or all if admin)
    existing_stmt = select(PropertyManager).where(PropertyManager.user_id == target.id)
    if not is_admin(actor):
        actor_prop_ids = list(
            db.scalars(select(Property.id).where(Property.owner_id == actor.id)).all()
        )
        existing_stmt = existing_stmt.where(PropertyManager.property_id.in_(actor_prop_ids))

    existing_rows = list(db.scalars(existing_stmt).all())
    existing_map = {row.property_id: row for row in existing_rows}

    for pid, row in existing_map.items():
        if pid not in validated_ids:
            db.delete(row)

    for pid in validated_ids:
        if pid not in existing_map:
            db.add(PropertyManager(property_id=pid, user_id=target.id))

    db.commit()
    db.refresh(target)
    return _serialize_managed_user(db, target)


# --- Invitations --------------------------------------------------------------


def _invitation_status(inv: UserInvitation, now: datetime) -> str:
    if inv.accepted_at is not None:
        return "ACCEPTED"
    if inv.revoked_at is not None:
        return "REVOKED"
    exp = inv.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=UTC)
    if exp < now:
        return "EXPIRED"
    return "PENDING"


def _serialize_invitation(db: Session, inv: UserInvitation) -> UserInvitationOut:
    now = datetime.now(UTC)
    prop_name: str | None = None
    if inv.property_id is not None:
        prop = db.get(Property, inv.property_id)
        if prop is not None:
            prop_name = prop.name

    return UserInvitationOut(
        id=inv.id,
        email=inv.email,
        full_name=inv.full_name,
        phone=inv.phone,
        role_name=inv.role_name,
        property_id=inv.property_id,
        property_name=prop_name,
        tenant_id=inv.tenant_id,
        status=_invitation_status(inv, now),
        expires_at=inv.expires_at,
        accepted_at=inv.accepted_at,
        revoked_at=inv.revoked_at,
        created_at=inv.created_at,
    )


def create_invitation(
    db: Session,
    actor: User,
    data: UserInvitationCreate,
) -> tuple[UserInvitationOut, str, str]:
    """Create a single-use, cryptographically signed invitation link."""
    role_obj = _resolve_target_role(db, actor, data.role)

    existing_user = db.scalar(select(User).where(func.lower(User.email) == data.email.lower()))
    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    if data.property_id is not None:
        _validate_actor_properties(
            db,
            actor,
            [data.property_id],
            require_ownership=(role_obj.name == RoleName.PROPERTY_MANAGER.value),
        )

    if data.tenant_id is not None:
        tenant = db.get(Tenant, data.tenant_id)
        if tenant is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND, detail="Tenant profile not found."
            )

    now = datetime.now(UTC)
    # Revoke prior pending invitations for the same email to avoid duplicate active links
    prior = db.scalars(
        select(UserInvitation).where(
            func.lower(UserInvitation.email) == data.email.lower(),
            UserInvitation.accepted_at.is_(None),
            UserInvitation.revoked_at.is_(None),
        )
    ).all()
    for p in prior:
        p.revoked_at = now

    raw_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
    expires_at = now + timedelta(days=data.expires_in_days)

    invitation = UserInvitation(
        email=data.email,
        full_name=data.full_name,
        phone=data.phone,
        role_name=role_obj.name,
        token_hash=token_hash,
        invited_by_id=actor.id,
        property_id=data.property_id,
        tenant_id=data.tenant_id,
        expires_at=expires_at,
    )
    db.add(invitation)
    db.commit()
    db.refresh(invitation)

    invite_url = f"/#accept-invite?token={raw_token}"
    logger.info(
        "Invitation created for %s (role=%s) by %s",
        invitation.email,
        invitation.role_name,
        actor.email,
    )
    return _serialize_invitation(db, invitation), raw_token, invite_url


def list_invitations(db: Session, actor: User) -> list[UserInvitationOut]:
    """List invitations created by ``actor`` (or all if admin)."""
    if not _is_staff(actor):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions to view invitations.",
        )

    stmt = select(UserInvitation).order_by(UserInvitation.created_at.desc())
    if not is_admin(actor):
        stmt = stmt.where(UserInvitation.invited_by_id == actor.id)

    rows = list(db.scalars(stmt).all())
    return [_serialize_invitation(db, inv) for inv in rows]


def revoke_invitation(db: Session, actor: User, invitation_id: uuid.UUID) -> UserInvitationOut:
    """Revoke an active invitation."""
    if not _is_staff(actor):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions.",
        )

    inv = db.get(UserInvitation, invitation_id)
    if inv is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invitation not found.")
    if not is_admin(actor) and inv.invited_by_id != actor.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invitation not found.")
    if inv.accepted_at is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot revoke an invitation that has already been accepted.",
        )

    inv.revoked_at = datetime.now(UTC)
    db.commit()
    db.refresh(inv)
    return _serialize_invitation(db, inv)


def _lookup_valid_invitation(db: Session, raw_token: str) -> UserInvitation:
    clean = raw_token.strip()
    if not clean:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invitation token is required.",
        )

    token_hash = hashlib.sha256(clean.encode("utf-8")).hexdigest()
    inv = db.scalar(select(UserInvitation).where(UserInvitation.token_hash == token_hash))
    if inv is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or unrecognized invitation token.",
        )
    if inv.accepted_at is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This invitation has already been used.",
        )
    if inv.revoked_at is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This invitation has been revoked.",
        )
    now = datetime.now(UTC)
    exp = inv.expires_at
    if exp.tzinfo is None:
        exp = exp.replace(tzinfo=UTC)
    if exp < now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This invitation has expired. Please request a new invitation.",
        )

    existing_user = db.scalar(select(User).where(func.lower(User.email) == inv.email.lower()))
    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    return inv


def validate_invitation(db: Session, raw_token: str) -> InvitationValidateResponse:
    """Validate an invitation token and return safe preview metadata."""
    inv = _lookup_valid_invitation(db, raw_token)
    prop_name: str | None = None
    if inv.property_id is not None:
        prop = db.get(Property, inv.property_id)
        if prop is not None:
            prop_name = prop.name

    return InvitationValidateResponse(
        valid=True,
        email=inv.email,
        full_name=inv.full_name,
        phone=inv.phone,
        role_name=inv.role_name,
        property_name=prop_name,
        expires_at=inv.expires_at,
    )


def accept_invitation(db: Session, data: InvitationAcceptRequest) -> tuple[User, str]:
    """Complete invited user onboarding: create account, bind role/property/tenant, issue JWT."""
    inv = _lookup_valid_invitation(db, data.token)

    ensure_default_roles(db)
    role_obj = db.scalar(select(Role).where(Role.name == inv.role_name))
    if role_obj is None:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Invited role is not configured.",
        )

    final_name = (data.full_name or inv.full_name).strip()
    final_phone = (data.phone if data.phone is not None else inv.phone)
    if final_phone is not None:
        final_phone = final_phone.strip() or None

    user = User(
        email=inv.email.lower(),
        password_hash=hash_password(data.password),
        full_name=final_name,
        phone=final_phone,
        is_active=True,
        is_verified=True,
        status=UserStatus.ACTIVE,
    )
    user.roles.append(role_obj)
    db.add(user)
    db.flush()

    if (
        role_obj.category in (RoleCategory.MANAGEMENT, RoleCategory.CUSTOM)
        and inv.property_id is not None
    ):
        prop = db.get(Property, inv.property_id)
        if prop is not None:
            db.add(PropertyManager(property_id=prop.id, user_id=user.id))
    elif role_obj.category == RoleCategory.TENANT:
        prop = db.get(Property, inv.property_id) if inv.property_id else None
        inviter = db.get(User, inv.invited_by_id)
        owner_id = (
            prop.owner_id
            if prop is not None
            else (
                _resolve_tenant_owner_id(db, inviter, None)
                if inviter is not None
                else inv.invited_by_id
            )
        )
        _ensure_tenant_profile_for_user(
            db,
            owner_id=owner_id,
            email=user.email,
            full_name=user.full_name,
            phone=user.phone,
            tenant_id=inv.tenant_id,
        )

    inv.accepted_at = datetime.now(UTC)
    inv.accepted_user_id = user.id
    db.commit()
    db.refresh(user)

    token = issue_token(user)
    logger.info("Invitation accepted by %s (role=%s)", user.email, inv.role_name)
    return user, token
