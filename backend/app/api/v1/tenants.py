"""Tenant management API routes."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import require_roles
from app.models import Tenant, User
from app.schemas.common import Message, PaginationMeta
from app.schemas.tenant import (
    TenancyOut,
    TenantCreate,
    TenantOut,
    TenantUpdate,
)
from app.services import tenant_service

router = APIRouter(tags=["Tenants"])

MANAGE_ROLES = ("admin", "property_owner", "property_manager")
_manage_guard = require_roles(*MANAGE_ROLES)


def _to_tenant_out(db: Session, tenant: Tenant) -> TenantOut:
    out = TenantOut.model_validate(tenant)
    # Attach current active tenancy if any
    active_tenancies = [
        t
        for t in tenant.tenancies
        if (t.status.value if hasattr(t.status, "value") else str(t.status))
        in ("ACTIVE", "UPCOMING")
    ]
    current_t = active_tenancies[0] if active_tenancies else None
    current_out = TenancyOut.model_validate(current_t) if current_t else None
    return out.model_copy(update={"current_tenancy": current_out})


@router.get(
    "/tenants",
    response_model=dict,
    summary="List tenant profiles",
)
def list_tenants(
    page: int = Query(1, ge=1),
    limit: int = Query(25, ge=1, le=100),
    search: str | None = None,
    status: str | None = Query(None, pattern="^(ACTIVE|INACTIVE|ARCHIVED)$"),
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> dict:
    rows, total = tenant_service.list_tenants(
        db, current_user, page, limit, search=search, status=status
    )
    items = [_to_tenant_out(db, t) for t in rows]
    return {
        "data": items,
        "meta": PaginationMeta.build(page, limit, total).model_dump(),
    }


@router.post(
    "/tenants",
    response_model=TenantOut,
    status_code=status.HTTP_201_CREATED,
    summary="Create a tenant profile",
)
def create_tenant(
    data: TenantCreate,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> TenantOut:
    tenant = tenant_service.create_tenant(db, current_user, data)
    return _to_tenant_out(db, tenant)


@router.get(
    "/tenants/{tenant_id}",
    response_model=TenantOut,
    summary="Get tenant details",
)
def get_tenant(
    tenant_id: uuid.UUID,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> TenantOut:
    tenant = tenant_service.get_tenant(db, current_user, tenant_id)
    return _to_tenant_out(db, tenant)


@router.patch(
    "/tenants/{tenant_id}",
    response_model=TenantOut,
    summary="Update tenant profile",
)
def update_tenant(
    tenant_id: uuid.UUID,
    data: TenantUpdate,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> TenantOut:
    tenant = tenant_service.update_tenant(db, current_user, tenant_id, data)
    return _to_tenant_out(db, tenant)


@router.post(
    "/tenants/{tenant_id}/archive",
    response_model=TenantOut,
    summary="Archive tenant profile",
)
def archive_tenant(
    tenant_id: uuid.UUID,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> TenantOut:
    tenant = tenant_service.archive_tenant(db, current_user, tenant_id)
    return _to_tenant_out(db, tenant)


@router.delete(
    "/tenants/{tenant_id}",
    response_model=Message,
    summary="Delete tenant profile",
)
def delete_tenant(
    tenant_id: uuid.UUID,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> Message:
    tenant_service.delete_tenant(db, current_user, tenant_id)
    return Message(message="Tenant deleted")


@router.get(
    "/tenants/{tenant_id}/tenancies",
    response_model=list[TenancyOut],
    summary="Get tenant's full tenancy history",
)
def list_tenant_history(
    tenant_id: uuid.UUID,
    current_user: User = Depends(_manage_guard),
    db: Session = Depends(get_db),
) -> list[TenancyOut]:
    tenant = tenant_service.get_tenant(db, current_user, tenant_id)
    return [TenancyOut.model_validate(t) for t in tenant.tenancies]
