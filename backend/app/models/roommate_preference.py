"""Roommate preference model.

Stores explicit living preferences for a user that can be compared with another user's
preferences via the AI compatibility assistant.
"""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel

if TYPE_CHECKING:
    from app.models.user import User


class RoommatePreference(BaseModel):
    __tablename__ = "roommate_preferences"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )

    # Living habits
    cleanliness: Mapped[str | None] = mapped_column(String(200), nullable=True)
    sleep_schedule: Mapped[str | None] = mapped_column(String(200), nullable=True)
    noise_tolerance: Mapped[str | None] = mapped_column(String(200), nullable=True)
    social_activity: Mapped[str | None] = mapped_column(String(200), nullable=True)
    guests_expectation: Mapped[str | None] = mapped_column(String(200), nullable=True)

    # Accommodation preferences
    smoking_preference: Mapped[str | None] = mapped_column(String(200), nullable=True)
    pet_preference: Mapped[str | None] = mapped_column(String(200), nullable=True)
    shared_space: Mapped[str | None] = mapped_column(String(200), nullable=True)
    furnishing_expectation: Mapped[str | None] = mapped_column(String(200), nullable=True)
    living_arrangements: Mapped[str | None] = mapped_column(String(200), nullable=True)

    # Financial preferences
    budget: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    expense_expectations: Mapped[str | None] = mapped_column(String(200), nullable=True)
    rent_payment_expectations: Mapped[str | None] = mapped_column(String(200), nullable=True)

    # Consent flag – user must give explicit consent before comparison
    consent_given: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Relationship back to user
    user: Mapped[User] = relationship(
        "User",
        back_populates="roommate_preference",
        lazy="selectin",
    )
