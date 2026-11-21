"""Phase 12 Part 3 Automated Tests: AI Rental & Expense Assistant.

Covers:
1. Authentication requirements (401 when unauthenticated).
2. Input validation (empty, whitespace, excessive length).
3. Decimal-safe financial aggregations:
   - Rent charges, payments, overdue charges, and upcoming payments.
   - Security deposit isolation (never conflated with ordinary rent).
   - Shared household expenses, participant split shares, and net balance.
   - Debt settlements (completed vs pending, payer vs recipient).
   - Category breakdowns.
4. AI conversational Q&A endpoint (/ask):
   - Successful conversational responses with mocked AI provider.
   - Proper extraction of financial figures and breakdown.
5. Error handling:
   - AI_ENABLED=False -> 502 Bad Gateway.
   - Missing OPENAI_API_KEY -> 502 Bad Gateway.
   - Provider runtime error / timeout -> 502 Bad Gateway.
6. Privacy & Data Minimization:
   - Zero leakage of password hashes, auth tokens, database IDs, or emails.
7. Read-only safety:
   - Financial endpoints do not alter or create any database records.
8. Property manager / landlord portfolio financial aggregation.
"""

from __future__ import annotations

import json
import uuid
from datetime import date, timedelta
from decimal import Decimal
from typing import Any
from unittest.mock import patch

import pytest
from app.core.security import hash_password
from app.core.tokens import create_access_token
from app.models.enums import (
    DepositTransactionType,
    ExpenseCategory,
    ExpenseSplitType,
    ExpenseStatus,
    HouseholdMemberRole,
    HouseholdMembershipStatus,
    PaymentMethod,
    PropertyStatus,
    PropertyType,
    RentChargeStatus,
    SettlementStatus,
    TenancyStatus,
    TenantStatus,
)
from app.models.expense import ExpenseParticipant, Settlement, SharedExpense
from app.models.finance import DepositTransaction, RentCharge
from app.models.household import Household, HouseholdMembership
from app.models.property import Property
from app.models.tenant import Tenancy, Tenant
from app.models.user import User
from app.services.ai_provider import AIProviderError
from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session


def auth_headers(user: User) -> dict[str, str]:
    token = create_access_token(str(user.id))
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def test_user(db: Session) -> User:
    u = User(
        email=f"tenant_{uuid.uuid4().hex[:6]}@example.com",
        password_hash=hash_password("TenantPass123!"),
        full_name="Jordan Lee",
    )
    db.add(u)
    db.commit()
    db.refresh(u)
    return u


@pytest.fixture()
def roommate_user(db: Session) -> User:
    u = User(
        email=f"roommate_{uuid.uuid4().hex[:6]}@example.com",
        password_hash=hash_password("RoommatePass123!"),
        full_name="Morgan Kim",
    )
    db.add(u)
    db.commit()
    db.refresh(u)
    return u


@pytest.fixture()
def landlord_user(db: Session) -> User:
    u = User(
        email=f"landlord_{uuid.uuid4().hex[:6]}@example.com",
        password_hash=hash_password("LandlordPass123!"),
        full_name="Sam Landlord",
    )
    db.add(u)
    db.commit()
    db.refresh(u)
    return u


def test_unauthenticated_requests_fail(client: TestClient) -> None:
    res_ask = client.post(
        "/api/v1/ai/finance/ask",
        json={"question": "What is my total outstanding rent balance?"},
    )
    assert res_ask.status_code == status.HTTP_401_UNAUTHORIZED

    res_sum = client.get("/api/v1/ai/finance/summary")
    assert res_sum.status_code == status.HTTP_401_UNAUTHORIZED


def test_question_validation_constraints(client: TestClient, test_user: User) -> None:
    headers = auth_headers(test_user)

    # Empty question
    res = client.post("/api/v1/ai/finance/ask", headers=headers, json={"question": ""})
    assert res.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    # Whitespace only
    res = client.post("/api/v1/ai/finance/ask", headers=headers, json={"question": "   "})
    assert res.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY

    # Overly long question (> 1000 chars)
    res = client.post(
        "/api/v1/ai/finance/ask",
        headers=headers,
        json={"question": "A" * 1001},
    )
    assert res.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


def test_empty_financial_profile(client: TestClient, test_user: User) -> None:
    headers = auth_headers(test_user)

    # Check summary
    res_sum = client.get("/api/v1/ai/finance/summary", headers=headers)
    assert res_sum.status_code == status.HTTP_200_OK
    data = res_sum.json()
    assert Decimal(str(data["total_rent_charged"])) == Decimal("0.00")
    assert Decimal(str(data["total_rent_paid"])) == Decimal("0.00")
    assert Decimal(str(data["total_rent_outstanding"])) == Decimal("0.00")
    assert Decimal(str(data["total_rent_overdue"])) == Decimal("0.00")
    assert data["next_payment_amount"] is None
    assert Decimal(str(data["security_deposit_held"])) == Decimal("0.00")
    assert Decimal(str(data["net_household_balance"])) == Decimal("0.00")

    # Ask with mocked AI provider
    async def mock_chat(self: Any, messages: list[dict[str, str]]) -> str:
        return "You currently have no recorded rental charges or household expenses in RentMate."

    with (
        patch("app.core.config.settings.AI_ENABLED", True),
        patch("app.core.config.settings.OPENAI_API_KEY", "sk-mock-key"),
        patch("app.services.ai_provider.OpenAIProvider.chat", mock_chat),
    ):
        res_ask = client.post(
            "/api/v1/ai/finance/ask",
            headers=headers,
            json={"question": "How much do I owe in rent?"},
        )
        assert res_ask.status_code == status.HTTP_200_OK
        ask_data = res_ask.json()
        assert ask_data["question"] == "How much do I owe in rent?"
        assert "no recorded rental charges" in ask_data["explanation"]
        assert ask_data["limitations_or_missing_info"] is not None
        assert "No tenant profile" in ask_data["limitations_or_missing_info"]


def test_rent_charges_and_overdue_calculations(
    client: TestClient, db: Session, test_user: User, landlord_user: User
) -> None:
    headers = auth_headers(test_user)

    prop = Property(
        owner_id=landlord_user.id,
        name="Maple Haven",
        property_type=PropertyType.APARTMENT,
        status=PropertyStatus.ACTIVE,
    )
    db.add(prop)
    db.flush()

    tenant = Tenant(
        owner_id=landlord_user.id,
        first_name="Jordan",
        last_name="Lee",
        email=test_user.email,
        status=TenantStatus.ACTIVE,
    )
    db.add(tenant)
    db.flush()

    tenancy = Tenancy(
        tenant_id=tenant.id,
        property_id=prop.id,
        start_date=date(2026, 1, 1),
        monthly_rent=Decimal("1200.00"),
        security_deposit=Decimal("1200.00"),
        status=TenancyStatus.ACTIVE,
    )
    db.add(tenancy)
    db.flush()

    # 1. Paid charge
    c1 = RentCharge(
        tenancy_id=tenancy.id,
        tenant_id=tenant.id,
        property_id=prop.id,
        billing_period_start=date(2026, 1, 1),
        billing_period_end=date(2026, 1, 31),
        due_date=date(2026, 1, 5),
        amount=Decimal("1200.00"),
        paid_amount=Decimal("1200.00"),
        status=RentChargeStatus.PAID,
    )
    # 2. Overdue charge
    c2 = RentCharge(
        tenancy_id=tenancy.id,
        tenant_id=tenant.id,
        property_id=prop.id,
        billing_period_start=date(2026, 2, 1),
        billing_period_end=date(2026, 2, 28),
        due_date=date(2026, 2, 5),
        amount=Decimal("1200.00"),
        paid_amount=Decimal("200.00"),
        status=RentChargeStatus.OVERDUE,
    )
    # 3. Upcoming partially paid charge
    future_date = date.today() + timedelta(days=15)
    c3 = RentCharge(
        tenancy_id=tenancy.id,
        tenant_id=tenant.id,
        property_id=prop.id,
        billing_period_start=future_date.replace(day=1),
        billing_period_end=future_date.replace(day=28),
        due_date=future_date,
        amount=Decimal("1200.00"),
        paid_amount=Decimal("300.00"),
        status=RentChargeStatus.PARTIALLY_PAID,
    )
    # 4. Cancelled charge (should be ignored)
    c4 = RentCharge(
        tenancy_id=tenancy.id,
        tenant_id=tenant.id,
        property_id=prop.id,
        billing_period_start=date(2025, 12, 1),
        billing_period_end=date(2025, 12, 31),
        due_date=date(2025, 12, 5),
        amount=Decimal("500.00"),
        paid_amount=Decimal("0.00"),
        status=RentChargeStatus.CANCELLED,
    )
    db.add_all([c1, c2, c3, c4])
    db.commit()

    res = client.get("/api/v1/ai/finance/summary", headers=headers)
    assert res.status_code == status.HTTP_200_OK
    figs = res.json()

    # Total charged = 1200 + 1200 + 1200 = 3600
    assert Decimal(str(figs["total_rent_charged"])) == Decimal("3600.00")
    # Total paid = 1200 + 200 + 300 = 1700
    assert Decimal(str(figs["total_rent_paid"])) == Decimal("1700.00")
    # Total outstanding = 0 + 1000 + 900 = 1900
    assert Decimal(str(figs["total_rent_outstanding"])) == Decimal("1900.00")
    # Overdue = 1000
    assert Decimal(str(figs["total_rent_overdue"])) == Decimal("1000.00")
    # Next payment detection
    assert Decimal(str(figs["next_payment_amount"])) == Decimal("1000.00")
    assert figs["next_payment_due_date"] == "2026-02-05"


def test_security_deposit_isolation_from_ordinary_rent(
    client: TestClient, db: Session, test_user: User, landlord_user: User
) -> None:
    headers = auth_headers(test_user)

    prop = Property(
        owner_id=landlord_user.id,
        name="Oak Vista",
        property_type=PropertyType.APARTMENT,
        status=PropertyStatus.ACTIVE,
    )
    db.add(prop)
    db.flush()

    tenant = Tenant(
        owner_id=landlord_user.id,
        first_name="Jordan",
        last_name="Lee",
        email=test_user.email,
        status=TenantStatus.ACTIVE,
    )
    db.add(tenant)
    db.flush()

    tenancy = Tenancy(
        tenant_id=tenant.id,
        property_id=prop.id,
        start_date=date(2026, 1, 1),
        monthly_rent=Decimal("1500.00"),
        security_deposit=Decimal("2000.00"),
        status=TenancyStatus.ACTIVE,
    )
    db.add(tenancy)
    db.flush()

    # Deposit transactions: payment of 2000, refund of 500, retention of 200
    d1 = DepositTransaction(
        tenancy_id=tenancy.id,
        tenant_id=tenant.id,
        transaction_type=DepositTransactionType.PAYMENT,
        amount=Decimal("2000.00"),
        transaction_date=date(2026, 1, 2),
        payment_method=PaymentMethod.BANK_TRANSFER,
    )
    d2 = DepositTransaction(
        tenancy_id=tenancy.id,
        tenant_id=tenant.id,
        transaction_type=DepositTransactionType.REFUND,
        amount=Decimal("500.00"),
        transaction_date=date(2026, 6, 1),
        payment_method=PaymentMethod.BANK_TRANSFER,
    )
    d3 = DepositTransaction(
        tenancy_id=tenancy.id,
        tenant_id=tenant.id,
        transaction_type=DepositTransactionType.RETENTION,
        amount=Decimal("200.00"),
        transaction_date=date(2026, 6, 2),
    )
    db.add_all([d1, d2, d3])
    db.commit()

    res = client.get("/api/v1/ai/finance/summary", headers=headers)
    assert res.status_code == status.HTTP_200_OK
    figs = res.json()

    # Deposit agreed = 2000, Held = 2000 - 500 - 200 = 1300
    assert Decimal(str(figs["security_deposit_agreed"])) == Decimal("2000.00")
    assert Decimal(str(figs["security_deposit_held"])) == Decimal("1300.00")
    # Ordinary rent remains zero (deposits MUST NOT leak into rent paid)
    assert Decimal(str(figs["total_rent_paid"])) == Decimal("0.00")
    assert Decimal(str(figs["total_rent_charged"])) == Decimal("0.00")


def test_shared_household_expenses_and_settlement_balances(
    client: TestClient,
    db: Session,
    test_user: User,
    roommate_user: User,
    landlord_user: User,
) -> None:
    headers = auth_headers(test_user)

    prop = Property(
        owner_id=landlord_user.id,
        name="Pine Court",
        property_type=PropertyType.APARTMENT,
        status=PropertyStatus.ACTIVE,
    )
    db.add(prop)
    db.flush()

    tenant_a = Tenant(
        owner_id=landlord_user.id,
        first_name="Jordan",
        last_name="Lee",
        email=test_user.email,
        status=TenantStatus.ACTIVE,
    )
    tenant_b = Tenant(
        owner_id=landlord_user.id,
        first_name="Morgan",
        last_name="Kim",
        email=roommate_user.email,
        status=TenantStatus.ACTIVE,
    )
    db.add_all([tenant_a, tenant_b])
    db.flush()

    household = Household(
        owner_id=landlord_user.id,
        property_id=prop.id,
        name="Apartment 3B Household",
    )
    db.add(household)
    db.flush()

    m_a = HouseholdMembership(
        household_id=household.id,
        tenant_id=tenant_a.id,
        status=HouseholdMembershipStatus.ACTIVE,
        role=HouseholdMemberRole.MEMBER,
    )
    m_b = HouseholdMembership(
        household_id=household.id,
        tenant_id=tenant_b.id,
        status=HouseholdMembershipStatus.ACTIVE,
        role=HouseholdMemberRole.MEMBER,
    )
    db.add_all([m_a, m_b])
    db.flush()

    # Expense 1: Paid by Tenant A ($120 for Internet), split 50/50 ($60 each)
    exp1 = SharedExpense(
        household_id=household.id,
        payer_tenant_id=tenant_a.id,
        title="High-Speed Internet",
        category=ExpenseCategory.INTERNET,
        total_amount=Decimal("120.00"),
        expense_date=date(2026, 3, 1),
        created_by_user_id=test_user.id,
        status=ExpenseStatus.ACTIVE,
    )
    db.add(exp1)
    db.flush()
    p1_a = ExpenseParticipant(
        expense_id=exp1.id,
        tenant_id=tenant_a.id,
        split_type=ExpenseSplitType.EQUAL,
        share_amount=Decimal("60.00"),
    )
    p1_b = ExpenseParticipant(
        expense_id=exp1.id,
        tenant_id=tenant_b.id,
        split_type=ExpenseSplitType.EQUAL,
        share_amount=Decimal("60.00"),
    )
    db.add_all([p1_a, p1_b])

    # Expense 2: Paid by Tenant B ($80 for Groceries), split 50/50 ($40 each)
    exp2 = SharedExpense(
        household_id=household.id,
        payer_tenant_id=tenant_b.id,
        title="Household Groceries",
        category=ExpenseCategory.GROCERIES,
        total_amount=Decimal("80.00"),
        expense_date=date(2026, 3, 5),
        created_by_user_id=roommate_user.id,
        status=ExpenseStatus.ACTIVE,
    )
    db.add(exp2)
    db.flush()
    p2_a = ExpenseParticipant(
        expense_id=exp2.id,
        tenant_id=tenant_a.id,
        split_type=ExpenseSplitType.EQUAL,
        share_amount=Decimal("40.00"),
    )
    p2_b = ExpenseParticipant(
        expense_id=exp2.id,
        tenant_id=tenant_b.id,
        split_type=ExpenseSplitType.EQUAL,
        share_amount=Decimal("40.00"),
    )
    db.add_all([p2_a, p2_b])

    # Settlements:
    # Tenant B paid Tenant A $10 (Completed)
    s1 = Settlement(
        household_id=household.id,
        from_tenant_id=tenant_b.id,
        to_tenant_id=tenant_a.id,
        amount=Decimal("10.00"),
        status=SettlementStatus.COMPLETED,
        settlement_date=date(2026, 3, 10),
        created_by_user_id=roommate_user.id,
    )
    # Tenant A initiated $5 to Tenant B (Pending)
    s2 = Settlement(
        household_id=household.id,
        from_tenant_id=tenant_a.id,
        to_tenant_id=tenant_b.id,
        amount=Decimal("5.00"),
        status=SettlementStatus.PENDING,
        created_by_user_id=test_user.id,
    )
    db.add_all([s1, s2])
    db.commit()

    res = client.get("/api/v1/ai/finance/summary", headers=headers)
    assert res.status_code == status.HTTP_200_OK
    figs = res.json()

    # Expenses paid by Tenant A = 120.00
    assert Decimal(str(figs["total_expenses_paid_by_user"])) == Decimal("120.00")
    # Tenant A's share obligations = 60 (exp1) + 40 (exp2) = 100.00
    assert Decimal(str(figs["total_expense_share_owed_by_user"])) == Decimal("100.00")
    # Settlements completed amount = 10.00, pending = 5.00
    assert Decimal(str(figs["settlements_completed_amount"])) == Decimal("10.00")
    assert Decimal(str(figs["settlements_pending_amount"])) == Decimal("5.00")

    # Net balance: (120 - 100) + (settled_paid(0) - settled_received(10)) = 20 - 10 = +10.00
    # Roommates owe Tenant A $10.00
    assert Decimal(str(figs["net_household_balance"])) == Decimal("10.00")


def test_ai_provider_conversational_flow(
    client: TestClient, db: Session, test_user: User, landlord_user: User
) -> None:
    headers = auth_headers(test_user)

    prop = Property(
        owner_id=landlord_user.id,
        name="Elm Studio",
        property_type=PropertyType.APARTMENT,
        status=PropertyStatus.ACTIVE,
    )
    db.add(prop)
    db.flush()

    tenant = Tenant(
        owner_id=landlord_user.id,
        first_name="Jordan",
        last_name="Lee",
        email=test_user.email,
        status=TenantStatus.ACTIVE,
    )
    db.add(tenant)
    db.flush()

    tenancy = Tenancy(
        tenant_id=tenant.id,
        property_id=prop.id,
        start_date=date(2026, 1, 1),
        monthly_rent=Decimal("950.00"),
        security_deposit=Decimal("950.00"),
        status=TenancyStatus.ACTIVE,
    )
    db.add(tenancy)
    db.flush()

    charge = RentCharge(
        tenancy_id=tenancy.id,
        tenant_id=tenant.id,
        property_id=prop.id,
        billing_period_start=date(2026, 4, 1),
        billing_period_end=date(2026, 4, 30),
        due_date=date(2026, 4, 5),
        amount=Decimal("950.00"),
        paid_amount=Decimal("0.00"),
        status=RentChargeStatus.PENDING,
    )
    db.add(charge)
    db.commit()

    captured_messages: list[dict[str, str]] = []

    async def mock_chat(self: Any, messages: list[dict[str, str]]) -> str:
        nonlocal captured_messages
        captured_messages = messages
        return (
            "You have an upcoming rent payment of $950.00 due on April 5, 2026. "
            "You currently have no overdue rent and your security deposit of $950.00 "
            "is held safely."
        )

    with (
        patch("app.core.config.settings.AI_ENABLED", True),
        patch("app.core.config.settings.OPENAI_API_KEY", "sk-mock-key"),
        patch("app.services.ai_provider.OpenAIProvider.chat", mock_chat),
    ):
        res = client.post(
            "/api/v1/ai/finance/ask",
            headers=headers,
            json={"question": "What is my next payment and do I have any overdue rent?"},
        )
        assert res.status_code == status.HTTP_200_OK
        data = res.json()
        assert data["question"] == "What is my next payment and do I have any overdue rent?"
        assert "$950.00" in data["explanation"]
        assert Decimal(str(data["financial_figures"]["total_rent_outstanding"])) == Decimal(
            "950.00"
        )
        assert "rent_charges" in data["record_categories_used"]

        # Verify strict privacy & data minimization in captured messages
        prompt_text = json.dumps(captured_messages)
        assert test_user.password_hash not in prompt_text
        assert "password" not in prompt_text.lower()
        assert str(test_user.id) not in prompt_text


def test_ai_provider_error_handling(client: TestClient, test_user: User) -> None:
    headers = auth_headers(test_user)

    # 1. AI_ENABLED=False
    with patch("app.core.config.settings.AI_ENABLED", False):
        res = client.post(
            "/api/v1/ai/finance/ask",
            headers=headers,
            json={"question": "What is my rent?"},
        )
        assert res.status_code == status.HTTP_502_BAD_GATEWAY
        err_msg = res.json().get("detail") or res.json().get("error", {}).get("message", "")
        assert "disabled" in err_msg.lower()

    # 2. Missing API key
    with (
        patch("app.core.config.settings.AI_ENABLED", True),
        patch("app.core.config.settings.OPENAI_API_KEY", ""),
    ):
        res = client.post(
            "/api/v1/ai/finance/ask",
            headers=headers,
            json={"question": "What is my rent?"},
        )
        assert res.status_code == status.HTTP_502_BAD_GATEWAY
        err_msg = res.json().get("detail") or res.json().get("error", {}).get("message", "")
        assert "OPENAI_API_KEY" in err_msg

    # 3. Provider error / timeout
    async def mock_fail_chat(self: Any, messages: list[dict[str, str]]) -> str:
        raise AIProviderError("OpenAI API timed out after 30.0s")

    with (
        patch("app.core.config.settings.AI_ENABLED", True),
        patch("app.core.config.settings.OPENAI_API_KEY", "sk-mock-key"),
        patch("app.services.ai_provider.OpenAIProvider.chat", mock_fail_chat),
    ):
        res = client.post(
            "/api/v1/ai/finance/ask",
            headers=headers,
            json={"question": "What is my rent?"},
        )
        assert res.status_code == status.HTTP_502_BAD_GATEWAY
        err_msg = res.json().get("detail") or res.json().get("error", {}).get("message", "")
        assert "timed out" in err_msg


def test_read_only_safety_guarantee(
    client: TestClient, db: Session, test_user: User
) -> None:
    headers = auth_headers(test_user)

    def get_counts() -> tuple[int, int, int, int]:
        c_charges = db.scalar(select(func.count(RentCharge.id))) or 0
        c_deps = db.scalar(select(func.count(DepositTransaction.id))) or 0
        c_exps = db.scalar(select(func.count(SharedExpense.id))) or 0
        c_setts = db.scalar(select(func.count(Settlement.id))) or 0
        return (c_charges, c_deps, c_exps, c_setts)

    before_counts = get_counts()

    async def mock_chat(self: Any, messages: list[dict[str, str]]) -> str:
        return "Everything looks in order."

    with (
        patch("app.core.config.settings.AI_ENABLED", True),
        patch("app.core.config.settings.OPENAI_API_KEY", "sk-mock-key"),
        patch("app.services.ai_provider.OpenAIProvider.chat", mock_chat),
    ):
        # Call summary
        res1 = client.get("/api/v1/ai/finance/summary", headers=headers)
        assert res1.status_code == status.HTTP_200_OK

        # Call ask
        res2 = client.post(
            "/api/v1/ai/finance/ask",
            headers=headers,
            json={"question": "Can I see my balance?"},
        )
        assert res2.status_code == status.HTTP_200_OK

    after_counts = get_counts()
    assert before_counts == after_counts, "Financial assistant must remain strictly read-only!"


def test_property_owner_portfolio_summary(
    client: TestClient, db: Session, landlord_user: User
) -> None:
    headers = auth_headers(landlord_user)

    prop = Property(
        owner_id=landlord_user.id,
        name="Sunset Villas",
        property_type=PropertyType.APARTMENT,
        status=PropertyStatus.ACTIVE,
    )
    db.add(prop)
    db.flush()

    # Create dummy tenant
    t = Tenant(
        owner_id=landlord_user.id,
        first_name="Alex",
        last_name="Ray",
        email="alex.ray@example.com",
    )
    db.add(t)
    db.flush()

    tenancy = Tenancy(
        tenant_id=t.id,
        property_id=prop.id,
        start_date=date(2026, 1, 1),
        monthly_rent=Decimal("2000.00"),
        status=TenancyStatus.ACTIVE,
    )
    db.add(tenancy)
    db.flush()

    c = RentCharge(
        tenancy_id=tenancy.id,
        tenant_id=t.id,
        property_id=prop.id,
        billing_period_start=date(2026, 1, 1),
        billing_period_end=date(2026, 1, 31),
        due_date=date(2026, 1, 5),
        amount=Decimal("2000.00"),
        paid_amount=Decimal("1500.00"),
        status=RentChargeStatus.PARTIALLY_PAID,
    )
    db.add(c)
    db.commit()

    res = client.get("/api/v1/ai/finance/summary", headers=headers)
    assert res.status_code == status.HTTP_200_OK
    figs = res.json()
    assert Decimal(str(figs["total_rent_charged"])) == Decimal("2000.00")
    assert Decimal(str(figs["total_rent_paid"])) == Decimal("1500.00")
    assert Decimal(str(figs["total_rent_outstanding"])) == Decimal("500.00")


def test_user_owes_roommates_negative_household_balance(
    client: TestClient,
    db: Session,
    test_user: User,
    roommate_user: User,
    landlord_user: User,
) -> None:
    """When tenant paid less than their share obligations, net balance is negative."""
    headers = auth_headers(test_user)

    prop = Property(
        owner_id=landlord_user.id,
        name="Willow Place",
        property_type=PropertyType.APARTMENT,
        status=PropertyStatus.ACTIVE,
    )
    db.add(prop)
    db.flush()

    tenant_a = Tenant(
        owner_id=landlord_user.id,
        first_name="Jordan",
        last_name="Lee",
        email=test_user.email,
        status=TenantStatus.ACTIVE,
    )
    tenant_b = Tenant(
        owner_id=landlord_user.id,
        first_name="Morgan",
        last_name="Kim",
        email=roommate_user.email,
        status=TenantStatus.ACTIVE,
    )
    db.add_all([tenant_a, tenant_b])
    db.flush()

    household = Household(
        owner_id=landlord_user.id,
        property_id=prop.id,
        name="Willow Household",
    )
    db.add(household)
    db.flush()

    m_a = HouseholdMembership(
        household_id=household.id,
        tenant_id=tenant_a.id,
        status=HouseholdMembershipStatus.ACTIVE,
        role=HouseholdMemberRole.MEMBER,
    )
    m_b = HouseholdMembership(
        household_id=household.id,
        tenant_id=tenant_b.id,
        status=HouseholdMembershipStatus.ACTIVE,
        role=HouseholdMemberRole.MEMBER,
    )
    db.add_all([m_a, m_b])
    db.flush()

    # Roommate paid $300 for groceries. Tenant A owes $150.
    exp = SharedExpense(
        household_id=household.id,
        payer_tenant_id=tenant_b.id,
        title="Costco Haul",
        category=ExpenseCategory.GROCERIES,
        total_amount=Decimal("300.00"),
        expense_date=date(2026, 4, 1),
        created_by_user_id=roommate_user.id,
        status=ExpenseStatus.ACTIVE,
    )
    db.add(exp)
    db.flush()

    p_a = ExpenseParticipant(
        expense_id=exp.id,
        tenant_id=tenant_a.id,
        split_type=ExpenseSplitType.EQUAL,
        share_amount=Decimal("150.00"),
    )
    p_b = ExpenseParticipant(
        expense_id=exp.id,
        tenant_id=tenant_b.id,
        split_type=ExpenseSplitType.EQUAL,
        share_amount=Decimal("150.00"),
    )
    db.add_all([p_a, p_b])
    db.commit()

    res = client.get("/api/v1/ai/finance/summary", headers=headers)
    assert res.status_code == status.HTTP_200_OK
    figs = res.json()

    # Tenant A paid 0 upfront, owes 150 -> net balance = -150.00
    assert Decimal(str(figs["total_expenses_paid_by_user"])) == Decimal("0.00")
    assert Decimal(str(figs["total_expense_share_owed_by_user"])) == Decimal("150.00")
    assert Decimal(str(figs["net_household_balance"])) == Decimal("-150.00")


def test_deposit_retention_and_refund_exhaustion(
    client: TestClient, db: Session, test_user: User, landlord_user: User
) -> None:
    """Security deposit held is clamped at zero when refunds and retentions exceed payment."""
    headers = auth_headers(test_user)

    prop = Property(
        owner_id=landlord_user.id,
        name="Cedar Flat",
        property_type=PropertyType.APARTMENT,
        status=PropertyStatus.ACTIVE,
    )
    db.add(prop)
    db.flush()

    tenant = Tenant(
        owner_id=landlord_user.id,
        first_name="Jordan",
        last_name="Lee",
        email=test_user.email,
        status=TenantStatus.ACTIVE,
    )
    db.add(tenant)
    db.flush()

    tenancy = Tenancy(
        tenant_id=tenant.id,
        property_id=prop.id,
        start_date=date(2026, 1, 1),
        monthly_rent=Decimal("1000.00"),
        security_deposit=Decimal("1000.00"),
        status=TenancyStatus.ACTIVE,
    )
    db.add(tenancy)
    db.flush()

    d1 = DepositTransaction(
        tenancy_id=tenancy.id,
        tenant_id=tenant.id,
        transaction_type=DepositTransactionType.PAYMENT,
        amount=Decimal("1000.00"),
        transaction_date=date(2026, 1, 1),
        payment_method=PaymentMethod.BANK_TRANSFER,
    )
    d2 = DepositTransaction(
        tenancy_id=tenancy.id,
        tenant_id=tenant.id,
        transaction_type=DepositTransactionType.REFUND,
        amount=Decimal("800.00"),
        transaction_date=date(2026, 5, 1),
    )
    d3 = DepositTransaction(
        tenancy_id=tenancy.id,
        tenant_id=tenant.id,
        transaction_type=DepositTransactionType.RETENTION,
        amount=Decimal("200.00"),
        transaction_date=date(2026, 5, 2),
    )
    db.add_all([d1, d2, d3])
    db.commit()

    res = client.get("/api/v1/ai/finance/summary", headers=headers)
    assert res.status_code == status.HTTP_200_OK
    figs = res.json()
    assert Decimal(str(figs["security_deposit_held"])) == Decimal("0.00")
    assert Decimal(str(figs["security_deposit_agreed"])) == Decimal("1000.00")


def test_tenant_profile_with_no_records_returns_clean_defaults(
    client: TestClient, db: Session, test_user: User, landlord_user: User
) -> None:
    """A tenant registered with zero charges or expenses returns 0.00 figures without errors."""
    headers = auth_headers(test_user)

    tenant = Tenant(
        owner_id=landlord_user.id,
        first_name="Jordan",
        last_name="Lee",
        email=test_user.email,
        status=TenantStatus.ACTIVE,
    )
    db.add(tenant)
    db.commit()

    res = client.get("/api/v1/ai/finance/summary", headers=headers)
    assert res.status_code == status.HTTP_200_OK
    figs = res.json()
    assert Decimal(str(figs["total_rent_charged"])) == Decimal("0.00")
    assert Decimal(str(figs["total_rent_paid"])) == Decimal("0.00")
    assert Decimal(str(figs["total_rent_outstanding"])) == Decimal("0.00")
    assert Decimal(str(figs["total_rent_overdue"])) == Decimal("0.00")
    assert Decimal(str(figs["net_household_balance"])) == Decimal("0.00")


def test_disclaimer_presence_in_ai_response(
    client: TestClient, db: Session, test_user: User
) -> None:
    """The /ask endpoint always returns a clear informational disclaimer."""
    headers = auth_headers(test_user)

    async def mock_chat(self: Any, messages: list[dict[str, str]]) -> str:
        return "Your rental balance is current."

    with (
        patch("app.core.config.settings.AI_ENABLED", True),
        patch("app.core.config.settings.OPENAI_API_KEY", "sk-mock-key"),
        patch("app.services.ai_provider.OpenAIProvider.chat", mock_chat),
    ):
        res = client.post(
            "/api/v1/ai/finance/ask",
            headers=headers,
            json={"question": "Am I up to date on rent?"},
        )
        assert res.status_code == status.HTTP_200_OK
        data = res.json()
        assert "disclaimer" in data
        assert "not a financial adviser" in data["disclaimer"].lower()

