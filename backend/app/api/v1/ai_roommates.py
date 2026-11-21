"""AI Roommate Compatibility Assistant API router.

Exposes endpoints for:
- Managing tenant living preferences (view, update)
- Explicit consent management (grant, withdraw)
- AI-driven compatibility assessment between consenting roommates
- Candidate discovery for consenting roommates
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, get_db
from app.models.user import User
from app.schemas.ai import (
    CompatibilityCompareRequest,
    CompatibilityResult,
    ConsentUpdateRequest,
    ConsentUpdateResponse,
    RoommateCandidate,
    RoommatePreferenceResponse,
    RoommatePreferenceUpdate,
)
from app.services import ai_compatibility

router = APIRouter(prefix="/ai/roommates", tags=["AI Roommate Compatibility Assistant"])


@router.get("/preferences/me", response_model=RoommatePreferenceResponse)
def get_my_preferences(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RoommatePreferenceResponse:
    """Retrieve the authenticated tenant's voluntarily provided living preferences."""
    pref = ai_compatibility.get_or_create_preferences(db, current_user)
    return RoommatePreferenceResponse.model_validate(pref)


@router.put("/preferences/me", response_model=RoommatePreferenceResponse)
def update_my_preferences(
    payload: RoommatePreferenceUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RoommatePreferenceResponse:
    """Create or update living preferences for the authenticated tenant."""
    pref = ai_compatibility.update_preferences(db, current_user, payload)
    return RoommatePreferenceResponse.model_validate(pref)


@router.post("/compatibility/consent", response_model=ConsentUpdateResponse)
def update_consent(
    payload: ConsentUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ConsentUpdateResponse:
    """Explicitly grant or withdraw consent for roommate compatibility comparisons."""
    pref = ai_compatibility.set_consent(db, current_user, payload.consent)
    msg = (
        "Consent successfully granted. Your living preferences can now be compared "
        "with consenting potential roommates."
        if pref.consent_given
        else "Consent successfully withdrawn. Your preferences will not be included in "
        "compatibility comparisons."
    )
    return ConsentUpdateResponse(consent_given=pref.consent_given, message=msg)


@router.get("/candidates", response_model=list[RoommateCandidate])
def list_roommate_candidates(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[RoommateCandidate]:
    """List potential roommates who have consented or are in a shared household."""
    return ai_compatibility.list_candidates(db, current_user)


@router.post(
    "/compatibility/compare",
    response_model=CompatibilityResult,
    status_code=status.HTTP_200_OK,
)
async def compare_roommate_compatibility(
    payload: CompatibilityCompareRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> CompatibilityResult:
    """Compare living preferences between current user and another consenting tenant."""
    return await ai_compatibility.compare_compatibility(
        db, current_user, payload.other_user_id
    )

