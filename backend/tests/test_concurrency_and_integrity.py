"""Phase 16: Database Reliability, Concurrency & Financial Integrity Tests.

Verifies:
1. Concurrent deposit refunds cannot drive deposit balance negative.
2. Concurrent payments cannot overpay a rent charge beyond outstanding balance.
3. Transaction rollback preserves database state without partial commits.
"""

from __future__ import annotations

import concurrent.futures
from datetime import date, timedelta
from decimal import Decimal

import pytest
from app.core.security import hash_password
from app.models import (
    DepositTransaction,
    Property,
    PropertyType,
    RentCharge,
    Role,
    Tenancy,
    Tenant,
    User,
    UserRole,
    Workspace,
    WorkspaceMembership,
)
from app.models.enums import (
    DepositTransactionType,
    PaymentMethod,
    PropertyStatus,
    RentChargeStatus,
    TenancyStatus,
    TenantStatus,
    UserStatus,
)
from app.schemas.finance import DepositTransactionCreate, PaymentCreate
from app.services.errors import ValidationError
from app.services.finance_service import (
    get_deposit_summary,
    record_deposit_transaction,
    record_payment,
)
from sqlalchemy import select
from sqlalchemy.orm import Session


@pytest.fixture()
def concurrency_env(db: Session) -> dict:
    """Setup an owner, workspace, property, tenant, and tenancy."""
    owner_role = db.scalar(select(Role).where(Role.name == "property_owner"))

    owner = User(
        email="concurrency_owner@example.com",
        password_hash=hash_password("OwnerPass123!"),
        full_name="Concurrency Owner",
        is_active=True,
        is_verified=True,
        status=UserStatus.ACTIVE,
    )
    db.add(owner)
    db.flush()
    if owner_role:
        db.add(UserRole(user_id=owner.id, role_id=owner_role.id))

    ws = Workspace(
        name="Concurrency Workspace",
        slug="concurrency-ws",
        owner_id=owner.id,
        is_active=True,
    )
    db.add(ws)
    db.flush()
    db.add(WorkspaceMembership(workspace_id=ws.id, user_id=owner.id, role_name="property_owner"))

    prop = Property(
        workspace_id=ws.id,
        owner_id=owner.id,
        name="Concurrency Tower",
        property_type=PropertyType.APARTMENT,
        status=PropertyStatus.ACTIVE,
    )
    db.add(prop)
    db.flush()

    tenant = Tenant(
        workspace_id=ws.id,
        owner_id=owner.id,
        first_name="Concur",
        last_name="Renter",
        email="concur.renter@example.com",
        status=TenantStatus.ACTIVE,
    )
    db.add(tenant)
    db.flush()

    today = date.today()
    tenancy = Tenancy(
        tenant_id=tenant.id,
        property_id=prop.id,
        start_date=today - timedelta(days=60),
        end_date=today + timedelta(days=300),
        monthly_rent=Decimal("10000.00"),
        security_deposit=Decimal("20000.00"),
        status=TenancyStatus.ACTIVE,
    )
    db.add(tenancy)
    db.flush()

    # Initial Deposit: ₹20,000 paid and held
    initial_dep = DepositTransaction(
        tenancy_id=tenancy.id,
        tenant_id=tenant.id,
        transaction_type=DepositTransactionType.PAYMENT,
        amount=Decimal("20000.00"),
        transaction_date=today - timedelta(days=60),
        payment_method=PaymentMethod.ONLINE,
    )
    db.add(initial_dep)

    # Initial Rent Charge: ₹10,000
    rent_charge = RentCharge(
        tenancy_id=tenancy.id,
        tenant_id=tenant.id,
        property_id=prop.id,
        billing_period_start=today - timedelta(days=10),
        billing_period_end=today + timedelta(days=20),
        due_date=today + timedelta(days=15),
        amount=Decimal("10000.00"),
        paid_amount=Decimal("0.00"),
        status=RentChargeStatus.PENDING,
    )
    db.add(rent_charge)

    db.commit()

    from sqlalchemy.orm import sessionmaker
    session_factory = sessionmaker(bind=db.get_bind())

    return {
        "owner": owner,
        "tenancy": tenancy,
        "rent_charge": rent_charge,
        "session_factory": session_factory,
    }


def test_concurrent_deposit_refunds_prevent_negative_balance(concurrency_env: dict):
    """Attempt 8 concurrent refunds of ₹5,000 against a ₹20,000 deposit balance.

    Exactly 4 refunds must succeed (4 * 5,000 = 20,000).
    The remaining 4 must fail.
    The final held deposit balance must be exactly ₹0.00.
    """
    env = concurrency_env
    tenancy_id = env["tenancy"].id
    owner_id = env["owner"].id
    session_factory = env["session_factory"]

    def try_refund(thread_idx: int) -> bool:
        # Each thread gets its own independent database session
        session = session_factory()
        try:
            owner_user = session.get(User, owner_id)
            payload = DepositTransactionCreate(
                tenancy_id=tenancy_id,
                transaction_type=DepositTransactionType.REFUND,
                amount=Decimal("5000.00"),
                transaction_date=date.today(),
                payment_method=PaymentMethod.ONLINE,
                notes=f"Concurrent refund thread {thread_idx}",
            )
            record_deposit_transaction(session, owner_user, payload)
            return True
        except ValidationError:
            session.rollback()
            return False
        except Exception:
            session.rollback()
            return False
        finally:
            session.close()

    # Launch 8 concurrent threads
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
        results = list(executor.map(try_refund, range(8)))

    successes = sum(1 for r in results if r is True)
    failures = sum(1 for r in results if r is False)

    assert successes == 4, f"Expected exactly 4 successful refunds, got {successes}"
    assert failures == 4, f"Expected 4 rejected refund attempts, got {failures}"

    # Verify final balance is exactly zero
    verify_session = session_factory()
    try:
        owner_user = verify_session.get(User, owner_id)
        summary = get_deposit_summary(verify_session, owner_user, tenancy_id)
        assert summary.current_held == Decimal("0.00"), (
            f"Expected current_held to be 0.00, but got {summary.current_held}"
        )
        assert summary.total_refunded == Decimal("20000.00")
    finally:
        verify_session.close()


def test_concurrent_payment_overpayment_prevention(concurrency_env: dict):
    """Attempt concurrent payments of ₹4,000 against a ₹10,000 rent charge.

    Maximum 2 payments of ₹4,000 can succeed without exceeding ₹10,000.
    The 3rd attempt will either pay ₹2,000 or fail if requesting ₹4,000.
    Total paid must NEVER exceed ₹10,000.
    """
    env = concurrency_env
    tenancy_id = env["tenancy"].id
    charge_id = env["rent_charge"].id
    owner_id = env["owner"].id
    session_factory = env["session_factory"]

    def try_payment(thread_idx: int) -> bool:
        session = session_factory()
        try:
            owner_user = session.get(User, owner_id)
            payload = PaymentCreate(
                tenancy_id=tenancy_id,
                rent_charge_id=charge_id,
                amount=Decimal("4000.00"),
                payment_date=date.today(),
                payment_method=PaymentMethod.ONLINE,
                notes=f"Concurrent payment thread {thread_idx}",
            )
            record_payment(session, owner_user, payload)
            return True
        except ValidationError:
            session.rollback()
            return False
        except Exception:
            session.rollback()
            return False
        finally:
            session.close()

    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as executor:
        results = list(executor.map(try_payment, range(6)))

    successes = sum(1 for r in results if r is True)
    assert successes == 2, f"Expected 2 payments to succeed, got {successes}"

    verify_session = session_factory()
    try:
        charge = verify_session.get(RentCharge, charge_id)
        assert charge.paid_amount == Decimal("8000.00")
        assert charge.outstanding_amount == Decimal("2000.00")
        assert charge.status == RentChargeStatus.PARTIALLY_PAID
    finally:
        verify_session.close()


def test_transaction_rollback_integrity(concurrency_env: dict):
    """An unhandled error in a transaction causes a full rollback without leaving orphans."""
    env = concurrency_env
    session_factory = env["session_factory"]
    session = session_factory()
    try:
        tenancy_id = env["tenancy"].id
        tenant_id = env["tenancy"].tenant_id
        count_before = len(
            list(
                session.scalars(
                    select(DepositTransaction).where(
                        DepositTransaction.tenancy_id == tenancy_id
                    )
                ).all()
            )
        )

        try:
            # Stage a valid deposit transaction
            tx = DepositTransaction(
                tenancy_id=tenancy_id,
                tenant_id=tenant_id,
                transaction_type=DepositTransactionType.PAYMENT,
                amount=Decimal("5000.00"),
                transaction_date=date.today(),
                payment_method=PaymentMethod.ONLINE,
            )
            session.add(tx)
            session.flush()

            # Simulate unexpected failure
            raise RuntimeError("Simulated crash before commit")
        except RuntimeError:
            session.rollback()

        count_after = len(
            list(
                session.scalars(
                    select(DepositTransaction).where(
                        DepositTransaction.tenancy_id == tenancy_id
                    )
                ).all()
            )
        )
        assert count_before == count_after, "Rollback failed to restore previous state"
    finally:
        session.close()
