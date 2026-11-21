"""AI Rental & Expense Assistant API Router.

Provides conversational endpoints for users to query their rental finances,
outstanding charges, deposits, shared expenses, and debt settlements.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, get_db
from app.models.user import User
from app.schemas.ai import (
    FinanceQuestionRequest,
    FinanceQuestionResponse,
    FinancialFigures,
)
from app.services import ai_finance

router = APIRouter(prefix="/ai/finance", tags=["AI Rental & Expense Assistant"])


@router.post(
    "/ask",
    response_model=FinanceQuestionResponse,
    status_code=status.HTTP_200_OK,
)
async def ask_financial_question(
    payload: FinanceQuestionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> FinanceQuestionResponse:
    """Analyze the user's rental and household records and answer
    natural language financial questions.
    """
    return await ai_finance.answer_financial_question(
        db, current_user, payload.question
    )


@router.get(
    "/summary",
    response_model=FinancialFigures,
    status_code=status.HTTP_200_OK,
)
def get_financial_summary_quick(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> FinancialFigures:
    """Retrieve the authoritative calculated financial figures for the current user."""
    data = ai_finance.collect_user_financial_context(db, current_user)
    figures: FinancialFigures = data["figures"]
    return figures
