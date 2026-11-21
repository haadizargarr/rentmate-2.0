"""User management and account invitation API endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_user
from app.models import User
from app.schemas.user_management import (
    AssignPropertiesRequest,
    ManagedUserCreate,
    ManagedUserListResponse,
    ManagedUserOut,
    ManagedUserUpdate,
    UserInvitationCreate,
    UserInvitationCreateResponse,
    UserInvitationOut,
)
from app.services import user_service

router = APIRouter(prefix="/users", tags=["User Management"])


@router.get(
    "",
    response_model=ManagedUserListResponse,
    summary="List managed users",
)
def list_users(
    search: str | None = Query(default=None),
    role: str | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=25, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ManagedUserListResponse:
    items, total = user_service.list_users(
        db,
        current_user,
        search=search,
        role=role,
        is_active=is_active,
        page=page,
        limit=limit,
    )
    return ManagedUserListResponse(data=items, total=total, page=page, limit=limit)


@router.post(
    "",
    response_model=ManagedUserOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new manager or tenant user account",
)
def create_user(
    data: ManagedUserCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ManagedUserOut:
    return user_service.create_managed_user(db, current_user, data)


@router.get(
    "/invitations",
    response_model=list[UserInvitationOut],
    summary="List user invitations created by the current staff account",
)
def list_invitations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[UserInvitationOut]:
    return user_service.list_invitations(db, current_user)


@router.post(
    "/invitations",
    response_model=UserInvitationCreateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a single-use account setup invitation link",
)
def create_invitation(
    data: UserInvitationCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserInvitationCreateResponse:
    inv, raw_token, invite_url = user_service.create_invitation(db, current_user, data)
    return UserInvitationCreateResponse(
        invitation=inv,
        invite_token=raw_token,
        invite_url=invite_url,
        message=(
            "Invitation created successfully. "
            "Share the invite link or token securely with the user."
        ),
    )


@router.delete(
    "/invitations/{invitation_id}",
    response_model=UserInvitationOut,
    summary="Revoke an active invitation",
)
def revoke_invitation(
    invitation_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserInvitationOut:
    return user_service.revoke_invitation(db, current_user, invitation_id)


@router.get(
    "/{user_id}",
    response_model=ManagedUserOut,
    summary="Get a single managed user",
)
def get_user(
    user_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ManagedUserOut:
    return user_service.get_managed_user(db, current_user, user_id)


@router.patch(
    "/{user_id}",
    response_model=ManagedUserOut,
    summary="Update a managed user's profile, status, or role (Owner/Admin only)",
)
def update_user(
    user_id: uuid.UUID,
    data: ManagedUserUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ManagedUserOut:
    return user_service.update_managed_user(db, current_user, user_id, data)


@router.put(
    "/{user_id}/properties",
    response_model=ManagedUserOut,
    summary="Assign properties to a Property Manager (Owner/Admin only)",
)
def assign_properties(
    user_id: uuid.UUID,
    data: AssignPropertiesRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ManagedUserOut:
    return user_service.assign_manager_properties(db, current_user, user_id, data.property_ids)
