"""AI Rental Support Assistant API Router.

Provides conversational support endpoints for users to ask questions about
RentMate platform features, workflows, navigation, and role-aware troubleshooting.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, get_db
from app.models.user import User
from app.schemas.ai import (
    SupportQuestionRequest,
    SupportQuestionResponse,
)
from app.services import ai_support

router = APIRouter(prefix="/ai/support", tags=["AI Rental Support Assistant"])


@router.post(
    "/ask",
    response_model=SupportQuestionResponse,
    status_code=status.HTTP_200_OK,
)
async def ask_support_question(
    payload: SupportQuestionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> SupportQuestionResponse:
    """Answer natural language product and troubleshooting questions grounded in RentMate."""
    return await ai_support.answer_support_question(
        db, current_user, payload.question
    )

