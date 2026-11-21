"""Platform Super Admin endpoints for SaaS operations and controlled support sessions."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user, require_roles
from app.models import Property, User, Workspace, WorkspaceMembership
from app.schemas.workspace import (
    PlatformStatsOut,
    SupportSessionCreate,
    SupportSessionOut,
    WorkspaceOut,
)
from app.services.errors import DomainError, NotFoundError
from app.services.workspace_service import (
    create_support_session,
    end_support_session,
    get_platform_stats,
    list_active_support_sessions,
)

router = APIRouter(
    prefix="/superadmin",
    tags=["superadmin"],
    dependencies=[Depends(require_roles("admin"))],
)


@router.get("/stats", response_model=PlatformStatsOut)
def platform_stats(
    admin_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PlatformStatsOut:
    """Platform-wide aggregate metrics for the Platform Super Admin Console."""
    return get_platform_stats(db, admin_user)


@router.get("/workspaces", response_model=list[WorkspaceOut])
def list_all_customer_workspaces(
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=50, ge=1, le=200),
    search: str | None = None,
    admin_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[WorkspaceOut]:
    """List all customer workspaces with owner, properties count, and members count."""
    query = select(Workspace).order_by(Workspace.created_at.desc())
    if search:
        query = query.where(Workspace.name.ilike(f"%{search.strip()}%"))

    workspaces = list(db.scalars(query.offset((page - 1) * limit).limit(limit)).all())
    out: list[WorkspaceOut] = []
    for ws in workspaces:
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
                role_name="superadmin",
                property_count=p_count,
                member_count=m_count,
            )
        )
    return out


@router.post(
    "/support-sessions",
    response_model=SupportSessionOut,
    status_code=status.HTTP_201_CREATED,
)
def start_support_session(
    payload: SupportSessionCreate,
    admin_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SupportSessionOut:
    """Initiate a controlled, audited, read-only-default customer workspace support session."""
    try:
        session = create_support_session(db, admin_user, payload)
        ws = db.get(Workspace, session.workspace_id)
        return SupportSessionOut(
            id=session.id,
            admin_user_id=session.admin_user_id,
            workspace_id=session.workspace_id,
            workspace_name=ws.name if ws else "Workspace",
            reason=session.reason,
            is_read_only=session.is_read_only,
            is_active=session.is_active,
            started_at=session.started_at,
            expires_at=session.expires_at,
        )
    except (DomainError, NotFoundError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


@router.get("/support-sessions", response_model=list[SupportSessionOut])
def list_support_sessions(
    admin_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[SupportSessionOut]:
    """List currently active support sessions for this Super Admin."""
    sessions = list_active_support_sessions(db, admin_user)
    out: list[SupportSessionOut] = []
    for s in sessions:
        ws = db.get(Workspace, s.workspace_id)
        out.append(
            SupportSessionOut(
                id=s.id,
                admin_user_id=s.admin_user_id,
                workspace_id=s.workspace_id,
                workspace_name=ws.name if ws else "Workspace",
                reason=s.reason,
                is_read_only=s.is_read_only,
                is_active=s.is_active,
                started_at=s.started_at,
                expires_at=s.expires_at,
            )
        )
    return out


@router.delete("/support-sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def terminate_support_session(
    session_id: uuid.UUID,
    admin_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Terminate an active support session."""
    try:
        end_support_session(db, admin_user, session_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
