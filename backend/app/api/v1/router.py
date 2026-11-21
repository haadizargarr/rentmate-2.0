"""API v1 router aggregation."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.v1 import (
    ai_finance,
    ai_listing,
    ai_roommates,
    ai_support,
    analytics,
    auth,
    deposits,
    documents,
    expenses,
    financial_summaries,
    households,
    maintenance,
    notifications,
    payments,
    properties,
    rbac,
    rent_charges,
    settlements,
    superadmin,
    tenancies,
    tenants,
    users,
    workspaces,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(rbac.router)
api_router.include_router(properties.router)
api_router.include_router(tenants.router)
api_router.include_router(tenancies.router)
api_router.include_router(rent_charges.router)
api_router.include_router(payments.router)
api_router.include_router(deposits.router)
api_router.include_router(financial_summaries.router)
api_router.include_router(households.router)
api_router.include_router(expenses.router)
api_router.include_router(expenses.household_router)
api_router.include_router(expenses.tenant_router)
api_router.include_router(settlements.router)
api_router.include_router(maintenance.router)
api_router.include_router(maintenance.property_router)
api_router.include_router(maintenance.household_router)
api_router.include_router(maintenance.tenant_router)
api_router.include_router(documents.router)
api_router.include_router(documents.property_router)
api_router.include_router(documents.tenant_router)
api_router.include_router(notifications.router)
api_router.include_router(analytics.router)
api_router.include_router(ai_finance.router)
api_router.include_router(ai_listing.router)
api_router.include_router(ai_roommates.router)
api_router.include_router(ai_support.router)
api_router.include_router(workspaces.router)
api_router.include_router(superadmin.router)


__all__ = ["api_router"]




