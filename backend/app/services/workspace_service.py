"""Workspace service: multi-tenant workspace management, memberships and support sessions."""

from __future__ import annotations

import re
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    Property,
    SupportSession,
    Tenancy,
    User,
    Workspace,
    WorkspaceMembership,
)
from app.schemas.workspace import (
    PlatformStatsOut,
    SupportSessionCreate,
    WorkspaceCreate,
    WorkspaceOut,
)
from app.services.access import is_admin
from app.services.errors import DomainError, NotFoundError


def _slugify(text: str) -> str:
    s = re.sub(r"[^\w\s-]", "", text).strip().lower()
    return re.sub(r"[-\s]+", "-", s)


def get_or_create_default_workspace(db: Session, user: User) -> Workspace:
    """Return user's first active workspace, or create one if none exists."""
    membership = db.scalar(
        select(WorkspaceMembership)
        .where(
            WorkspaceMembership.user_id == user.id,
            WorkspaceMembership.is_active == True,  # noqa: E712
        )
        .order_by(WorkspaceMembership.created_at.asc())
    )
    if membership:
        ws = db.get(Workspace, membership.workspace_id)
        if ws and ws.is_active:
            return ws

    # If user is owner or tenant without a workspace, create default
    base_slug = _slugify(user.full_name or "workspace") or "workspace"
    slug = f"{base_slug}-{user.id.hex[:6]}"
    counter = 1
    while db.scalar(select(Workspace).where(Workspace.slug == slug)):
        slug = f"{base_slug}-{user.id.hex[:4]}-{counter}"
        counter += 1

    ws_name = (
        f"{user.full_name}'s Portfolio"
        if user.has_role("property_owner")
        else f"{user.full_name}'s Living"
    )
    workspace = Workspace(
        name=ws_name,
        slug=slug,
        owner_id=user.id,
        is_active=True,
    )
    db.add(workspace)
    db.flush()

    role_name = "property_owner" if user.has_role("property_owner") else "tenant"
    if user.has_role("property_manager"):
        role_name = "property_manager"
    elif user.has_role("roommate"):
        role_name = "roommate"

    membership = WorkspaceMembership(
        workspace_id=workspace.id,
        user_id=user.id,
        role_name=role_name,
        is_active=True,
    )
    db.add(membership)
    db.commit()
    db.refresh(workspace)
    return workspace


def get_user_workspace_role(db: Session, user: User, workspace_id: uuid.UUID) -> str:
    membership = db.scalar(
        select(WorkspaceMembership).where(
            WorkspaceMembership.user_id == user.id,
            WorkspaceMembership.workspace_id == workspace_id,
            WorkspaceMembership.is_active == True,  # noqa: E712
        )
    )
    if membership:
        return membership.role_name
    if user.has_role("admin"):
        return "superadmin"
    return "guest"


def resolve_workspace(
    db: Session,
    user: User,
    requested_workspace_id: uuid.UUID | str | None = None,
) -> tuple[Workspace, str, bool]:
    """Resolve active workspace for a request.

    Returns:
        (Workspace, active_role_name, is_support_session)
    """
    if requested_workspace_id:
        if isinstance(requested_workspace_id, str):
            try:
                target_id = uuid.UUID(requested_workspace_id)
            except ValueError as exc:
                raise DomainError(f"Invalid workspace ID format: {requested_workspace_id}") from exc
        else:
            target_id = requested_workspace_id

        # 1. Check direct membership
        membership = db.scalar(
            select(WorkspaceMembership).where(
                WorkspaceMembership.workspace_id == target_id,
                WorkspaceMembership.user_id == user.id,
                WorkspaceMembership.is_active == True,  # noqa: E712
            )
        )
        if membership:
            ws = db.get(Workspace, target_id)
            if not ws or not ws.is_active:
                raise DomainError("Requested workspace is inactive")
            return ws, membership.role_name, False

        # 2. Check Platform Super Admin Support Session
        if user.has_role("admin"):
            now = datetime.now(UTC)
            session = db.scalar(
                select(SupportSession).where(
                    SupportSession.workspace_id == target_id,
                    SupportSession.admin_user_id == user.id,
                    SupportSession.is_active == True,  # noqa: E712
                    SupportSession.expires_at > now,
                )
            )
            if session:
                ws = db.get(Workspace, target_id)
                if not ws or not ws.is_active:
                    raise DomainError("Target workspace is inactive")
                return ws, "support_session", True

            # Disallow silent bypass: superadmin without an explicit session
            # cannot view customer tenant data
            raise DomainError(
                "Platform Super Admin support session required. Initiate a support session "
                "with explicit reason to access this customer workspace."
            )

        raise DomainError("Access to requested workspace is denied")

    # If no header provided: auto-select user's default active workspace
    ws = get_or_create_default_workspace(db, user)
    role = get_user_workspace_role(db, user, ws.id)
    return ws, role, False


def get_user_workspaces(db: Session, user: User) -> list[WorkspaceOut]:
    """Return all workspaces where user holds active membership."""
    memberships = list(
        db.scalars(
            select(WorkspaceMembership)
            .where(
                WorkspaceMembership.user_id == user.id,
                WorkspaceMembership.is_active == True,  # noqa: E712
            )
            .order_by(WorkspaceMembership.created_at.asc())
        ).all()
    )

    out: list[WorkspaceOut] = []
    for m in memberships:
        ws = db.get(Workspace, m.workspace_id)
        if not ws or not ws.is_active:
            continue
        p_count = db.scalar(
            select(func.count()).select_from(Property).where(Property.workspace_id == ws.id)
        ) or 0
        m_count = db.scalar(
            select(func.count())
            .select_from(WorkspaceMembership)
            .where(
                WorkspaceMembership.workspace_id == ws.id,
                WorkspaceMembership.is_active == True,  # noqa: E712
            )
        ) or 0
        out.append(
            WorkspaceOut(
                id=ws.id,
                name=ws.name,
                slug=ws.slug,
                owner_id=ws.owner_id,
                is_active=ws.is_active,
                created_at=ws.created_at,
                updated_at=ws.updated_at,
                role_name=m.role_name,
                property_count=p_count,
                member_count=m_count,
            )
        )
    return out


def create_workspace(db: Session, user: User, data: WorkspaceCreate) -> Workspace:
    """Create a new workspace owned by user."""
    base_slug = _slugify(data.slug or data.name) or "workspace"
    slug = base_slug
    counter = 1
    while db.scalar(select(Workspace).where(Workspace.slug == slug)):
        slug = f"{base_slug}-{counter}"
        counter += 1

    workspace = Workspace(
        name=data.name.strip(),
        slug=slug,
        owner_id=user.id,
        is_active=True,
    )
    db.add(workspace)
    db.flush()

    membership = WorkspaceMembership(
        workspace_id=workspace.id,
        user_id=user.id,
        role_name="property_owner",
        is_active=True,
    )
    db.add(membership)
    db.commit()
    db.refresh(workspace)
    return workspace


# --- Super Admin Support Sessions ---

def create_support_session(
    db: Session,
    admin_user: User,
    data: SupportSessionCreate,
) -> SupportSession:
    """Create a temporary, audited support session for a customer workspace."""
    if not is_admin(admin_user):
        raise DomainError("Only Platform Super Admins can initiate support sessions")

    ws = db.get(Workspace, data.workspace_id)
    if not ws:
        raise NotFoundError(f"Workspace with ID {data.workspace_id} not found")

    # Expire any previous active sessions for this admin and workspace
    now = datetime.now(UTC)
    old_sessions = db.scalars(
        select(SupportSession).where(
            SupportSession.admin_user_id == admin_user.id,
            SupportSession.workspace_id == data.workspace_id,
            SupportSession.is_active == True,  # noqa: E712
        )
    ).all()
    for s in old_sessions:
        s.is_active = False

    expires_at = now + timedelta(minutes=data.duration_minutes)
    session = SupportSession(
        admin_user_id=admin_user.id,
        workspace_id=data.workspace_id,
        reason=data.reason.strip(),
        is_read_only=data.is_read_only,
        is_active=True,
        started_at=now,
        expires_at=expires_at,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def end_support_session(db: Session, admin_user: User, session_id: uuid.UUID) -> None:
    session = db.get(SupportSession, session_id)
    if not session or session.admin_user_id != admin_user.id:
        raise NotFoundError(f"Support session with ID {session_id} not found")
    session.is_active = False
    db.commit()


def list_active_support_sessions(db: Session, admin_user: User) -> list[SupportSession]:
    if not is_admin(admin_user):
        return []
    now = datetime.now(UTC)
    return list(
        db.scalars(
            select(SupportSession)
            .where(
                SupportSession.admin_user_id == admin_user.id,
                SupportSession.is_active == True,  # noqa: E712
                SupportSession.expires_at > now,
            )
            .order_by(SupportSession.started_at.desc())
        ).all()
    )


def get_platform_stats(db: Session, admin_user: User) -> PlatformStatsOut:
    if not is_admin(admin_user):
        raise DomainError("Access denied")
    total_ws = db.scalar(select(func.count()).select_from(Workspace)) or 0
    active_ws = db.scalar(
        select(func.count()).select_from(Workspace).where(Workspace.is_active == True)  # noqa: E712
    ) or 0
    total_users = db.scalar(select(func.count()).select_from(User)) or 0
    total_prop = db.scalar(select(func.count()).select_from(Property)) or 0
    total_ten = db.scalar(select(func.count()).select_from(Tenancy)) or 0
    now = datetime.now(UTC)
    active_sup = db.scalar(
        select(func.count())
        .select_from(SupportSession)
        .where(SupportSession.is_active == True, SupportSession.expires_at > now)  # noqa: E712
    ) or 0

    return PlatformStatsOut(
        total_workspaces=total_ws,
        active_workspaces=active_ws,
        total_users=total_users,
        total_properties=total_prop,
        total_tenancies=total_ten,
        active_support_sessions=active_sup,
    )
