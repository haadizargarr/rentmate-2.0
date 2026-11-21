"""Targeted regression tests for Phase 15.7 Financial Bug Fixes (BUG-18 through BUG-24)."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

import pytest
from app.core.tokens import create_access_token
from app.models import (
    DepositTransactionType,
    Payment,
    PaymentMethod,
    PaymentStatus,
    Property,
    Tenancy,
    TenancyStatus,
    Tenant,
    User,
)
from app.schemas.finance import DepositTransactionCreate
from app.services import finance_service
from app.services.errors import DomainError
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def auth_headers(user: User) -> dict[str, str]:
    token = create_access_token(str(user.id))
    return {"Authorization": f"Bearer {token}"}


class TestFinancialQABugs:
    def test_bug_21_list_payments_filters_by_property_id(
        self,
        client: TestClient,
        db: Session,
        owner_user: User,
        owner_with_property: tuple[User, Property],
    ) -> None:
        """BUG-21: list_payments must honor property_id filtering."""
        _, prop1 = owner_with_property

        # Create second property
        prop2 = Property(
            owner_id=owner_user.id,
            name="Property Two for Payment Filter Test",
            address="456 Secondary Road",
            city="Metropolis",
            state="State",
            postal_code="123456",
        )
        db.add(prop2)
        db.commit()
        db.refresh(prop2)

        # Create tenant
        tenant = Tenant(
            owner_id=owner_user.id,
            first_name="PayFilter",
            last_name="Tester",
            email=f"payfilter_{uuid.uuid4().hex[:6]}@example.com",
            phone="+919876543299",
        )
        db.add(tenant)
        db.commit()
        db.refresh(tenant)

        # Create tenancy on prop1
        tenancy1 = Tenancy(
            property_id=prop1.id,
            tenant_id=tenant.id,
            start_date=date(2026, 1, 1),
            monthly_rent=Decimal("15000.00"),
            security_deposit=Decimal("30000.00"),
            status=TenancyStatus.ACTIVE,
        )
        # Create tenancy on prop2
        tenancy2 = Tenancy(
            property_id=prop2.id,
            tenant_id=tenant.id,
            start_date=date(2026, 1, 1),
            monthly_rent=Decimal("20000.00"),
            security_deposit=Decimal("40000.00"),
            status=TenancyStatus.ACTIVE,
        )
        db.add_all([tenancy1, tenancy2])
        db.commit()
        db.refresh(tenancy1)
        db.refresh(tenancy2)

        # Create payments on each tenancy
        p1 = Payment(
            tenancy_id=tenancy1.id,
            tenant_id=tenant.id,
            amount=Decimal("15000.00"),
            payment_date=date(2026, 1, 5),
            payment_method=PaymentMethod.ONLINE,
            status=PaymentStatus.COMPLETED,
            reference_number=f"PAY1_{uuid.uuid4().hex[:8]}",
            receipt_number=f"RCP1_{uuid.uuid4().hex[:8]}",
        )
        p2 = Payment(
            tenancy_id=tenancy2.id,
            tenant_id=tenant.id,
            amount=Decimal("20000.00"),
            payment_date=date(2026, 1, 6),
            payment_method=PaymentMethod.BANK_TRANSFER,
            status=PaymentStatus.COMPLETED,
            reference_number=f"PAY2_{uuid.uuid4().hex[:8]}",
            receipt_number=f"RCP2_{uuid.uuid4().hex[:8]}",
        )
        db.add_all([p1, p2])
        db.commit()

        # Query payments with property_id=prop1.id
        payments_prop1, total1 = finance_service.list_payments(
            db, owner_user, property_id=prop1.id
        )
        assert any(p.id == p1.id for p in payments_prop1)
        assert not any(p.id == p2.id for p in payments_prop1)

        # Query payments with property_id=prop2.id
        payments_prop2, total2 = finance_service.list_payments(
            db, owner_user, property_id=prop2.id
        )
        assert any(p.id == p2.id for p in payments_prop2)
        assert not any(p.id == p1.id for p in payments_prop2)

    def test_bug_22_deposit_excess_refund_and_retention_validation(
        self,
        db: Session,
        owner_user: User,
        owner_with_property: tuple[User, Property],
    ) -> None:
        """Verify record_deposit_transaction rejects refund/retention exceeding current_held."""
        _, prop = owner_with_property

        tenant = Tenant(
            owner_id=owner_user.id,
            first_name="DepRefund",
            last_name="Tester",
            email=f"deprefund_{uuid.uuid4().hex[:6]}@example.com",
            phone="+919876543298",
        )
        db.add(tenant)
        db.commit()
        db.refresh(tenant)

        tenancy = Tenancy(
            property_id=prop.id,
            tenant_id=tenant.id,
            start_date=date(2026, 1, 1),
            monthly_rent=Decimal("12000.00"),
            security_deposit=Decimal("24000.00"),
            status=TenancyStatus.ACTIVE,
        )
        db.add(tenancy)
        db.commit()
        db.refresh(tenancy)

        # 1. Attempting refund when 0 has been paid must fail
        with pytest.raises(DomainError) as exc_info:
            finance_service.record_deposit_transaction(
                db,
                owner_user,
                DepositTransactionCreate(
                    tenancy_id=tenancy.id,
                    transaction_type=DepositTransactionType.REFUND,
                    amount=Decimal("5000.00"),
                    transaction_date=date(2026, 1, 10),
                    payment_method=PaymentMethod.BANK_TRANSFER,
                ),
            )
        assert "currently held security deposit is only" in str(exc_info.value)

        # 2. Pay 10000 in deposit
        finance_service.record_deposit_transaction(
            db,
            owner_user,
            DepositTransactionCreate(
                tenancy_id=tenancy.id,
                transaction_type=DepositTransactionType.PAYMENT,
                amount=Decimal("10000.00"),
                transaction_date=date(2026, 1, 10),
                payment_method=PaymentMethod.BANK_TRANSFER,
            ),
        )

        # 3. Refunding 15000 (exceeding 10000) must fail
        with pytest.raises(DomainError) as exc_info2:
            finance_service.record_deposit_transaction(
                db,
                owner_user,
                DepositTransactionCreate(
                    tenancy_id=tenancy.id,
                    transaction_type=DepositTransactionType.REFUND,
                    amount=Decimal("15000.00"),
                    transaction_date=date(2026, 1, 11),
                    payment_method=PaymentMethod.BANK_TRANSFER,
                ),
            )
        assert "currently held security deposit is only" in str(exc_info2.value)

        # 4. Refunding 4000 must succeed
        tx_ref = finance_service.record_deposit_transaction(
            db,
            owner_user,
            DepositTransactionCreate(
                tenancy_id=tenancy.id,
                transaction_type=DepositTransactionType.REFUND,
                amount=Decimal("4000.00"),
                transaction_date=date(2026, 1, 12),
                payment_method=PaymentMethod.BANK_TRANSFER,
            ),
        )
        assert tx_ref.amount == Decimal("4000.00")

        # 5. Now held is 6000. Retaining 7000 must fail
        with pytest.raises(DomainError) as exc_info3:
            finance_service.record_deposit_transaction(
                db,
                owner_user,
                DepositTransactionCreate(
                    tenancy_id=tenancy.id,
                    transaction_type=DepositTransactionType.RETENTION,
                    amount=Decimal("7000.00"),
                    transaction_date=date(2026, 1, 13),
                    payment_method=PaymentMethod.BANK_TRANSFER,
                ),
            )
        assert "currently held security deposit is only" in str(exc_info3.value)

        # 6. Retaining 6000 must succeed
        tx_ret = finance_service.record_deposit_transaction(
            db,
            owner_user,
            DepositTransactionCreate(
                tenancy_id=tenancy.id,
                transaction_type=DepositTransactionType.RETENTION,
                amount=Decimal("6000.00"),
                transaction_date=date(2026, 1, 14),
                payment_method=PaymentMethod.BANK_TRANSFER,
            ),
        )
        assert tx_ret.amount == Decimal("6000.00")

        # Summary check
        summary = finance_service.get_deposit_summary(db, owner_user, tenancy.id)
        assert summary.current_held == Decimal("0.00")
        assert summary.total_received == Decimal("10000.00")
        assert summary.total_refunded == Decimal("4000.00")
        assert summary.total_retained == Decimal("6000.00")
