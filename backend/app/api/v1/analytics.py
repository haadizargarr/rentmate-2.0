"""Analytics API endpoints for RentMate."""

from __future__ import annotations

import uuid
from datetime import date

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import require_permission
from app.models.user import User
from app.schemas.analytics import (
    AnalyticsFinancialOut,
    AnalyticsMaintenanceOut,
    AnalyticsOccupancyOut,
    AnalyticsOverviewOut,
    AnalyticsPropertiesOut,
    AnalyticsTrendsOut,
)
from app.services import analytics_service

router = APIRouter(prefix="/analytics", tags=["Analytics & Reporting"])

_AUTH_ROLES = require_permission("analytics.view")


@router.get(
    "/overview",
    response_model=AnalyticsOverviewOut,
    summary="Get portfolio overview metrics",
)
def get_overview(
    start_date: date | None = Query(None, description="Start date (YYYY-MM-DD)"),
    end_date: date | None = Query(None, description="End date (YYYY-MM-DD)"),
    property_id: uuid.UUID | None = Query(None, description="Property UUID filter"),
    db: Session = Depends(get_db),
    current_user: User = Depends(_AUTH_ROLES),
) -> AnalyticsOverviewOut:
    """Calculate and return high-level portfolio overview metrics."""
    return analytics_service.get_analytics_overview(
        db,
        current_user,
        start_date=start_date,
        end_date=end_date,
        property_id=property_id,
    )


@router.get(
    "/financial",
    response_model=AnalyticsFinancialOut,
    summary="Get financial analytics",
)
def get_financial(
    start_date: date | None = Query(None, description="Start date (YYYY-MM-DD)"),
    end_date: date | None = Query(None, description="End date (YYYY-MM-DD)"),
    property_id: uuid.UUID | None = Query(None, description="Property UUID filter"),
    db: Session = Depends(get_db),
    current_user: User = Depends(_AUTH_ROLES),
) -> AnalyticsFinancialOut:
    """Calculate and return detailed rental income, payments, outstanding & trends."""
    return analytics_service.get_analytics_financial(
        db,
        current_user,
        start_date=start_date,
        end_date=end_date,
        property_id=property_id,
    )


@router.get(
    "/occupancy",
    response_model=AnalyticsOccupancyOut,
    summary="Get occupancy analytics",
)
def get_occupancy(
    start_date: date | None = Query(None, description="Start date (YYYY-MM-DD)"),
    end_date: date | None = Query(None, description="End date (YYYY-MM-DD)"),
    property_id: uuid.UUID | None = Query(None, description="Property UUID filter"),
    db: Session = Depends(get_db),
    current_user: User = Depends(_AUTH_ROLES),
) -> AnalyticsOccupancyOut:
    """Calculate and return rentable inventory capacity, occupancy rates & tenancies."""
    return analytics_service.get_analytics_occupancy(
        db,
        current_user,
        start_date=start_date,
        end_date=end_date,
        property_id=property_id,
    )


@router.get(
    "/maintenance",
    response_model=AnalyticsMaintenanceOut,
    summary="Get maintenance analytics",
)
def get_maintenance(
    start_date: date | None = Query(None, description="Start date (YYYY-MM-DD)"),
    end_date: date | None = Query(None, description="End date (YYYY-MM-DD)"),
    property_id: uuid.UUID | None = Query(None, description="Property UUID filter"),
    db: Session = Depends(get_db),
    current_user: User = Depends(_AUTH_ROLES),
) -> AnalyticsMaintenanceOut:
    """Calculate maintenance ticket counts, statuses, priorities & resolution time."""
    return analytics_service.get_analytics_maintenance(
        db,
        current_user,
        start_date=start_date,
        end_date=end_date,
        property_id=property_id,
    )


@router.get(
    "/properties",
    response_model=AnalyticsPropertiesOut,
    summary="Get property comparison table",
)
def get_properties(
    start_date: date | None = Query(None, description="Start date (YYYY-MM-DD)"),
    end_date: date | None = Query(None, description="End date (YYYY-MM-DD)"),
    property_id: uuid.UUID | None = Query(None, description="Property UUID filter"),
    db: Session = Depends(get_db),
    current_user: User = Depends(_AUTH_ROLES),
) -> AnalyticsPropertiesOut:
    """Return unified property comparison table for all authorized properties."""
    return analytics_service.get_analytics_properties(
        db,
        current_user,
        start_date=start_date,
        end_date=end_date,
        property_id=property_id,
    )


@router.get("/trends", response_model=AnalyticsTrendsOut, summary="Get historical financial trends")
def get_trends(
    start_date: date | None = Query(None, description="Start date (YYYY-MM-DD)"),
    end_date: date | None = Query(None, description="End date (YYYY-MM-DD)"),
    property_id: uuid.UUID | None = Query(None, description="Property UUID filter"),
    db: Session = Depends(get_db),
    current_user: User = Depends(_AUTH_ROLES),
) -> AnalyticsTrendsOut:
    """Return historical monthly financial trend breakdown."""
    return analytics_service.get_analytics_trends(
        db,
        current_user,
        start_date=start_date,
        end_date=end_date,
        property_id=property_id,
    )


@router.get("/export", summary="Export properties analytics to CSV")
def export_csv(
    start_date: date | None = Query(None, description="Start date (YYYY-MM-DD)"),
    end_date: date | None = Query(None, description="End date (YYYY-MM-DD)"),
    property_id: uuid.UUID | None = Query(None, description="Property UUID filter"),
    db: Session = Depends(get_db),
    current_user: User = Depends(_AUTH_ROLES),
) -> Response:
    """Export authorized property comparison data to CSV."""
    csv_data = analytics_service.export_analytics_properties_csv(
        db,
        current_user,
        start_date=start_date,
        end_date=end_date,
        property_id=property_id,
    )
    filename = f"rentmate_analytics_{date.today().isoformat()}.csv"
    return Response(
        content=csv_data,
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-cache",
        },
    )
