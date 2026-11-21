"""Workspace endpoints for multi-tenancy and workspace switching."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user, get_workspace_context
from app.models import User, Workspace
from app.schemas.workspace import (
    WorkspaceCreate,
    WorkspaceOut,
    WorkspaceSwitchRequest,
    WorkspaceSwitchResponse,
)
from app.services.errors import DomainError
from app.services.workspace_service import (
    create_workspace,
    get_user_workspaces,
    resolve_workspace,
)

router = APIRouter(prefix="/workspaces", tags=["workspaces"])


@router.get("/my-workspaces", response_model=list[WorkspaceOut])
def list_my_workspaces(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[WorkspaceOut]:
    """List all workspaces the authenticated user belongs to."""
    return get_user_workspaces(db, user)


@router.get("/active", response_model=WorkspaceOut)
def get_active_workspace(
    context: tuple[Workspace, str, bool] = Depends(get_workspace_context),
) -> WorkspaceOut:
    """Return the currently resolved workspace for this session/header."""
    ws, role, _ = context
    return WorkspaceOut(
        id=ws.id,
        name=ws.name,
        slug=ws.slug,
        owner_id=ws.owner_id,
        is_active=ws.is_active,
        created_at=ws.created_at,
        updated_at=ws.updated_at,
        role_name=role,
    )


@router.post("", response_model=WorkspaceOut, status_code=status.HTTP_201_CREATED)
def create_new_workspace(
    payload: WorkspaceCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WorkspaceOut:
    """Create a new workspace owned by the current user."""
    try:
        ws = create_workspace(db, user, payload)
        return WorkspaceOut(
            id=ws.id,
            name=ws.name,
            slug=ws.slug,
            owner_id=ws.owner_id,
            is_active=ws.is_active,
            created_at=ws.created_at,
            updated_at=ws.updated_at,
            role_name="property_owner",
            property_count=0,
            member_count=1,
        )
    except DomainError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


@router.post("/switch", response_model=WorkspaceSwitchResponse)
def switch_active_workspace(
    payload: WorkspaceSwitchRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WorkspaceSwitchResponse:
    """Validate switching to a target workspace."""
    try:
        ws, role, _ = resolve_workspace(db, user, payload.workspace_id)
        ws_out = WorkspaceOut(
            id=ws.id,
            name=ws.name,
            slug=ws.slug,
            owner_id=ws.owner_id,
            is_active=ws.is_active,
            created_at=ws.created_at,
            updated_at=ws.updated_at,
            role_name=role,
        )
        return WorkspaceSwitchResponse(
            workspace=ws_out,
            active_role=role,
            message=f"Switched to workspace '{ws.name}'",
        )
    except DomainError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
