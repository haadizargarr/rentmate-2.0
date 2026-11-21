"""Phase 7 Comprehensive Tests: Shared Expenses, Splitting Math & Household Balances."""

from __future__ import annotations

from decimal import Decimal

import pytest
from app.core.security import hash_password
from app.core.tokens import create_access_token
from app.models import Household, Property, Role, RoleName, Tenant, User
from app.schemas.household import HouseholdCreate, HouseholdMemberCreate
from app.schemas.tenant import TenantCreate
from app.services import household_service, tenant_service
from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session


def auth_headers(user: User) -> dict[str, str]:
    token = create_access_token(str(user.id))
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def setup_phase7_household(
    db: Session, owner_with_property: tuple[User, Property]
) -> tuple[User, Property, Household, Tenant, Tenant, Tenant, Tenant, User]:
    owner, prop = owner_with_property

    # Create 4 tenants
    t1 = tenant_service.create_tenant(
        db,
        owner,
        TenantCreate(
            first_name="Alice",
            last_name="A",
            email="alice.phase7@example.com",
            phone="+91-9000000001",
        ),
    )
    t2 = tenant_service.create_tenant(
        db,
        owner,
        TenantCreate(
            first_name="Bob",
            last_name="B",
            email="bob.phase7@example.com",
            phone="+91-9000000002",
        ),
    )
    t3 = tenant_service.create_tenant(
        db,
        owner,
        TenantCreate(
            first_name="Charlie",
            last_name="C",
            email="charlie.phase7@example.com",
            phone="+91-9000000003",
        ),
    )
    t4 = tenant_service.create_tenant(
        db,
        owner,
        TenantCreate(
            first_name="David",
            last_name="D",
            email="david.phase7@example.com",
            phone="+91-9000000004",
        ),
    )

    # Create User account for Alice tenant
    alice_user = User(
        email="alice.phase7@example.com",
        password_hash=hash_password("Pass123!"),
        full_name="Alice A",
        is_verified=True,
    )
    role_obj = db.scalar(select(Role).where(Role.name == RoleName.TENANT.value))
    if role_obj is not None:
        alice_user.roles.append(role_obj)
    db.add(alice_user)
    db.commit()
    db.refresh(alice_user)

    # Create household
    household_resp = household_service.create_household(
        db,
        owner,
        HouseholdCreate(
            name="Phase 7 Suite",
            description="Roommates",
            property_id=prop.id,
        ),
    )

    # Add all 4 tenants to household
    for t in [t1, t2, t3, t4]:
        household_service.add_household_member(
            db,
            owner,
            household_resp.id,
            HouseholdMemberCreate(tenant_id=t.id),
        )

    household_obj = db.get(Household, household_resp.id)
    assert household_obj is not None

    return owner, prop, household_obj, t1, t2, t3, t4, alice_user


def test_create_equal_split_expense(
    client: TestClient,
    setup_phase7_household: tuple[User, Property, Household, Tenant, Tenant, Tenant, Tenant, User],
) -> None:
    owner, prop, household, t1, t2, t3, t4, alice_user = setup_phase7_household

    payload = {
        "household_id": str(household.id),
        "payer_tenant_id": str(t1.id),
        "title": "Electricity Bill",
        "category": "ELECTRICITY",
        "total_amount": "4000.00",
        "expense_date": "2026-10-01",
        "split_type": "EQUAL",
        "participants": [
            {"tenant_id": str(t1.id)},
            {"tenant_id": str(t2.id)},
            {"tenant_id": str(t3.id)},
            {"tenant_id": str(t4.id)},
        ],
    }

    res = client.post("/api/v1/expenses", json=payload, headers=auth_headers(owner))
    assert res.status_code == status.HTTP_201_CREATED
    data = res.json()

    assert data["title"] == "Electricity Bill"
    assert data["category"] == "ELECTRICITY"
    assert data["total_amount"] == "4000.00"
    assert data["status"] == "ACTIVE"
    assert len(data["participants"]) == 4

    for p in data["participants"]:
        assert Decimal(p["share_amount"]) == Decimal("1000.00")

    # Fetch detail
    res_detail = client.get(f"/api/v1/expenses/{data['id']}", headers=auth_headers(owner))
    assert res_detail.status_code == status.HTTP_200_OK
    assert res_detail.json()["id"] == data["id"]

    # Fetch participants subroute
    res_parts = client.get(
        f"/api/v1/expenses/{data['id']}/participants",
        headers=auth_headers(owner),
    )
    assert res_parts.status_code == status.HTTP_200_OK

    assert len(res_parts.json()) == 4


def test_equal_split_rounding_strategy(
    client: TestClient,
    setup_phase7_household: tuple[User, Property, Household, Tenant, Tenant, Tenant, Tenant, User],
) -> None:
    owner, prop, household, t1, t2, t3, t4, alice_user = setup_phase7_household

    payload = {
        "household_id": str(household.id),
        "payer_tenant_id": str(t1.id),
        "title": "Groceries Split 3 Ways",
        "category": "GROCERIES",
        "total_amount": "100.00",
        "expense_date": "2026-10-02",
        "split_type": "EQUAL",
        "participants": [
            {"tenant_id": str(t1.id)},
            {"tenant_id": str(t2.id)},
            {"tenant_id": str(t3.id)},
        ],
    }

    res = client.post("/api/v1/expenses", json=payload, headers=auth_headers(owner))
    assert res.status_code == status.HTTP_201_CREATED
    data = res.json()

    shares = [Decimal(p["share_amount"]) for p in data["participants"]]
    assert sum(shares) == Decimal("100.00")
    assert shares == [Decimal("33.34"), Decimal("33.33"), Decimal("33.33")]


def test_equal_split_minimum_amount(
    client: TestClient,
    setup_phase7_household: tuple[User, Property, Household, Tenant, Tenant, Tenant, Tenant, User],
) -> None:
    owner, prop, household, t1, t2, t3, t4, alice_user = setup_phase7_household

    payload = {
        "household_id": str(household.id),
        "payer_tenant_id": str(t1.id),
        "title": "Tiny Expense",
        "category": "OTHER",
        "total_amount": "0.01",
        "expense_date": "2026-10-02",
        "split_type": "EQUAL",
        "participants": [
            {"tenant_id": str(t1.id)},
            {"tenant_id": str(t2.id)},
        ],
    }

    res = client.post("/api/v1/expenses", json=payload, headers=auth_headers(owner))
    assert res.status_code == status.HTTP_201_CREATED
    data = res.json()

    shares = [Decimal(p["share_amount"]) for p in data["participants"]]
    assert sum(shares) == Decimal("0.01")
    assert shares == [Decimal("0.01"), Decimal("0.00")]


def test_create_custom_amount_expense(
    client: TestClient,
    setup_phase7_household: tuple[User, Property, Household, Tenant, Tenant, Tenant, Tenant, User],
) -> None:
    owner, prop, household, t1, t2, t3, t4, alice_user = setup_phase7_household

    payload = {
        "household_id": str(household.id),
        "payer_tenant_id": str(t1.id),
        "title": "Dinner Party",
        "category": "FOOD",
        "total_amount": "1000.00",
        "expense_date": "2026-10-03",
        "split_type": "CUSTOM_AMOUNT",
        "participants": [
            {"tenant_id": str(t1.id), "custom_amount": "500.00"},
            {"tenant_id": str(t2.id), "custom_amount": "300.00"},
            {"tenant_id": str(t3.id), "custom_amount": "200.00"},
        ],
    }

    res = client.post("/api/v1/expenses", json=payload, headers=auth_headers(owner))
    assert res.status_code == status.HTTP_201_CREATED
    data = res.json()

    shares = {p["tenant_id"]: Decimal(p["share_amount"]) for p in data["participants"]}
    assert shares[str(t1.id)] == Decimal("500.00")
    assert shares[str(t2.id)] == Decimal("300.00")
    assert shares[str(t3.id)] == Decimal("200.00")


def test_custom_amount_total_mismatch_rejection(
    client: TestClient,
    setup_phase7_household: tuple[User, Property, Household, Tenant, Tenant, Tenant, Tenant, User],
) -> None:
    owner, prop, household, t1, t2, t3, t4, alice_user = setup_phase7_household

    payload = {
        "household_id": str(household.id),
        "payer_tenant_id": str(t1.id),
        "title": "Mismatched Custom",
        "category": "FOOD",
        "total_amount": "1000.00",
        "expense_date": "2026-10-03",
        "split_type": "CUSTOM_AMOUNT",
        "participants": [
            {"tenant_id": str(t1.id), "custom_amount": "500.00"},
            {"tenant_id": str(t2.id), "custom_amount": "300.00"},
            {"tenant_id": str(t3.id), "custom_amount": "100.00"},
        ],
    }

    res = client.post("/api/v1/expenses", json=payload, headers=auth_headers(owner))
    assert res.status_code == status.HTTP_400_BAD_REQUEST


def test_create_percentage_expense(
    client: TestClient,
    setup_phase7_household: tuple[User, Property, Household, Tenant, Tenant, Tenant, Tenant, User],
) -> None:
    owner, prop, household, t1, t2, t3, t4, alice_user = setup_phase7_household

    payload = {
        "household_id": str(household.id),
        "payer_tenant_id": str(t1.id),
        "title": "Internet Bill Percentage",
        "category": "INTERNET",
        "total_amount": "2000.00",
        "expense_date": "2026-10-04",
        "split_type": "PERCENTAGE",
        "participants": [
            {"tenant_id": str(t1.id), "percentage": "50.00"},
            {"tenant_id": str(t2.id), "percentage": "30.00"},
            {"tenant_id": str(t3.id), "percentage": "20.00"},
        ],
    }

    res = client.post("/api/v1/expenses", json=payload, headers=auth_headers(owner))
    assert res.status_code == status.HTTP_201_CREATED
    data = res.json()

    shares = {p["tenant_id"]: Decimal(p["share_amount"]) for p in data["participants"]}
    assert shares[str(t1.id)] == Decimal("1000.00")
    assert shares[str(t2.id)] == Decimal("600.00")
    assert shares[str(t3.id)] == Decimal("400.00")


def test_percentage_total_mismatch_rejection(
    client: TestClient,
    setup_phase7_household: tuple[User, Property, Household, Tenant, Tenant, Tenant, Tenant, User],
) -> None:
    owner, prop, household, t1, t2, t3, t4, alice_user = setup_phase7_household

    payload = {
        "household_id": str(household.id),
        "payer_tenant_id": str(t1.id),
        "title": "Bad Percentage",
        "category": "INTERNET",
        "total_amount": "2000.00",
        "expense_date": "2026-10-04",
        "split_type": "PERCENTAGE",
        "participants": [
            {"tenant_id": str(t1.id), "percentage": "50.00"},
            {"tenant_id": str(t2.id), "percentage": "30.00"},
            {"tenant_id": str(t3.id), "percentage": "10.00"},
        ],
    }

    res = client.post("/api/v1/expenses", json=payload, headers=auth_headers(owner))
    assert res.status_code == status.HTTP_400_BAD_REQUEST


def test_duplicate_participant_rejection(
    client: TestClient,
    setup_phase7_household: tuple[User, Property, Household, Tenant, Tenant, Tenant, Tenant, User],
) -> None:
    owner, prop, household, t1, t2, t3, t4, alice_user = setup_phase7_household

    payload = {
        "household_id": str(household.id),
        "payer_tenant_id": str(t1.id),
        "title": "Duplicate Participant",
        "category": "OTHER",
        "total_amount": "500.00",
        "expense_date": "2026-10-05",
        "split_type": "EQUAL",
        "participants": [
            {"tenant_id": str(t1.id)},
            {"tenant_id": str(t1.id)},
        ],
    }

    res = client.post("/api/v1/expenses", json=payload, headers=auth_headers(owner))
    assert res.status_code == status.HTTP_400_BAD_REQUEST


def test_cross_household_payer_and_participant_rejection(
    db: Session,
    client: TestClient,
    setup_phase7_household: tuple[User, Property, Household, Tenant, Tenant, Tenant, Tenant, User],
) -> None:
    owner, prop, household, t1, t2, t3, t4, alice_user = setup_phase7_household

    outsider_t = tenant_service.create_tenant(
        db,
        owner,
        TenantCreate(
            first_name="Outsider",
            last_name="Tenant",
            email="outsider.p7@example.com",
            phone="+91-9999999999",
        ),
    )

    payload1 = {
        "household_id": str(household.id),
        "payer_tenant_id": str(outsider_t.id),
        "title": "Invalid Payer",
        "category": "OTHER",
        "total_amount": "500.00",
        "expense_date": "2026-10-05",
        "split_type": "EQUAL",
        "participants": [{"tenant_id": str(t1.id)}],
    }
    res1 = client.post("/api/v1/expenses", json=payload1, headers=auth_headers(owner))
    assert res1.status_code == status.HTTP_400_BAD_REQUEST

    payload2 = {
        "household_id": str(household.id),
        "payer_tenant_id": str(t1.id),
        "title": "Invalid Participant",
        "category": "OTHER",
        "total_amount": "500.00",
        "expense_date": "2026-10-05",
        "split_type": "EQUAL",
        "participants": [{"tenant_id": str(outsider_t.id)}],
    }
    res2 = client.post("/api/v1/expenses", json=payload2, headers=auth_headers(owner))
    assert res2.status_code == status.HTTP_400_BAD_REQUEST


def test_expense_update_and_recalculation(
    client: TestClient,
    setup_phase7_household: tuple[User, Property, Household, Tenant, Tenant, Tenant, Tenant, User],
) -> None:
    owner, prop, household, t1, t2, t3, t4, alice_user = setup_phase7_household

    payload = {
        "household_id": str(household.id),
        "payer_tenant_id": str(t1.id),
        "title": "Original Title",
        "category": "WATER",
        "total_amount": "1000.00",
        "expense_date": "2026-10-05",
        "split_type": "EQUAL",
        "participants": [
            {"tenant_id": str(t1.id)},
            {"tenant_id": str(t2.id)},
        ],
    }
    res = client.post("/api/v1/expenses", json=payload, headers=auth_headers(owner))
    exp_id = res.json()["id"]

    # Update metadata and split amount
    update_payload = {
        "title": "Updated Title",
        "total_amount": "1500.00",
    }
    res_up = client.patch(
        f"/api/v1/expenses/{exp_id}",
        json=update_payload,
        headers=auth_headers(owner),
    )
    assert res_up.status_code == status.HTTP_200_OK

    assert res_up.json()["title"] == "Updated Title"
    assert res_up.json()["total_amount"] == "1500.00"
    for p in res_up.json()["participants"]:
        assert Decimal(p["share_amount"]) == Decimal("750.00")


def test_expense_cancellation(
    client: TestClient,
    setup_phase7_household: tuple[User, Property, Household, Tenant, Tenant, Tenant, Tenant, User],
) -> None:
    owner, prop, household, t1, t2, t3, t4, alice_user = setup_phase7_household

    payload = {
        "household_id": str(household.id),
        "payer_tenant_id": str(t1.id),
        "title": "To Be Cancelled",
        "category": "OTHER",
        "total_amount": "1000.00",
        "expense_date": "2026-10-05",
        "split_type": "EQUAL",
        "participants": [
            {"tenant_id": str(t1.id)},
            {"tenant_id": str(t2.id)},
        ],
    }
    res = client.post("/api/v1/expenses", json=payload, headers=auth_headers(owner))
    exp_id = res.json()["id"]

    res_cancel = client.post(
        f"/api/v1/expenses/{exp_id}/cancel", headers=auth_headers(owner)
    )
    assert res_cancel.status_code == status.HTTP_200_OK
    assert res_cancel.json()["status"] == "CANCELLED"

    # Cannot update cancelled expense
    res_up = client.patch(
        f"/api/v1/expenses/{exp_id}", json={"title": "No"}, headers=auth_headers(owner)
    )
    assert res_up.status_code == status.HTTP_409_CONFLICT


def test_household_balance_calculation_and_zero_sum_invariant(
    client: TestClient,
    setup_phase7_household: tuple[User, Property, Household, Tenant, Tenant, Tenant, Tenant, User],
) -> None:
    owner, prop, household, t1, t2, t3, t4, alice_user = setup_phase7_household

    payload = {
        "household_id": str(household.id),
        "payer_tenant_id": str(t1.id),
        "title": "Electricity Bill 4k",
        "category": "ELECTRICITY",
        "total_amount": "4000.00",
        "expense_date": "2026-10-05",
        "split_type": "EQUAL",
        "participants": [
            {"tenant_id": str(t1.id)},
            {"tenant_id": str(t2.id)},
            {"tenant_id": str(t3.id)},
            {"tenant_id": str(t4.id)},
        ],
    }
    client.post("/api/v1/expenses", json=payload, headers=auth_headers(owner))

    res_bal = client.get(
        f"/api/v1/households/{household.id}/balances", headers=auth_headers(owner)
    )
    assert res_bal.status_code == status.HTTP_200_OK
    data = res_bal.json()

    assert data["net_sum"] == "0.00"

    bal_map = {b["tenant_id"]: Decimal(b["net_balance"]) for b in data["balances"]}
    assert bal_map[str(t1.id)] == Decimal("3000.00")
    assert bal_map[str(t2.id)] == Decimal("-1000.00")
    assert bal_map[str(t3.id)] == Decimal("-1000.00")
    assert bal_map[str(t4.id)] == Decimal("-1000.00")


def test_list_expenses_filtering_and_tenant_me(
    client: TestClient,
    setup_phase7_household: tuple[User, Property, Household, Tenant, Tenant, Tenant, Tenant, User],
) -> None:
    owner, prop, household, t1, t2, t3, t4, alice_user = setup_phase7_household

    payload = {
        "household_id": str(household.id),
        "payer_tenant_id": str(t1.id),
        "title": "Internet Bill",
        "category": "INTERNET",
        "total_amount": "1500.00",
        "expense_date": "2026-10-05",
        "split_type": "EQUAL",
        "participants": [
            {"tenant_id": str(t1.id)},
            {"tenant_id": str(t2.id)},
        ],
    }
    client.post("/api/v1/expenses", json=payload, headers=auth_headers(owner))

    # Query with category filter
    res_cat = client.get("/api/v1/expenses?category=INTERNET", headers=auth_headers(owner))
    assert res_cat.status_code == status.HTTP_200_OK
    assert len(res_cat.json()["items"]) == 1

    # Household expenses endpoint
    res_hh = client.get(f"/api/v1/households/{household.id}/expenses", headers=auth_headers(owner))
    assert res_hh.status_code == status.HTTP_200_OK
    assert len(res_hh.json()["items"]) == 1

    # Tenant /me/expenses endpoint
    res_me = client.get("/api/v1/tenants/me/expenses", headers=auth_headers(alice_user))
    assert res_me.status_code == status.HTTP_200_OK
    assert len(res_me.json()["items"]) == 1

    # Tenant /me/balances endpoint
    res_me_bal = client.get("/api/v1/tenants/me/balances", headers=auth_headers(alice_user))
    assert res_me_bal.status_code == status.HTTP_200_OK
    assert res_me_bal.json()["household_id"] == str(household.id)


def test_large_monetary_amount(
    client: TestClient,
    setup_phase7_household: tuple[User, Property, Household, Tenant, Tenant, Tenant, Tenant, User],
) -> None:
    owner, prop, household, t1, t2, t3, t4, alice_user = setup_phase7_household

    payload = {
        "household_id": str(household.id),
        "payer_tenant_id": str(t1.id),
        "title": "Huge Rent Split",
        "category": "RENTAL_UTILITY",
        "total_amount": "9999999.99",
        "expense_date": "2026-10-06",
        "split_type": "EQUAL",
        "participants": [
            {"tenant_id": str(t1.id)},
            {"tenant_id": str(t2.id)},
        ],
    }

    res = client.post("/api/v1/expenses", json=payload, headers=auth_headers(owner))
    assert res.status_code == status.HTTP_201_CREATED
    data = res.json()
    assert data["total_amount"] == "9999999.99"


def test_idor_protection(
    db: Session,
    client: TestClient,
    setup_phase7_household: tuple[User, Property, Household, Tenant, Tenant, Tenant, Tenant, User],
) -> None:
    owner, prop, household, t1, t2, t3, t4, alice_user = setup_phase7_household

    unrelated_user = User(
        email="unrelated.p7@example.com",
        password_hash=hash_password("Pass123!"),
        full_name="Unrelated User",
        is_verified=True,
    )
    role_obj = db.scalar(select(Role).where(Role.name == RoleName.TENANT.value))
    if role_obj is not None:
        unrelated_user.roles.append(role_obj)
    db.add(unrelated_user)
    db.commit()

    res = client.get(
        f"/api/v1/households/{household.id}/balances",
        headers=auth_headers(unrelated_user),
    )
    assert res.status_code == status.HTTP_404_NOT_FOUND
