"""Households & Roommates API endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, get_db
from app.models.enums import HouseholdStatus
from app.models.user import User
from app.schemas.household import (
    HouseholdCreate,
    HouseholdDetailResponse,
    HouseholdListResponse,
    HouseholdMemberCreate,
    HouseholdMemberResponse,
    HouseholdMemberUpdate,
    HouseholdResponse,
    HouseholdUpdate,
)
from app.services import household_service

router = APIRouter(prefix="/households", tags=["Households & Roommates"])


@router.post("", response_model=HouseholdResponse, status_code=status.HTTP_201_CREATED)
def create_household(
    payload: HouseholdCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HouseholdResponse:
    """Create a new household anchored to a property location."""
    return household_service.create_household(db, current_user, payload)


@router.get("", response_model=HouseholdListResponse)
def list_households(
    property_id: uuid.UUID | None = Query(None),
    status: HouseholdStatus | None = Query(None),
    search: str | None = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HouseholdListResponse:
    """List households with property, status, search, and pagination filters."""
    return household_service.list_households(
        db,
        current_user,
        property_id=property_id,
        status=status,
        search=search,
        page=page,
        limit=limit,
    )


@router.get("/my", response_model=HouseholdDetailResponse | None)
def get_my_household(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HouseholdDetailResponse | None:
    """Get active household details for the currently logged in tenant user."""
    return household_service.get_my_household(db, current_user)


@router.get("/{household_id}", response_model=HouseholdDetailResponse)
def get_household_detail(
    household_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HouseholdDetailResponse:
    """Get detailed information for a single household including its members."""
    return household_service.get_household_detail(db, current_user, household_id)


@router.patch("/{household_id}", response_model=HouseholdResponse)
def update_household(
    household_id: uuid.UUID,
    payload: HouseholdUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HouseholdResponse:
    """Update household name, description, or location anchors."""
    return household_service.update_household(db, current_user, household_id, payload)


@router.post("/{household_id}/archive", response_model=HouseholdResponse)
def archive_household(
    household_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HouseholdResponse:
    """Archive a household and safely end all active member memberships."""
    return household_service.archive_household(db, current_user, household_id)


@router.get("/{household_id}/members", response_model=list[HouseholdMemberResponse])
def list_household_members(
    household_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[HouseholdMemberResponse]:
    """List all members of a household."""
    detail = household_service.get_household_detail(db, current_user, household_id)
    return detail.members


@router.post(
    "/{household_id}/members",
    response_model=HouseholdMemberResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_household_member(
    household_id: uuid.UUID,
    payload: HouseholdMemberCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HouseholdMemberResponse:
    """Add a tenant to a household."""
    return household_service.add_household_member(
        db, current_user, household_id, payload
    )


@router.get(
    "/{household_id}/members/{membership_id}",
    response_model=HouseholdMemberResponse,
)
def get_household_membership(
    household_id: uuid.UUID,
    membership_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HouseholdMemberResponse:
    """Get details of a specific household membership."""
    detail = household_service.get_household_detail(db, current_user, household_id)
    for m in detail.members:
        if m.id == membership_id:
            return m
    from app.services.errors import NotFoundError

    raise NotFoundError("Membership not found in this household.")


@router.patch(
    "/{household_id}/members/{membership_id}",
    response_model=HouseholdMemberResponse,
)
def update_household_membership(
    household_id: uuid.UUID,
    membership_id: uuid.UUID,
    payload: HouseholdMemberUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HouseholdMemberResponse:
    """Update household membership role or notes."""
    return household_service.update_household_membership(
        db, current_user, household_id, membership_id, payload
    )


@router.post(
    "/{household_id}/members/{membership_id}/end",
    response_model=HouseholdMemberResponse,
)
def end_household_membership(
    household_id: uuid.UUID,
    membership_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> HouseholdMemberResponse:
    """End an active household membership."""
    return household_service.end_household_membership(
        db, current_user, household_id, membership_id
    )
