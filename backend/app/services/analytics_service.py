"""Analytics and Reporting service layer.

Provides aggregate calculations for portfolio size, occupancy, financial collections,
maintenance requests, document compliance, and property comparisons.
Strictly enforces role-based authorization and IDOR protection.
"""

from __future__ import annotations

import csv
import io
import uuid
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.models import (
    Bed,
    Document,
    MaintenanceRequest,
    Payment,
    Property,
    PropertyManager,
    RentCharge,
    Room,
    Tenancy,
    Unit,
    User,
)
from app.models.enums import (
    DepositTransactionType,
    MaintenanceStatus,
    PaymentStatus,
    PropertyStatus,
    RentChargeStatus,
    RoleName,
    TenancyStatus,
)
from app.schemas.analytics import (
    AnalyticsFinancialOut,
    AnalyticsMaintenanceOut,
    AnalyticsOccupancyOut,
    AnalyticsOverviewOut,
    AnalyticsPropertiesOut,
    AnalyticsTrendsOut,
    FinancialMonthlyTrend,
    FinancialPropertyBreakdown,
    MaintenancePriorityCount,
    MaintenancePropertyBreakdown,
    MaintenanceStatusCount,
    OccupancyPropertyBreakdown,
    PropertyComparisonRow,
)
from app.services.access import is_admin, require_property_access

# -----------------------------------------------------------------------------
# Authorization & Scope Helpers
# -----------------------------------------------------------------------------


def get_authorized_property_ids(
    db: Session,
    user: User,
    requested_property_id: uuid.UUID | None = None,
) -> list[uuid.UUID]:
    """Resolve and validate the list of property UUIDs the user is allowed to view.

    - Admin: all properties (or the requested property if exists)
    - Property Owner / Manager: properties they own or are assigned to manage
    - Tenant / other: 403 Forbidden
    - Manipulating property_id: 404 (IDOR defence)
    """
    can_view = (
        is_admin(user)
        or user.has_role(RoleName.PROPERTY_OWNER)
        or user.has_role(RoleName.PROPERTY_MANAGER)
    )
    if not can_view:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenants and unauthorized users cannot access portfolio analytics.",
        )

    if requested_property_id is not None:
        require_property_access(requested_property_id, user, db)
        return [requested_property_id]

    if is_admin(user):
        props = db.scalars(
            select(Property.id).where(Property.status == PropertyStatus.ACTIVE)
        ).all()
        return list(props)

    # Owner or Manager portfolio
    owned_ids_subquery = select(Property.id).where(
        Property.owner_id == user.id,
        Property.status == PropertyStatus.ACTIVE,
    )
    managed_ids_subquery = select(PropertyManager.property_id).where(
        PropertyManager.user_id == user.id
    )

    combined_query = select(Property.id).where(
        Property.status == PropertyStatus.ACTIVE,
        or_(
            Property.id.in_(owned_ids_subquery),
            Property.id.in_(managed_ids_subquery),
        ),
    )
    return list(db.scalars(combined_query).all())


def validate_date_range(
    start_date: date | None,
    end_date: date | None,
) -> tuple[date, date]:
    """Validate and normalize reporting period date boundaries."""
    today = date.today()
    resolved_end = end_date or today
    resolved_start = start_date or date(resolved_end.year, resolved_end.month, 1)

    if resolved_start > resolved_end:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Reporting period start_date must not be after end_date.",
        )

    if (resolved_end - resolved_start).days > 365 * 5:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Reporting period date range cannot exceed 5 years.",
        )

    return resolved_start, resolved_end


# -----------------------------------------------------------------------------
# 1. Overview Analytics
# -----------------------------------------------------------------------------


def get_analytics_overview(
    db: Session,
    user: User,
    start_date: date | None = None,
    end_date: date | None = None,
    property_id: uuid.UUID | None = None,
) -> AnalyticsOverviewOut:
    """Calculate high-level overview metrics across the authorized portfolio."""
    prop_ids = get_authorized_property_ids(db, user, property_id)
    r_start, r_end = validate_date_range(start_date, end_date)
    today = date.today()

    if not prop_ids:
        return AnalyticsOverviewOut(
            total_properties=0,
            total_units=0,
            total_rooms=0,
            total_beds=0,
            total_capacity=0,
            occupied_capacity=0,
            vacant_capacity=0,
            occupancy_rate=0.0,
            active_tenancies=0,
            upcoming_endings_30d=0,
            rent_charged_period=Decimal("0.00"),
            rent_collected_period=Decimal("0.00"),
            outstanding_rent=Decimal("0.00"),
            overdue_rent=Decimal("0.00"),
            open_maintenance_requests=0,
            total_active_documents=0,
            documents_expiring_30d=0,
            documents_expired=0,
            reporting_period_start=r_start,
            reporting_period_end=r_end,
        )

    total_properties = len(prop_ids)
    total_units = (
        db.scalar(select(func.count(Unit.id)).where(Unit.property_id.in_(prop_ids))) or 0
    )
    total_rooms = (
        db.scalar(select(func.count(Room.id)).where(Room.property_id.in_(prop_ids))) or 0
    )
    total_beds = (
        db.scalar(select(func.count(Bed.id)).where(Bed.property_id.in_(prop_ids))) or 0
    )

    rooms = db.scalars(
        select(Room).where(Room.property_id.in_(prop_ids)).options(selectinload(Room.beds))
    ).all()
    total_capacity = sum(len(r.beds) if r.beds else r.capacity for r in rooms)

    active_tenancies = (
        db.scalar(
            select(func.count(Tenancy.id)).where(
                Tenancy.property_id.in_(prop_ids),
                Tenancy.status == TenancyStatus.ACTIVE,
            )
        )
        or 0
    )
    occupied_capacity = (
        min(active_tenancies, total_capacity) if total_capacity > 0 else active_tenancies
    )
    vacant_capacity = max(0, total_capacity - occupied_capacity)
    occupancy_rate = (
        round((occupied_capacity / total_capacity * 100), 1) if total_capacity > 0 else 0.0
    )

    upcoming_end_d = today + timedelta(days=30)
    upcoming_endings = (
        db.scalar(
            select(func.count(Tenancy.id)).where(
                Tenancy.property_id.in_(prop_ids),
                Tenancy.status == TenancyStatus.ACTIVE,
                Tenancy.end_date.is_not(None),
                Tenancy.end_date >= today,
                Tenancy.end_date <= upcoming_end_d,
            )
        )
        or 0
    )

    rent_charged = (
        db.scalar(
            select(func.coalesce(func.sum(RentCharge.amount), Decimal("0.00"))).where(
                RentCharge.property_id.in_(prop_ids),
                RentCharge.billing_period_start >= r_start,
                RentCharge.billing_period_start <= r_end,
                RentCharge.status != RentChargeStatus.CANCELLED,
            )
        )
        or Decimal("0.00")
    )

    rent_collected = (
        db.scalar(
            select(func.coalesce(func.sum(Payment.amount), Decimal("0.00")))
            .join(Tenancy, Payment.tenancy_id == Tenancy.id)
            .where(
                Tenancy.property_id.in_(prop_ids),
                Payment.payment_date >= r_start,
                Payment.payment_date <= r_end,
                Payment.status == PaymentStatus.COMPLETED,
            )
        )
        or Decimal("0.00")
    )

    unpaid_statuses = [
        RentChargeStatus.PENDING,
        RentChargeStatus.PARTIALLY_PAID,
        RentChargeStatus.OVERDUE,
    ]
    outstanding_expr = func.coalesce(
        func.sum(RentCharge.amount - RentCharge.paid_amount), Decimal("0.00")
    )
    outstanding_rent = (
        db.scalar(
            select(outstanding_expr).where(
                RentCharge.property_id.in_(prop_ids),
                RentCharge.status.in_(unpaid_statuses),
            )
        )
        or Decimal("0.00")
    )

    overdue_rent = (
        db.scalar(
            select(outstanding_expr).where(
                RentCharge.property_id.in_(prop_ids),
                RentCharge.due_date < today,
                RentCharge.amount > RentCharge.paid_amount,
                RentCharge.status != RentChargeStatus.CANCELLED,
            )
        )
        or Decimal("0.00")
    )

    open_statuses = [
        MaintenanceStatus.OPEN,
        MaintenanceStatus.ACKNOWLEDGED,
        MaintenanceStatus.IN_PROGRESS,
    ]
    open_maintenance = (
        db.scalar(
            select(func.count(MaintenanceRequest.id)).where(
                MaintenanceRequest.property_id.in_(prop_ids),
                MaintenanceRequest.status.in_(open_statuses),
            )
        )
        or 0
    )

    total_docs = (
        db.scalar(
            select(func.count(Document.id)).where(
                Document.property_id.in_(prop_ids),
                Document.archived_at.is_(None),
            )
        )
        or 0
    )

    docs_expiring_30d = (
        db.scalar(
            select(func.count(Document.id)).where(
                Document.property_id.in_(prop_ids),
                Document.archived_at.is_(None),
                Document.expiry_date.is_not(None),
                Document.expiry_date >= today,
                Document.expiry_date <= upcoming_end_d,
            )
        )
        or 0
    )

    docs_expired = (
        db.scalar(
            select(func.count(Document.id)).where(
                Document.property_id.in_(prop_ids),
                Document.archived_at.is_(None),
                Document.expiry_date.is_not(None),
                Document.expiry_date < today,
            )
        )
        or 0
    )

    return AnalyticsOverviewOut(
        total_properties=total_properties,
        total_units=total_units,
        total_rooms=total_rooms,
        total_beds=total_beds,
        total_capacity=total_capacity,
        occupied_capacity=occupied_capacity,
        vacant_capacity=vacant_capacity,
        occupancy_rate=occupancy_rate,
        active_tenancies=active_tenancies,
        upcoming_endings_30d=upcoming_endings,
        rent_charged_period=rent_charged,
        rent_collected_period=rent_collected,
        outstanding_rent=max(Decimal("0.00"), outstanding_rent),
        overdue_rent=max(Decimal("0.00"), overdue_rent),
        open_maintenance_requests=open_maintenance,
        total_active_documents=total_docs,
        documents_expiring_30d=docs_expiring_30d,
        documents_expired=docs_expired,
        reporting_period_start=r_start,
        reporting_period_end=r_end,
    )


# -----------------------------------------------------------------------------
# 2. Financial Analytics
# -----------------------------------------------------------------------------


def get_analytics_financial(
    db: Session,
    user: User,
    start_date: date | None = None,
    end_date: date | None = None,
    property_id: uuid.UUID | None = None,
) -> AnalyticsFinancialOut:
    """Calculate detailed financial collections, outstanding, deposits & trends."""
    prop_ids = get_authorized_property_ids(db, user, property_id)
    r_start, r_end = validate_date_range(start_date, end_date)
    today = date.today()

    if not prop_ids:
        return AnalyticsFinancialOut(
            rent_charged=Decimal("0.00"),
            payments_collected=Decimal("0.00"),
            outstanding_balance=Decimal("0.00"),
            overdue_balance=Decimal("0.00"),
            deposits_held=Decimal("0.00"),
            deposits_outstanding=Decimal("0.00"),
            deposits_collected_period=Decimal("0.00"),
            monthly_trends=[],
            property_breakdown=[],
            reporting_period_start=r_start,
            reporting_period_end=r_end,
        )

    rent_charged = (
        db.scalar(
            select(func.coalesce(func.sum(RentCharge.amount), Decimal("0.00"))).where(
                RentCharge.property_id.in_(prop_ids),
                RentCharge.billing_period_start >= r_start,
                RentCharge.billing_period_start <= r_end,
                RentCharge.status != RentChargeStatus.CANCELLED,
            )
        )
        or Decimal("0.00")
    )

    payments_collected = (
        db.scalar(
            select(func.coalesce(func.sum(Payment.amount), Decimal("0.00")))
            .join(Tenancy, Payment.tenancy_id == Tenancy.id)
            .where(
                Tenancy.property_id.in_(prop_ids),
                Payment.payment_date >= r_start,
                Payment.payment_date <= r_end,
                Payment.status == PaymentStatus.COMPLETED,
            )
        )
        or Decimal("0.00")
    )

    unpaid_statuses = [
        RentChargeStatus.PENDING,
        RentChargeStatus.PARTIALLY_PAID,
        RentChargeStatus.OVERDUE,
    ]
    outstanding_expr = func.coalesce(
        func.sum(RentCharge.amount - RentCharge.paid_amount), Decimal("0.00")
    )
    outstanding_balance = (
        db.scalar(
            select(outstanding_expr).where(
                RentCharge.property_id.in_(prop_ids),
                RentCharge.status.in_(unpaid_statuses),
            )
        )
        or Decimal("0.00")
    )

    overdue_balance = (
        db.scalar(
            select(outstanding_expr).where(
                RentCharge.property_id.in_(prop_ids),
                RentCharge.due_date < today,
                RentCharge.amount > RentCharge.paid_amount,
                RentCharge.status != RentChargeStatus.CANCELLED,
            )
        )
        or Decimal("0.00")
    )

    agreed_deposits = (
        db.scalar(
            select(func.coalesce(func.sum(Tenancy.security_deposit), Decimal("0.00"))).where(
                Tenancy.property_id.in_(prop_ids),
                Tenancy.status.in_([TenancyStatus.ACTIVE, TenancyStatus.UPCOMING]),
            )
        )
        or Decimal("0.00")
    )

    from app.models.finance import DepositTransaction

    deposit_payments = (
        db.scalar(
            select(func.coalesce(func.sum(DepositTransaction.amount), Decimal("0.00")))
            .join(Tenancy, DepositTransaction.tenancy_id == Tenancy.id)
            .where(
                Tenancy.property_id.in_(prop_ids),
                DepositTransaction.transaction_type == DepositTransactionType.PAYMENT,
            )
        )
        or Decimal("0.00")
    )

    deposit_refunds = (
        db.scalar(
            select(func.coalesce(func.sum(DepositTransaction.amount), Decimal("0.00")))
            .join(Tenancy, DepositTransaction.tenancy_id == Tenancy.id)
            .where(
                Tenancy.property_id.in_(prop_ids),
                DepositTransaction.transaction_type == DepositTransactionType.REFUND,
            )
        )
        or Decimal("0.00")
    )

    deposit_retentions = (
        db.scalar(
            select(func.coalesce(func.sum(DepositTransaction.amount), Decimal("0.00")))
            .join(Tenancy, DepositTransaction.tenancy_id == Tenancy.id)
            .where(
                Tenancy.property_id.in_(prop_ids),
                DepositTransaction.transaction_type == DepositTransactionType.RETENTION,
            )
        )
        or Decimal("0.00")
    )

    deposits_held = max(Decimal("0.00"), deposit_payments - deposit_refunds - deposit_retentions)
    deposits_outstanding = max(Decimal("0.00"), agreed_deposits - deposit_payments)

    deposits_collected_period = (
        db.scalar(
            select(func.coalesce(func.sum(DepositTransaction.amount), Decimal("0.00")))
            .join(Tenancy, DepositTransaction.tenancy_id == Tenancy.id)
            .where(
                Tenancy.property_id.in_(prop_ids),
                DepositTransaction.transaction_type == DepositTransactionType.PAYMENT,
                DepositTransaction.transaction_date >= r_start,
                DepositTransaction.transaction_date <= r_end,
            )
        )
        or Decimal("0.00")
    )

    # Monthly Trends Calculation
    trends_map: dict[str, dict[str, Decimal]] = {}
    curr_dt = date(r_start.year, r_start.month, 1)
    end_month_dt = date(r_end.year, r_end.month, 1)
    while curr_dt <= end_month_dt:
        key = f"{curr_dt.year:04d}-{curr_dt.month:02d}"
        trends_map[key] = {
            "charged": Decimal("0.00"),
            "collected": Decimal("0.00"),
            "outstanding": Decimal("0.00"),
        }
        if curr_dt.month == 12:
            curr_dt = date(curr_dt.year + 1, 1, 1)
        else:
            curr_dt = date(curr_dt.year, curr_dt.month + 1, 1)

    charges_in_period = db.scalars(
        select(RentCharge).where(
            RentCharge.property_id.in_(prop_ids),
            RentCharge.billing_period_start >= r_start,
            RentCharge.billing_period_start <= r_end,
            RentCharge.status != RentChargeStatus.CANCELLED,
        )
    ).all()
    for c in charges_in_period:
        k = f"{c.billing_period_start.year:04d}-{c.billing_period_start.month:02d}"
        if k in trends_map:
            trends_map[k]["charged"] += c.amount
            trends_map[k]["outstanding"] += c.outstanding_amount

    payments_in_period = db.scalars(
        select(Payment)
        .join(Tenancy, Payment.tenancy_id == Tenancy.id)
        .where(
            Tenancy.property_id.in_(prop_ids),
            Payment.payment_date >= r_start,
            Payment.payment_date <= r_end,
            Payment.status == PaymentStatus.COMPLETED,
        )
    ).all()
    for p in payments_in_period:
        k = f"{p.payment_date.year:04d}-{p.payment_date.month:02d}"
        if k in trends_map:
            trends_map[k]["collected"] += p.amount

    monthly_trends = [
        FinancialMonthlyTrend(
            month=k,
            rent_charged=v["charged"],
            rent_collected=v["collected"],
            outstanding=v["outstanding"],
        )
        for k, v in sorted(trends_map.items())
    ]

    properties = db.scalars(
        select(Property).where(Property.id.in_(prop_ids)).order_by(Property.name)
    ).all()

    prop_breakdown: list[FinancialPropertyBreakdown] = []
    for prop in properties:
        p_charged = (
            db.scalar(
                select(func.coalesce(func.sum(RentCharge.amount), Decimal("0.00"))).where(
                    RentCharge.property_id == prop.id,
                    RentCharge.billing_period_start >= r_start,
                    RentCharge.billing_period_start <= r_end,
                    RentCharge.status != RentChargeStatus.CANCELLED,
                )
            )
            or Decimal("0.00")
        )

        p_collected = (
            db.scalar(
                select(func.coalesce(func.sum(Payment.amount), Decimal("0.00")))
                .join(Tenancy, Payment.tenancy_id == Tenancy.id)
                .where(
                    Tenancy.property_id == prop.id,
                    Payment.payment_date >= r_start,
                    Payment.payment_date <= r_end,
                    Payment.status == PaymentStatus.COMPLETED,
                )
            )
            or Decimal("0.00")
        )

        p_outstanding = (
            db.scalar(
                select(outstanding_expr).where(
                    RentCharge.property_id == prop.id,
                    RentCharge.status.in_(unpaid_statuses),
                )
            )
            or Decimal("0.00")
        )

        p_overdue = (
            db.scalar(
                select(outstanding_expr).where(
                    RentCharge.property_id == prop.id,
                    RentCharge.due_date < today,
                    RentCharge.amount > RentCharge.paid_amount,
                    RentCharge.status != RentChargeStatus.CANCELLED,
                )
            )
            or Decimal("0.00")
        )

        prop_breakdown.append(
            FinancialPropertyBreakdown(
                property_id=prop.id,
                property_name=prop.name,
                currency=prop.currency,
                rent_charged=p_charged,
                rent_collected=p_collected,
                outstanding_amount=p_outstanding,
                overdue_amount=p_overdue,
            )
        )

    return AnalyticsFinancialOut(
        rent_charged=rent_charged,
        payments_collected=payments_collected,
        outstanding_balance=max(Decimal("0.00"), outstanding_balance),
        overdue_balance=max(Decimal("0.00"), overdue_balance),
        deposits_held=deposits_held,
        deposits_outstanding=deposits_outstanding,
        deposits_collected_period=deposits_collected_period,
        monthly_trends=monthly_trends,
        property_breakdown=prop_breakdown,
        reporting_period_start=r_start,
        reporting_period_end=r_end,
    )


# -----------------------------------------------------------------------------
# 3. Occupancy Analytics
# -----------------------------------------------------------------------------


def get_analytics_occupancy(
    db: Session,
    user: User,
    start_date: date | None = None,
    end_date: date | None = None,
    property_id: uuid.UUID | None = None,
) -> AnalyticsOccupancyOut:
    """Calculate occupancy capacity, rates, and tenancy activity."""
    prop_ids = get_authorized_property_ids(db, user, property_id)
    r_start, r_end = validate_date_range(start_date, end_date)
    today = date.today()

    if not prop_ids:
        return AnalyticsOccupancyOut(
            total_capacity=0,
            occupied_capacity=0,
            vacant_capacity=0,
            occupancy_rate=0.0,
            active_tenancies=0,
            upcoming_endings_30d=0,
            new_tenancies_in_period=0,
            ended_tenancies_in_period=0,
            property_breakdown=[],
        )

    properties = db.scalars(
        select(Property).where(Property.id.in_(prop_ids)).order_by(Property.name)
    ).all()

    total_cap_sum = 0
    active_tenancies_sum = 0
    prop_breakdown: list[OccupancyPropertyBreakdown] = []

    for prop in properties:
        p_rooms = db.scalars(
            select(Room).where(Room.property_id == prop.id).options(selectinload(Room.beds))
        ).all()
        p_room_count = len(p_rooms)
        p_bed_count = sum(len(r.beds) for r in p_rooms)
        p_capacity = sum(len(r.beds) if r.beds else r.capacity for r in p_rooms)

        p_active = (
            db.scalar(
                select(func.count(Tenancy.id)).where(
                    Tenancy.property_id == prop.id,
                    Tenancy.status == TenancyStatus.ACTIVE,
                )
            )
            or 0
        )

        p_occupied = min(p_active, p_capacity) if p_capacity > 0 else p_active
        p_vacant = max(0, p_capacity - p_occupied)
        p_rate = round((p_occupied / p_capacity * 100), 1) if p_capacity > 0 else 0.0

        total_cap_sum += p_capacity
        active_tenancies_sum += p_active

        prop_breakdown.append(
            OccupancyPropertyBreakdown(
                property_id=prop.id,
                property_name=prop.name,
                total_rooms=p_room_count,
                total_beds=p_bed_count,
                total_capacity=p_capacity,
                occupied_capacity=p_occupied,
                vacant_capacity=p_vacant,
                occupancy_rate=p_rate,
                active_tenancies=p_active,
            )
        )

    occupied_cap_sum = (
        min(active_tenancies_sum, total_cap_sum) if total_cap_sum > 0 else active_tenancies_sum
    )
    vacant_cap_sum = max(0, total_cap_sum - occupied_cap_sum)
    overall_rate = (
        round((occupied_cap_sum / total_cap_sum * 100), 1) if total_cap_sum > 0 else 0.0
    )

    upcoming_end_d = today + timedelta(days=30)
    upcoming_endings = (
        db.scalar(
            select(func.count(Tenancy.id)).where(
                Tenancy.property_id.in_(prop_ids),
                Tenancy.status == TenancyStatus.ACTIVE,
                Tenancy.end_date.is_not(None),
                Tenancy.end_date >= today,
                Tenancy.end_date <= upcoming_end_d,
            )
        )
        or 0
    )

    new_tenancies = (
        db.scalar(
            select(func.count(Tenancy.id)).where(
                Tenancy.property_id.in_(prop_ids),
                Tenancy.start_date >= r_start,
                Tenancy.start_date <= r_end,
            )
        )
        or 0
    )

    ended_tenancies = (
        db.scalar(
            select(func.count(Tenancy.id)).where(
                Tenancy.property_id.in_(prop_ids),
                Tenancy.end_date.is_not(None),
                Tenancy.end_date >= r_start,
                Tenancy.end_date <= r_end,
                Tenancy.status == TenancyStatus.ENDED,
            )
        )
        or 0
    )

    return AnalyticsOccupancyOut(
        total_capacity=total_cap_sum,
        occupied_capacity=occupied_cap_sum,
        vacant_capacity=vacant_cap_sum,
        occupancy_rate=overall_rate,
        active_tenancies=active_tenancies_sum,
        upcoming_endings_30d=upcoming_endings,
        new_tenancies_in_period=new_tenancies,
        ended_tenancies_in_period=ended_tenancies,
        property_breakdown=prop_breakdown,
    )


# -----------------------------------------------------------------------------
# 4. Maintenance Analytics
# -----------------------------------------------------------------------------


def get_analytics_maintenance(
    db: Session,
    user: User,
    start_date: date | None = None,
    end_date: date | None = None,
    property_id: uuid.UUID | None = None,
) -> AnalyticsMaintenanceOut:
    """Calculate maintenance ticket workload, status distributions, and resolution times."""
    prop_ids = get_authorized_property_ids(db, user, property_id)
    r_start, r_end = validate_date_range(start_date, end_date)

    if not prop_ids:
        return AnalyticsMaintenanceOut(
            total_requests_in_period=0,
            open_requests=0,
            resolved_requests_in_period=0,
            avg_resolution_hours=None,
            by_status=[],
            by_priority=[],
            property_breakdown=[],
        )

    start_dt = datetime.combine(r_start, time.min, tzinfo=UTC)
    end_dt = datetime.combine(r_end, time.max, tzinfo=UTC)

    total_created = (
        db.scalar(
            select(func.count(MaintenanceRequest.id)).where(
                MaintenanceRequest.property_id.in_(prop_ids),
                MaintenanceRequest.reported_at >= start_dt,
                MaintenanceRequest.reported_at <= end_dt,
            )
        )
        or 0
    )

    open_statuses = [
        MaintenanceStatus.OPEN,
        MaintenanceStatus.ACKNOWLEDGED,
        MaintenanceStatus.IN_PROGRESS,
    ]
    open_requests = (
        db.scalar(
            select(func.count(MaintenanceRequest.id)).where(
                MaintenanceRequest.property_id.in_(prop_ids),
                MaintenanceRequest.status.in_(open_statuses),
            )
        )
        or 0
    )

    resolved_in_period = (
        db.scalar(
            select(func.count(MaintenanceRequest.id)).where(
                MaintenanceRequest.property_id.in_(prop_ids),
                MaintenanceRequest.resolved_at.is_not(None),
                MaintenanceRequest.resolved_at >= start_dt,
                MaintenanceRequest.resolved_at <= end_dt,
            )
        )
        or 0
    )

    resolved_reqs = db.scalars(
        select(MaintenanceRequest).where(
            MaintenanceRequest.property_id.in_(prop_ids),
            MaintenanceRequest.resolved_at.is_not(None),
            MaintenanceRequest.resolved_at >= start_dt,
            MaintenanceRequest.resolved_at <= end_dt,
        )
    ).all()

    avg_resolution_hours: float | None = None
    if resolved_reqs:
        valid_diffs = [
            (r.resolved_at - r.reported_at).total_seconds()
            for r in resolved_reqs
            if r.resolved_at and r.reported_at and r.resolved_at >= r.reported_at
        ]
        if valid_diffs:
            avg_resolution_hours = round(sum(valid_diffs) / (len(valid_diffs) * 3600), 1)

    status_counts_rows = db.execute(
        select(MaintenanceRequest.status, func.count(MaintenanceRequest.id))
        .where(MaintenanceRequest.property_id.in_(prop_ids))
        .group_by(MaintenanceRequest.status)
    ).all()
    by_status = [
        MaintenanceStatusCount(
            status=str(row[0].value if hasattr(row[0], "value") else row[0]),
            count=row[1],
        )
        for row in status_counts_rows
    ]

    priority_counts_rows = db.execute(
        select(MaintenanceRequest.priority, func.count(MaintenanceRequest.id))
        .where(MaintenanceRequest.property_id.in_(prop_ids))
        .group_by(MaintenanceRequest.priority)
    ).all()
    by_priority = [
        MaintenancePriorityCount(
            priority=str(row[0].value if hasattr(row[0], "value") else row[0]),
            count=row[1],
        )
        for row in priority_counts_rows
    ]

    properties = db.scalars(
        select(Property).where(Property.id.in_(prop_ids)).order_by(Property.name)
    ).all()
    prop_breakdown: list[MaintenancePropertyBreakdown] = []

    for prop in properties:
        p_total = (
            db.scalar(
                select(func.count(MaintenanceRequest.id)).where(
                    MaintenanceRequest.property_id == prop.id,
                    MaintenanceRequest.reported_at >= start_dt,
                    MaintenanceRequest.reported_at <= end_dt,
                )
            )
            or 0
        )

        p_open = (
            db.scalar(
                select(func.count(MaintenanceRequest.id)).where(
                    MaintenanceRequest.property_id == prop.id,
                    MaintenanceRequest.status.in_(open_statuses),
                )
            )
            or 0
        )

        p_resolved = (
            db.scalar(
                select(func.count(MaintenanceRequest.id)).where(
                    MaintenanceRequest.property_id == prop.id,
                    MaintenanceRequest.resolved_at.is_not(None),
                    MaintenanceRequest.resolved_at >= start_dt,
                    MaintenanceRequest.resolved_at <= end_dt,
                )
            )
            or 0
        )

        prop_breakdown.append(
            MaintenancePropertyBreakdown(
                property_id=prop.id,
                property_name=prop.name,
                total_requests=p_total,
                open_requests=p_open,
                resolved_requests=p_resolved,
            )
        )

    return AnalyticsMaintenanceOut(
        total_requests_in_period=total_created,
        open_requests=open_requests,
        resolved_requests_in_period=resolved_in_period,
        avg_resolution_hours=avg_resolution_hours,
        by_status=by_status,
        by_priority=by_priority,
        property_breakdown=prop_breakdown,
    )


# -----------------------------------------------------------------------------
# 5. Property Comparison Table
# -----------------------------------------------------------------------------


def get_analytics_properties(
    db: Session,
    user: User,
    start_date: date | None = None,
    end_date: date | None = None,
    property_id: uuid.UUID | None = None,
) -> AnalyticsPropertiesOut:
    """Return unified property comparison table for all authorized properties."""
    prop_ids = get_authorized_property_ids(db, user, property_id)
    r_start, r_end = validate_date_range(start_date, end_date)

    if not prop_ids:
        return AnalyticsPropertiesOut(
            rows=[],
            total_properties=0,
            reporting_period_start=r_start,
            reporting_period_end=r_end,
        )

    properties = db.scalars(
        select(Property).where(Property.id.in_(prop_ids)).order_by(Property.name)
    ).all()

    unpaid_statuses = [
        RentChargeStatus.PENDING,
        RentChargeStatus.PARTIALLY_PAID,
        RentChargeStatus.OVERDUE,
    ]
    open_statuses = [
        MaintenanceStatus.OPEN,
        MaintenanceStatus.ACKNOWLEDGED,
        MaintenanceStatus.IN_PROGRESS,
    ]
    outstanding_expr = func.coalesce(
        func.sum(RentCharge.amount - RentCharge.paid_amount), Decimal("0.00")
    )

    rows: list[PropertyComparisonRow] = []
    for prop in properties:
        p_units = db.scalar(select(func.count(Unit.id)).where(Unit.property_id == prop.id)) or 0
        p_rooms = db.scalars(
            select(Room).where(Room.property_id == prop.id).options(selectinload(Room.beds))
        ).all()
        p_capacity = sum(len(r.beds) if r.beds else r.capacity for r in p_rooms)

        p_active = (
            db.scalar(
                select(func.count(Tenancy.id)).where(
                    Tenancy.property_id == prop.id,
                    Tenancy.status == TenancyStatus.ACTIVE,
                )
            )
            or 0
        )
        p_occupied = min(p_active, p_capacity) if p_capacity > 0 else p_active
        p_rate = round((p_occupied / p_capacity * 100), 1) if p_capacity > 0 else 0.0

        p_charged = (
            db.scalar(
                select(func.coalesce(func.sum(RentCharge.amount), Decimal("0.00"))).where(
                    RentCharge.property_id == prop.id,
                    RentCharge.billing_period_start >= r_start,
                    RentCharge.billing_period_start <= r_end,
                    RentCharge.status != RentChargeStatus.CANCELLED,
                )
            )
            or Decimal("0.00")
        )

        p_collected = (
            db.scalar(
                select(func.coalesce(func.sum(Payment.amount), Decimal("0.00")))
                .join(Tenancy, Payment.tenancy_id == Tenancy.id)
                .where(
                    Tenancy.property_id == prop.id,
                    Payment.payment_date >= r_start,
                    Payment.payment_date <= r_end,
                    Payment.status == PaymentStatus.COMPLETED,
                )
            )
            or Decimal("0.00")
        )

        p_outstanding = (
            db.scalar(
                select(outstanding_expr).where(
                    RentCharge.property_id == prop.id,
                    RentCharge.status.in_(unpaid_statuses),
                )
            )
            or Decimal("0.00")
        )

        p_open_maint = (
            db.scalar(
                select(func.count(MaintenanceRequest.id)).where(
                    MaintenanceRequest.property_id == prop.id,
                    MaintenanceRequest.status.in_(open_statuses),
                )
            )
            or 0
        )

        p_docs = (
            db.scalar(
                select(func.count(Document.id)).where(
                    Document.property_id == prop.id,
                    Document.archived_at.is_(None),
                )
            )
            or 0
        )

        ptype_str = (
            prop.property_type.value
            if hasattr(prop.property_type, "value")
            else str(prop.property_type)
        )
        rows.append(
            PropertyComparisonRow(
                property_id=prop.id,
                property_name=prop.name,
                property_type=ptype_str,
                currency=prop.currency,
                total_units=p_units,
                total_rooms=len(p_rooms),
                total_capacity=p_capacity,
                occupied_capacity=p_occupied,
                occupancy_rate=p_rate,
                active_tenancies=p_active,
                rent_charged=p_charged,
                payments_collected=p_collected,
                outstanding_rent=max(Decimal("0.00"), p_outstanding),
                open_maintenance=p_open_maint,
                active_documents=p_docs,
            )
        )

    return AnalyticsPropertiesOut(
        rows=rows,
        total_properties=len(rows),
        reporting_period_start=r_start,
        reporting_period_end=r_end,
    )


# -----------------------------------------------------------------------------
# 6. Trends Analytics
# -----------------------------------------------------------------------------


def get_analytics_trends(
    db: Session,
    user: User,
    start_date: date | None = None,
    end_date: date | None = None,
    property_id: uuid.UUID | None = None,
) -> AnalyticsTrendsOut:
    """Return historical monthly financial trend breakdown."""
    financial = get_analytics_financial(db, user, start_date, end_date, property_id)
    return AnalyticsTrendsOut(
        monthly_financials=financial.monthly_trends,
        reporting_period_start=financial.reporting_period_start,
        reporting_period_end=financial.reporting_period_end,
    )


# -----------------------------------------------------------------------------
# 7. Safe CSV Export
# -----------------------------------------------------------------------------


def _sanitize_csv_cell(value: Any) -> str:
    """Sanitize cell value against CSV formula injection."""
    val_str = str(value) if value is not None else ""
    if val_str and val_str[0] in ("=", "+", "-", "@", "\t", "\r"):
        val_str = f"'{val_str}"
    return val_str


def export_analytics_properties_csv(
    db: Session,
    user: User,
    start_date: date | None = None,
    end_date: date | None = None,
    property_id: uuid.UUID | None = None,
) -> str:
    """Generate safe CSV export of authorized property-level comparison metrics."""
    result = get_analytics_properties(db, user, start_date, end_date, property_id)

    output = io.StringIO()
    writer = csv.writer(output, quoting=csv.QUOTE_MINIMAL)

    writer.writerow([
        "Property ID",
        "Property Name",
        "Type",
        "Currency",
        "Total Units",
        "Total Rooms",
        "Total Capacity",
        "Occupied Capacity",
        "Occupancy Rate (%)",
        "Active Tenancies",
        "Rent Charged",
        "Payments Collected",
        "Outstanding Rent",
        "Open Maintenance",
        "Active Documents",
    ])

    for r in result.rows:
        writer.writerow([
            _sanitize_csv_cell(r.property_id),
            _sanitize_csv_cell(r.property_name),
            _sanitize_csv_cell(r.property_type),
            _sanitize_csv_cell(r.currency),
            _sanitize_csv_cell(r.total_units),
            _sanitize_csv_cell(r.total_rooms),
            _sanitize_csv_cell(r.total_capacity),
            _sanitize_csv_cell(r.occupied_capacity),
            _sanitize_csv_cell(r.occupancy_rate),
            _sanitize_csv_cell(r.active_tenancies),
            _sanitize_csv_cell(r.rent_charged),
            _sanitize_csv_cell(r.payments_collected),
            _sanitize_csv_cell(r.outstanding_rent),
            _sanitize_csv_cell(r.open_maintenance),
            _sanitize_csv_cell(r.active_documents),
        ])

    return output.getvalue()
