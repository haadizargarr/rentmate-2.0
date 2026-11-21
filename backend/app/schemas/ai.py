"""Pydantic schemas for AI Assistant integrations.

Includes schemas for:
- Rental Listing Assistant (Phase 12 Part 1)
- Roommate Compatibility Assistant & Preferences (Phase 12 Part 2)
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, field_validator

# ---------------------------------------------------------------------------
# Listing Assistant Schemas
# ---------------------------------------------------------------------------


class ListingInput(BaseModel):
    property_id: str | None = Field(
        None, description="Optional UUID of the property to base the listing on"
    )
    property_type: str | None = Field(None, description="e.g. Apartment, House, Studio")
    location: str | None = Field(None, description="City, neighborhood or address")
    monthly_rent: Decimal | None = Field(None, ge=0, description="Monthly rent amount")
    bedrooms: int | None = Field(None, ge=0, description="Number of bedrooms")
    bathrooms: float | None = Field(None, ge=0, description="Number of bathrooms")
    furnishing_status: str | None = Field(None, description="Furnished, Unfurnished, Semi")
    amenities: list[str] = Field(default_factory=list, description="List of amenities")
    custom_title: str | None = None
    custom_description: str | None = None
    additional_details: str | None = None


class ListingOutput(BaseModel):
    title: str
    description: str
    summary: str
    selling_points: list[str] = Field(default_factory=list)
    variations: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Roommate Preferences & Consent Schemas
# ---------------------------------------------------------------------------


class RoommatePreferenceUpdate(BaseModel):
    # Living habits
    cleanliness: str | None = Field(None, max_length=200, description="Cleanliness expectations")
    sleep_schedule: str | None = Field(
        None, max_length=200, description="Sleeping and waking schedules"
    )
    noise_tolerance: str | None = Field(None, max_length=200, description="Noise tolerance level")
    social_activity: str | None = Field(
        None, max_length=200, description="Social activity preferences"
    )
    guests_expectation: str | None = Field(
        None, max_length=200, description="Guest frequency and expectations"
    )

    # Accommodation preferences
    smoking_preference: str | None = Field(
        None, max_length=200, description="Smoking preferences"
    )
    pet_preference: str | None = Field(None, max_length=200, description="Pet preferences")
    shared_space: str | None = Field(
        None, max_length=200, description="Shared versus private spaces"
    )
    furnishing_expectation: str | None = Field(
        None, max_length=200, description="Furnishing preferences"
    )
    living_arrangements: str | None = Field(
        None, max_length=200, description="Preferred living arrangements"
    )

    # Financial preferences
    budget: Decimal | None = Field(
        None, ge=0, description="Monthly accommodation budget"
    )
    expense_expectations: str | None = Field(
        None, max_length=200, description="Shared expense expectations"
    )
    rent_payment_expectations: str | None = Field(
        None, max_length=200, description="Rent payment expectations"
    )

    # Explicit consent flag
    consent_given: bool | None = Field(
        None, description="Voluntary consent to participate in compatibility comparisons"
    )


class RoommatePreferenceResponse(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID

    # Living habits
    cleanliness: str | None = None
    sleep_schedule: str | None = None
    noise_tolerance: str | None = None
    social_activity: str | None = None
    guests_expectation: str | None = None

    # Accommodation preferences
    smoking_preference: str | None = None
    pet_preference: str | None = None
    shared_space: str | None = None
    furnishing_expectation: str | None = None
    living_arrangements: str | None = None

    # Financial preferences
    budget: Decimal | None = None
    expense_expectations: str | None = None
    rent_payment_expectations: str | None = None

    # Consent
    consent_given: bool = False

    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ConsentUpdateRequest(BaseModel):
    consent: bool = Field(
        ...,
        description=(
            "True to explicitly grant consent for compatibility comparisons, "
            "False to withdraw"
        ),
    )


class ConsentUpdateResponse(BaseModel):
    consent_given: bool
    message: str


# ---------------------------------------------------------------------------
# Roommate Compatibility Comparison Schemas
# ---------------------------------------------------------------------------


class CompatibilityCompareRequest(BaseModel):
    other_user_id: uuid.UUID = Field(
        ..., description="UUID of the potential roommate user to compare with"
    )


class CompatibilityResult(BaseModel):
    overall_summary: str = Field(
        ..., description="Overall narrative summary of roommate compatibility"
    )
    compatible_preferences: list[str] = Field(
        default_factory=list, description="Areas where living preferences closely align"
    )
    potential_conflicts: list[str] = Field(
        default_factory=list, description="Potential lifestyle conflicts or friction areas"
    )
    differences_to_discuss: list[str] = Field(
        default_factory=list,
        description="Differences that may require proactive discussion and alignment",
    )
    recommendations: list[str] = Field(
        default_factory=list,
        description="Practical recommendations and living agreements for smooth cohabitation",
    )
    compatibility_estimate: int | None = Field(
        None,
        ge=0,
        le=100,
        description=(
            "Illustrative score estimate (0-100), NOT a scientific or psychological measurement"
        ),
    )
    disclaimer: str = Field(
        default=(
            "This compatibility assessment is an illustrative AI estimate based solely on "
            "voluntarily provided living preferences. It is not a scientific measurement or "
            "guarantee of cohabitation success."
        ),
        description="Ethical disclaimer",
    )
    user_a_id: uuid.UUID
    user_b_id: uuid.UUID
    compared_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class RoommateCandidate(BaseModel):
    user_id: uuid.UUID
    full_name: str
    email: str
    has_preferences: bool
    consent_given: bool
    household_name: str | None = None


# ---------------------------------------------------------------------------
# AI Rental & Expense Assistant Schemas (Phase 12 Part 3)
# ---------------------------------------------------------------------------


class FinanceQuestionRequest(BaseModel):
    question: str = Field(
        ...,
        min_length=1,
        max_length=1000,
        description=(
            "Natural language question about rental charges, payments, deposits, "
            "or shared expenses"
        ),
    )

    @field_validator("question")
    @classmethod
    def validate_question_non_empty(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("Question cannot be empty or whitespace only.")
        return s


class FinancialFigures(BaseModel):
    total_rent_charged: Decimal = Field(
        default=Decimal("0.00"), description="Total rent amount billed to active/past tenancies"
    )
    total_rent_paid: Decimal = Field(
        default=Decimal("0.00"), description="Total rent paid towards rent charges"
    )
    total_rent_outstanding: Decimal = Field(
        default=Decimal("0.00"), description="Total unpaid rent currently due or upcoming"
    )
    total_rent_overdue: Decimal = Field(
        default=Decimal("0.00"), description="Total unpaid rent past due date"
    )
    next_payment_amount: Decimal | None = Field(
        default=None, description="Amount of the next upcoming rent charge"
    )
    next_payment_due_date: str | None = Field(
        default=None, description="Due date of the next upcoming rent charge"
    )
    security_deposit_agreed: Decimal = Field(
        default=Decimal("0.00"), description="Agreed security deposit amount across tenancies"
    )
    security_deposit_held: Decimal = Field(
        default=Decimal("0.00"), description="Current security deposit held (distinct from rent)"
    )
    total_expenses_paid_by_user: Decimal = Field(
        default=Decimal("0.00"),
        description="Total amount paid upfront by user for shared household expenses",
    )
    total_expense_share_owed_by_user: Decimal = Field(
        default=Decimal("0.00"),
        description="Total split obligation assigned to user across shared expenses",
    )
    net_household_balance: Decimal = Field(
        default=Decimal("0.00"),
        description=(
            "Net household balance: positive means owed to user, "
            "negative means user owes roommates"
        ),
    )
    settlements_completed_amount: Decimal = Field(
        default=Decimal("0.00"), description="Total completed debt settlements involving user"
    )
    settlements_pending_amount: Decimal = Field(
        default=Decimal("0.00"), description="Total pending debt settlements involving user"
    )


class CategoryBreakdown(BaseModel):
    category: str
    total_amount: Decimal
    count: int


class FinanceQuestionResponse(BaseModel):
    question: str = Field(..., description="User's submitted natural language question")
    explanation: str = Field(
        ...,
        description=(
            "Conversational explanation grounded strictly in authorized database records"
        ),
    )
    financial_figures: FinancialFigures = Field(
        ..., description="Authoritative calculated financial figures using decimal-safe arithmetic"
    )
    category_breakdowns: list[CategoryBreakdown] = Field(
        default_factory=list, description="Spending breakdowns grouped by category"
    )
    record_categories_used: list[str] = Field(
        default_factory=list, description="List of financial record domains analyzed"
    )
    limitations_or_missing_info: str | None = Field(
        default=None, description="Explanations of missing records or boundary conditions"
    )
    disclaimer: str = Field(
        default=(
            "This assistant provides informational explanations based strictly on existing "
            "RentMate platform records. It is not a financial adviser, bank, or professional "
            "accounting service."
        ),
        description="Informational disclaimer",
    )
    answered_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


# ---------------------------------------------------------------------------
# AI Rental Support Assistant Schemas (Phase 12 Part 4)
# ---------------------------------------------------------------------------


class SupportQuestionRequest(BaseModel):
    """User prompt to the AI Rental Support Assistant."""

    question: str = Field(
        ...,
        min_length=1,
        max_length=1000,
        description=(
            "Natural language question about using RentMate, navigation, workflows, "
            "features, or troubleshooting."
        ),
    )

    @field_validator("question")
    @classmethod
    def validate_question_non_empty(cls, v: str) -> str:
        s = v.strip()
        if not s:
            raise ValueError("Question cannot be empty or whitespace only.")
        return s


class SupportQuestionResponse(BaseModel):
    """Structured response from the AI Rental Support Assistant."""

    question: str = Field(..., description="User's submitted support question")
    answer: str = Field(
        ...,
        description="Comprehensive, polite explanation grounded in verified RentMate capabilities",
    )
    relevant_feature: str | None = Field(
        default=None,
        description="Primary RentMate module or feature relating to the question",
    )
    suggested_steps: list[str] = Field(
        default_factory=list,
        description="Step-by-step instructions when explaining a workflow",
    )
    related_features: list[str] = Field(
        default_factory=list,
        description="Related RentMate modules or tools",
    )
    clarification_needed: str | None = Field(
        default=None,
        description="Clarification request if question was ambiguous or missing context",
    )
    limitations: str | None = Field(
        default=None,
        description="Role-based permissions or functional boundaries relevant to user",
    )
    user_role: str = Field(
        ...,
        description="Verified primary role of the authenticated user",
    )
    disclaimer: str = Field(
        default=(
            "This support assistant provides informational product guidance based on RentMate "
            "platform features and permissions. It does not perform administrative changes or "
            "execute actions on your behalf."
        ),
        description="Informational disclaimer",
    )
    answered_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


# ---------------------------------------------------------------------------
# Backward compatibility placeholders
# ---------------------------------------------------------------------------


class CompatibilityInput(BaseModel):
    roommate_a_id: str
    roommate_b_id: str


class CompatibilityOutput(BaseModel):
    assessment: str
    compatible_preferences: list[str]
    potential_conflicts: list[str]
    recommendations: list[str]


class FinancialQueryInput(BaseModel):
    user_id: str
    query: str = Field(..., description="Natural language question about financial data")


class FinancialQueryOutput(BaseModel):
    answer: str
    data_snapshot: dict | None = None


class SupportQueryInput(BaseModel):
    query: str = Field(..., description="User's question about RentMate usage")


class SupportQueryOutput(BaseModel):
    answer: str
