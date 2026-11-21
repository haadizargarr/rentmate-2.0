"""Phase 7 Comprehensive Tests: Settlements, Optimizations & Invariants."""

from __future__ import annotations

from decimal import Decimal

import pytest
from app.core.tokens import create_access_token
from app.models import Household, Property, Tenant, User
from app.schemas.household import HouseholdCreate, HouseholdMemberCreate
from app.schemas.tenant import TenantCreate
from app.services import household_service, tenant_service
from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def auth_headers(user: User) -> dict[str, str]:
    token = create_access_token(str(user.id))
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def setup_settlement_household(
    db: Session, owner_with_property: tuple[User, Property]
) -> tuple[User, Property, Household, Tenant, Tenant, Tenant]:
    owner, prop = owner_with_property

    t1 = tenant_service.create_tenant(
        db,
        owner,
        TenantCreate(
            first_name="Alice",
            last_name="Settlement",
            email="alice.settle@example.com",
            phone="+91-9888880001",
        ),
    )
    t2 = tenant_service.create_tenant(
        db,
        owner,
        TenantCreate(
            first_name="Bob",
            last_name="Settlement",
            email="bob.settle@example.com",
            phone="+91-9888880002",
        ),
    )
    t3 = tenant_service.create_tenant(
        db,
        owner,
        TenantCreate(
            first_name="Charlie",
            last_name="Settlement",
            email="charlie.settle@example.com",
            phone="+91-9888880003",
        ),
    )

    household_resp = household_service.create_household(
        db,
        owner,
        HouseholdCreate(
            name="Settlement House",
            description="Phase 7 Settlements",
            property_id=prop.id,
        ),
    )

    for t in [t1, t2, t3]:
        household_service.add_household_member(
            db,
            owner,
            household_resp.id,
            HouseholdMemberCreate(tenant_id=t.id),
        )

    household_obj = db.get(Household, household_resp.id)
    assert household_obj is not None

    return owner, prop, household_obj, t1, t2, t3


def test_settlement_suggestions(
    client: TestClient,
    setup_settlement_household: tuple[User, Property, Household, Tenant, Tenant, Tenant],
) -> None:
    owner, prop, household, t1, t2, t3 = setup_settlement_household

    exp_payload = {
        "household_id": str(household.id),
        "payer_tenant_id": str(t1.id),
        "title": "Utilities 3k",
        "category": "RENTAL_UTILITY",
        "total_amount": "3000.00",
        "expense_date": "2026-10-01",
        "split_type": "EQUAL",
        "participants": [
            {"tenant_id": str(t1.id)},
            {"tenant_id": str(t2.id)},
            {"tenant_id": str(t3.id)},
        ],
    }
    client.post("/api/v1/expenses", json=exp_payload, headers=auth_headers(owner))

    res_sug = client.get(
        f"/api/v1/households/{household.id}/settlement-suggestions",
        headers=auth_headers(owner),
    )
    assert res_sug.status_code == status.HTTP_200_OK
    sug_data = res_sug.json()

    assert len(sug_data) == 2
    total_suggested = sum(Decimal(s["amount"]) for s in sug_data)
    assert total_suggested == Decimal("2000.00")


def test_create_and_complete_settlement(
    client: TestClient,
    setup_settlement_household: tuple[User, Property, Household, Tenant, Tenant, Tenant],
) -> None:
    owner, prop, household, t1, t2, t3 = setup_settlement_household

    exp_payload = {
        "household_id": str(household.id),
        "payer_tenant_id": str(t1.id),
        "title": "Utilities 3k",
        "category": "RENTAL_UTILITY",
        "total_amount": "3000.00",
        "expense_date": "2026-10-01",
        "split_type": "EQUAL",
        "participants": [
            {"tenant_id": str(t1.id)},
            {"tenant_id": str(t2.id)},
            {"tenant_id": str(t3.id)},
        ],
    }
    client.post("/api/v1/expenses", json=exp_payload, headers=auth_headers(owner))

    res_b1 = client.get(
        f"/api/v1/households/{household.id}/balances", headers=auth_headers(owner)
    )
    b1_map = {b["tenant_id"]: Decimal(b["net_balance"]) for b in res_b1.json()["balances"]}
    assert b1_map[str(t2.id)] == Decimal("-1000.00")

    settle_payload = {
        "household_id": str(household.id),
        "from_tenant_id": str(t2.id),
        "to_tenant_id": str(t1.id),
        "amount": "1000.00",
        "notes": "UPI Transfer for utilities",
    }
    res_s = client.post(
        "/api/v1/settlements", json=settle_payload, headers=auth_headers(owner)
    )
    assert res_s.status_code == status.HTTP_201_CREATED
    settlement_id = res_s.json()["id"]
    assert res_s.json()["status"] == "PENDING"

    # Detail
    res_det = client.get(f"/api/v1/settlements/{settlement_id}", headers=auth_headers(owner))
    assert res_det.status_code == status.HTTP_200_OK

    # Complete
    res_comp = client.post(
        f"/api/v1/settlements/{settlement_id}/complete", headers=auth_headers(owner)
    )
    assert res_comp.status_code == status.HTTP_200_OK
    assert res_comp.json()["status"] == "COMPLETED"

    res_b2 = client.get(
        f"/api/v1/households/{household.id}/balances", headers=auth_headers(owner)
    )
    b2_data = res_b2.json()
    assert b2_data["net_sum"] == "0.00"

    b2_map = {b["tenant_id"]: Decimal(b["net_balance"]) for b in b2_data["balances"]}
    assert b2_map[str(t1.id)] == Decimal("1000.00")
    assert b2_map[str(t2.id)] == Decimal("0.00")
    assert b2_map[str(t3.id)] == Decimal("-1000.00")


def test_complete_settlement_idempotency(
    client: TestClient,
    setup_settlement_household: tuple[User, Property, Household, Tenant, Tenant, Tenant],
) -> None:
    owner, prop, household, t1, t2, t3 = setup_settlement_household

    settle_payload = {
        "household_id": str(household.id),
        "from_tenant_id": str(t2.id),
        "to_tenant_id": str(t1.id),
        "amount": "500.00",
    }
    res_s = client.post(
        "/api/v1/settlements", json=settle_payload, headers=auth_headers(owner)
    )
    s_id = res_s.json()["id"]

    res1 = client.post(
        f"/api/v1/settlements/{s_id}/complete", headers=auth_headers(owner)
    )
    assert res1.status_code == status.HTTP_200_OK

    res2 = client.post(
        f"/api/v1/settlements/{s_id}/complete", headers=auth_headers(owner)
    )
    assert res2.status_code == status.HTTP_200_OK
    assert res2.json()["status"] == "COMPLETED"


def test_cancel_pending_settlement(
    client: TestClient,
    setup_settlement_household: tuple[User, Property, Household, Tenant, Tenant, Tenant],
) -> None:
    owner, prop, household, t1, t2, t3 = setup_settlement_household

    settle_payload = {
        "household_id": str(household.id),
        "from_tenant_id": str(t2.id),
        "to_tenant_id": str(t1.id),
        "amount": "300.00",
    }
    res_s = client.post(
        "/api/v1/settlements", json=settle_payload, headers=auth_headers(owner)
    )
    s_id = res_s.json()["id"]

    res_cancel = client.post(
        f"/api/v1/settlements/{s_id}/cancel", headers=auth_headers(owner)
    )
    assert res_cancel.status_code == status.HTTP_200_OK
    assert res_cancel.json()["status"] == "CANCELLED"


def test_self_settlement_rejection(
    client: TestClient,
    setup_settlement_household: tuple[User, Property, Household, Tenant, Tenant, Tenant],
) -> None:
    owner, prop, household, t1, t2, t3 = setup_settlement_household

    payload = {
        "household_id": str(household.id),
        "from_tenant_id": str(t1.id),
        "to_tenant_id": str(t1.id),
        "amount": "500.00",
    }

    res = client.post("/api/v1/settlements", json=payload, headers=auth_headers(owner))
    assert res.status_code == status.HTTP_400_BAD_REQUEST


def test_cancel_completed_settlement_protection(
    client: TestClient,
    setup_settlement_household: tuple[User, Property, Household, Tenant, Tenant, Tenant],
) -> None:
    owner, prop, household, t1, t2, t3 = setup_settlement_household

    payload = {
        "household_id": str(household.id),
        "from_tenant_id": str(t2.id),
        "to_tenant_id": str(t1.id),
        "amount": "200.00",
    }
    res_s = client.post("/api/v1/settlements", json=payload, headers=auth_headers(owner))
    s_id = res_s.json()["id"]

    client.post(f"/api/v1/settlements/{s_id}/complete", headers=auth_headers(owner))

    res_cancel = client.post(
        f"/api/v1/settlements/{s_id}/cancel", headers=auth_headers(owner)
    )
    assert res_cancel.status_code == status.HTTP_409_CONFLICT


def test_list_settlements_filtering(
    client: TestClient,
    setup_settlement_household: tuple[User, Property, Household, Tenant, Tenant, Tenant],
) -> None:
    owner, prop, household, t1, t2, t3 = setup_settlement_household

    payload = {
        "household_id": str(household.id),
        "from_tenant_id": str(t2.id),
        "to_tenant_id": str(t1.id),
        "amount": "150.00",
    }
    client.post("/api/v1/settlements", json=payload, headers=auth_headers(owner))

    res_list = client.get(
        f"/api/v1/settlements?household_id={household.id}&status=PENDING",
        headers=auth_headers(owner),
    )
    assert res_list.status_code == status.HTTP_200_OK
    assert len(res_list.json()["items"]) == 1
