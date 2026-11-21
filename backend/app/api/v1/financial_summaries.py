"""Financial Summaries API endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, get_db
from app.models.user import User
from app.schemas.finance import FinancialSummaryOut
from app.services import finance_service

router = APIRouter(prefix="/finance", tags=["Financial Summaries"])


@router.get("/summary", response_model=FinancialSummaryOut)
def get_financial_summary(
    property_id: uuid.UUID | None = Query(None),
    tenancy_id: uuid.UUID | None = Query(None),
    tenant_id: uuid.UUID | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> FinancialSummaryOut:
    """Get aggregated financial summary metrics."""
    return finance_service.get_financial_summary(
        db,
        current_user,
        property_id=property_id,
        tenancy_id=tenancy_id,
        tenant_id=tenant_id,
    )
