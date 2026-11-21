"""Pydantic v2 schemas for Analytics & Reporting Dashboard."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class AnalyticsFilterParams(BaseModel):
    """Query filter parameters for analytics endpoints."""

    model_config = ConfigDict(extra="forbid")

    start_date: date | None = Field(None, description="Start date of reporting period (inclusive)")
    end_date: date | None = Field(None, description="End date of reporting period (inclusive)")
    property_id: uuid.UUID | None = Field(None, description="Filter by specific property UUID")


class AnalyticsOverviewOut(BaseModel):
    """High-level portfolio overview metrics."""

    model_config = ConfigDict(from_attributes=True)

    total_properties: int
    total_units: int
    total_rooms: int
    total_beds: int
    total_capacity: int
    occupied_capacity: int
    vacant_capacity: int
    occupancy_rate: float
    active_tenancies: int
    upcoming_endings_30d: int
    rent_charged_period: Decimal
    rent_collected_period: Decimal
    outstanding_rent: Decimal
    overdue_rent: Decimal
    open_maintenance_requests: int
    total_active_documents: int
    documents_expiring_30d: int
    documents_expired: int
    reporting_period_start: date
    reporting_period_end: date


class FinancialMonthlyTrend(BaseModel):
    """Monthly financial trend aggregated point."""

    model_config = ConfigDict(from_attributes=True)

    month: str  # YYYY-MM
    rent_charged: Decimal
    rent_collected: Decimal
    outstanding: Decimal


class FinancialPropertyBreakdown(BaseModel):
    """Property-level financial breakdown."""

    model_config = ConfigDict(from_attributes=True)

    property_id: uuid.UUID
    property_name: str
    currency: str
    rent_charged: Decimal
    rent_collected: Decimal
    outstanding_amount: Decimal
    overdue_amount: Decimal


class AnalyticsFinancialOut(BaseModel):
    """Detailed financial analytics response."""

    model_config = ConfigDict(from_attributes=True)

    rent_charged: Decimal
    payments_collected: Decimal
    outstanding_balance: Decimal
    overdue_balance: Decimal
    deposits_held: Decimal
    deposits_outstanding: Decimal
    deposits_collected_period: Decimal
    monthly_trends: list[FinancialMonthlyTrend]
    property_breakdown: list[FinancialPropertyBreakdown]
    reporting_period_start: date
    reporting_period_end: date


class OccupancyPropertyBreakdown(BaseModel):
    """Property-level occupancy capacity and rate."""

    model_config = ConfigDict(from_attributes=True)

    property_id: uuid.UUID
    property_name: str
    total_rooms: int
    total_beds: int
    total_capacity: int
    occupied_capacity: int
    vacant_capacity: int
    occupancy_rate: float
    active_tenancies: int


class AnalyticsOccupancyOut(BaseModel):
    """Detailed occupancy and tenancy analytics response."""

    model_config = ConfigDict(from_attributes=True)

    total_capacity: int
    occupied_capacity: int
    vacant_capacity: int
    occupancy_rate: float
    active_tenancies: int
    upcoming_endings_30d: int
    new_tenancies_in_period: int
    ended_tenancies_in_period: int
    property_breakdown: list[OccupancyPropertyBreakdown]


class MaintenanceStatusCount(BaseModel):
    """Count of maintenance requests by status."""

    status: str
    count: int


class MaintenancePriorityCount(BaseModel):
    """Count of maintenance requests by priority."""

    priority: str
    count: int


class MaintenancePropertyBreakdown(BaseModel):
    """Maintenance metrics grouped by property."""

    model_config = ConfigDict(from_attributes=True)

    property_id: uuid.UUID
    property_name: str
    total_requests: int
    open_requests: int
    resolved_requests: int


class AnalyticsMaintenanceOut(BaseModel):
    """Detailed maintenance analytics response."""

    model_config = ConfigDict(from_attributes=True)

    total_requests_in_period: int
    open_requests: int
    resolved_requests_in_period: int
    avg_resolution_hours: float | None
    by_status: list[MaintenanceStatusCount]
    by_priority: list[MaintenancePriorityCount]
    property_breakdown: list[MaintenancePropertyBreakdown]


class PropertyComparisonRow(BaseModel):
    """Portfolio comparison row for a single property."""

    model_config = ConfigDict(from_attributes=True)

    property_id: uuid.UUID
    property_name: str
    property_type: str
    currency: str
    total_units: int
    total_rooms: int
    total_capacity: int
    occupied_capacity: int
    occupancy_rate: float
    active_tenancies: int
    rent_charged: Decimal
    payments_collected: Decimal
    outstanding_rent: Decimal
    open_maintenance: int
    active_documents: int


class AnalyticsPropertiesOut(BaseModel):
    """Portfolio property comparison table response."""

    model_config = ConfigDict(from_attributes=True)

    rows: list[PropertyComparisonRow]
    total_properties: int
    reporting_period_start: date
    reporting_period_end: date


class AnalyticsTrendsOut(BaseModel):
    """Portfolio historical trend series."""

    model_config = ConfigDict(from_attributes=True)

    monthly_financials: list[FinancialMonthlyTrend]
    reporting_period_start: date
    reporting_period_end: date
