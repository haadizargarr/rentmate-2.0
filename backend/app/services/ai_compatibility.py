"""AI Roommate Compatibility Service.

Handles tenant roommate preference storage, consent verification, and privacy-preserving
AI compatibility comparisons between consenting tenants.
"""

from __future__ import annotations

import json
import logging
import uuid
from decimal import Decimal
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.household import Household, HouseholdMembership
from app.models.roommate_preference import RoommatePreference
from app.models.tenant import Tenant
from app.models.user import User
from app.schemas.ai import (
    CompatibilityResult,
    RoommateCandidate,
    RoommatePreferenceUpdate,
)
from app.services.ai_listing import _get_provider
from app.services.ai_provider import AIProviderError

logger = logging.getLogger(__name__)

PREFERENCE_FIELD_LABELS: dict[str, str] = {
    "cleanliness": "Cleanliness Expectations",
    "sleep_schedule": "Sleeping and Waking Schedule",
    "noise_tolerance": "Noise Tolerance",
    "social_activity": "Social Activity Preferences",
    "guests_expectation": "Guests & Visitor Expectations",
    "smoking_preference": "Smoking Preferences",
    "pet_preference": "Pet Preferences",
    "shared_space": "Shared vs. Private Spaces",
    "furnishing_expectation": "Furnishing Preferences",
    "living_arrangements": "Living Arrangements",
    "budget": "Monthly Accommodation Budget",
    "expense_expectations": "Shared Expense Expectations",
    "rent_payment_expectations": "Rent Payment Expectations",
}


def get_or_create_preferences(db: Session, user: User) -> RoommatePreference:
    """Retrieve existing roommate preferences or create a default record."""
    pref = db.query(RoommatePreference).filter(RoommatePreference.user_id == user.id).first()
    if pref is None:
        pref = RoommatePreference(user_id=user.id, consent_given=False)
        db.add(pref)
        db.commit()
        db.refresh(pref)
    return pref


def update_preferences(
    db: Session, user: User, payload: RoommatePreferenceUpdate
) -> RoommatePreference:
    """Update roommate preferences for the authenticated user."""
    pref = get_or_create_preferences(db, user)

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        if hasattr(pref, field):
            setattr(pref, field, value)

    db.add(pref)
    db.commit()
    db.refresh(pref)
    return pref


def set_consent(db: Session, user: User, consent: bool) -> RoommatePreference:
    """Explicitly grant or withdraw consent for roommate compatibility comparisons."""
    pref = get_or_create_preferences(db, user)
    pref.consent_given = consent
    db.add(pref)
    db.commit()
    db.refresh(pref)
    return pref


def list_candidates(db: Session, current_user: User) -> list[RoommateCandidate]:
    """List potential roommate candidates who have granted consent or are in shared household."""
    # Find households the current user belongs to via Tenant email
    my_tenant = db.query(Tenant).filter(Tenant.email == current_user.email).first()
    my_household_ids: set[uuid.UUID] = set()
    household_names_by_id: dict[uuid.UUID, str] = {}

    if my_tenant:
        my_memberships = (
            db.query(HouseholdMembership)
            .filter(HouseholdMembership.tenant_id == my_tenant.id)
            .all()
        )
        my_household_ids = {m.household_id for m in my_memberships}
        if my_household_ids:
            households = (
                db.query(Household).filter(Household.id.in_(my_household_ids)).all()
            )
            household_names_by_id = {h.id: h.name for h in households}

    # Query all users who have explicit consent OR share a household
    # Filter out current user and inactive users
    candidates_query = (
        db.query(User, RoommatePreference)
        .outerjoin(RoommatePreference, RoommatePreference.user_id == User.id)
        .filter(User.id != current_user.id, User.is_active.is_(True))
    )

    candidates: list[RoommateCandidate] = []
    seen_user_ids: set[uuid.UUID] = set()

    for user, pref in candidates_query.all():
        if user.id in seen_user_ids:
            continue

        consent_given = bool(pref and pref.consent_given)

        # Check if they share a household with current user
        shared_hh_name: str | None = None
        if my_household_ids:
            other_tenant = db.query(Tenant).filter(Tenant.email == user.email).first()
            if other_tenant:
                user_mem = (
                    db.query(HouseholdMembership)
                    .filter(
                        HouseholdMembership.tenant_id == other_tenant.id,
                        HouseholdMembership.household_id.in_(my_household_ids),
                    )
                    .first()
                )
                if user_mem:
                    shared_hh_name = household_names_by_id.get(user_mem.household_id)

        # Only list if they have granted consent OR share a household
        if consent_given or shared_hh_name:
            seen_user_ids.add(user.id)
            has_prefs = False
            if pref:
                has_prefs = any(
                    getattr(pref, f) is not None
                    for f in PREFERENCE_FIELD_LABELS
                )

            candidates.append(
                RoommateCandidate(
                    user_id=user.id,
                    full_name=user.full_name,
                    email=user.email,
                    has_preferences=has_prefs,
                    consent_given=consent_given,
                    household_name=shared_hh_name,
                )
            )

    return candidates


def _extract_clean_preferences(pref: RoommatePreference | None) -> dict[str, Any]:
    """Extract and sanitize only voluntarily provided preference fields.

    Strictly excludes sensitive identifiers (user_id, passwords, tokens, full name, etc.).
    """
    if pref is None:
        return {}

    clean: dict[str, Any] = {}
    for field_name, label in PREFERENCE_FIELD_LABELS.items():
        val = getattr(pref, field_name, None)
        if val is not None and val != "":
            if isinstance(val, Decimal):
                clean[label] = f"${val:,.2f}"
            else:
                clean[label] = str(val)
    return clean


async def compare_compatibility(
    db: Session, current_user: User, other_user_id: uuid.UUID
) -> CompatibilityResult:
    """Compare living preferences between current_user and other_user_id using AI."""
    # 1. Prevent comparing with self
    if current_user.id == other_user_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot perform roommate compatibility comparison with yourself.",
        )

    # 2. Check current user consent and preferences
    pref_a = (
        db.query(RoommatePreference)
        .filter(RoommatePreference.user_id == current_user.id)
        .first()
    )
    if not pref_a or not pref_a.consent_given:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "You must grant explicit consent before participating in roommate "
                "compatibility comparisons."
            ),
        )

    # 3. Check other user existence and consent
    other_user = db.get(User, other_user_id)
    if not other_user or not other_user.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="The selected roommate user was not found or is inactive.",
        )

    pref_b = (
        db.query(RoommatePreference)
        .filter(RoommatePreference.user_id == other_user_id)
        .first()
    )
    if not pref_b or not pref_b.consent_given:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "The selected roommate has not granted explicit consent for compatibility "
                "comparisons."
            ),
        )

    # 4. Check AI provider configuration
    try:
        provider = _get_provider()
    except AIProviderError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    # 5. Extract strictly sanitized preferences (no sensitive or unrelated data)
    data_a = _extract_clean_preferences(pref_a)
    data_b = _extract_clean_preferences(pref_b)

    # Build prompt
    system_prompt = (
        "You are an objective, thoughtful Roommate Compatibility Advisor for RentMate.\n"
        "Your role is to analyze and compare two prospective roommates' voluntarily provided "
        "living preferences to help them determine lifestyle compatibility.\n\n"
        "STRICT ETHICAL & PRIVACY RULES:\n"
        "1. Base your evaluation SOLELY on the supplied preferences below. Do NOT fabricate, "
        "assume, or invent unstated preferences.\n"
        "2. Do NOT make any assumptions or comments based on race, ethnicity, religion, health "
        "conditions, disability, sexual orientation, or political beliefs.\n"
        "3. Provide realistic, respectful, and constructive feedback.\n"
        "4. Output MUST be valid JSON adhering exactly to this format:\n"
        "{\n"
        '  "overall_summary": "1-2 paragraphs summarizing the compatibility dynamics",\n'
        '  "compatible_preferences": ["Point where preferences align", ...],\n'
        '  "potential_conflicts": ["Point of contrast that could lead to friction", ...],\n'
        '  "differences_to_discuss": ["Difference that roommates should align on", ...],\n'
        '  "recommendations": ["Actionable living guideline or rule", ...],\n'
        '  "compatibility_estimate": 80\n'
        "}\n"
        "Note: 'compatibility_estimate' must be an integer between 0 and 100 representing an "
        "illustrative alignment percentage, NOT a scientific measurement."
    )

    user_prompt = (
        "Please analyze roommate compatibility for the following two profiles:\n\n"
        f"--- Profile A ---\n{json.dumps(data_a, indent=2)}\n\n"
        f"--- Profile B ---\n{json.dumps(data_b, indent=2)}\n\n"
        "Generate the compatibility assessment JSON."
    )

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    try:
        raw_response = await provider.chat(messages)
    except AIProviderError as exc:
        logger.error("AI provider error during compatibility analysis: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"AI service error: {exc}",
        ) from exc
    except Exception as exc:
        logger.error("Unexpected error during AI compatibility chat: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"AI provider request failed: {exc}",
        ) from exc

    # Parse and validate response
    try:
        # Strip potential markdown code fences ```json ... ```
        clean_json = raw_response.strip()
        if clean_json.startswith("```"):
            lines = clean_json.split("\n")
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].startswith("```"):
                lines = lines[:-1]
            clean_json = "\n".join(lines).strip()

        parsed = json.loads(clean_json)
    except json.JSONDecodeError as exc:
        logger.error("Failed to parse AI JSON response: %s (Raw: %s)", exc, raw_response)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="AI service returned an invalid JSON response.",
        ) from exc

    overall_summary = str(parsed.get("overall_summary", "Compatibility analysis completed."))
    compatible_preferences = [str(x) for x in parsed.get("compatible_preferences", [])]
    potential_conflicts = [str(x) for x in parsed.get("potential_conflicts", [])]
    differences_to_discuss = [str(x) for x in parsed.get("differences_to_discuss", [])]
    recommendations = [str(x) for x in parsed.get("recommendations", [])]

    raw_estimate = parsed.get("compatibility_estimate")
    compatibility_estimate: int | None = None
    if isinstance(raw_estimate, (int, float)):
        compatibility_estimate = max(0, min(100, int(raw_estimate)))

    return CompatibilityResult(
        overall_summary=overall_summary,
        compatible_preferences=compatible_preferences,
        potential_conflicts=potential_conflicts,
        differences_to_discuss=differences_to_discuss,
        recommendations=recommendations,
        compatibility_estimate=compatibility_estimate,
        disclaimer=(
            "This compatibility assessment is an illustrative AI estimate based solely on "
            "voluntarily provided living preferences. It is not a scientific measurement or "
            "guarantee of cohabitation success."
        ),
        user_a_id=current_user.id,
        user_b_id=other_user_id,
    )
