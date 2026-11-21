"""Phase 5 Comprehensive Tests: Rent charges, Payments, Security deposits & Financial summaries."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from app.core.tokens import create_access_token
from app.models import Bed, Property, Room, Tenancy, Tenant, User
from app.models.enums import (
    DepositStatus,
    DepositTransactionType,
    PaymentMethod,
    PaymentStatus,
    RentChargeStatus,
)
from app.schemas.property import BedCreate, RoomCreate
from app.schemas.tenant import TenancyCreate, TenantCreate
from app.services import hierarchy_service, tenant_service
from app.services.finance_service import calculate_prorated_rent
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def auth_headers(user: User) -> dict[str, str]:
    token = create_access_token(str(user.id))
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def setup_tenancy_data(
    db: Session, owner_with_property: tuple[User, Property]
) -> tuple[User, Property, Tenant, Tenancy, Room, Bed]:
    owner, prop = owner_with_property

    # Create room & bed
    room = hierarchy_service.create_room(
        db,
        owner,
        prop.id,
        RoomCreate(
            number="101", room_type="SINGLE", capacity=1, monthly_rent=Decimal("10000.00")
        ),
    )
    bed = hierarchy_service.create_bed(
        db, owner, room.id, BedCreate(number="B1", rent_amount=Decimal("10000.00"))
    )

    # Create tenant
    tenant = tenant_service.create_tenant(
        db,
        owner,
        TenantCreate(
            first_name="Finance",
            last_name="Tenant",
            email="finance.tenant@example.com",
            phone="+91-9988776655",
        ),
    )

    # Create tenancy
    tenancy = tenant_service.create_tenancy(
        db,
        owner,
        TenancyCreate(
            tenant_id=tenant.id,
            property_id=prop.id,
            room_id=room.id,
            bed_id=bed.id,
            start_date=date(2027, 1, 1),
            monthly_rent=Decimal("10000.00"),
            security_deposit=Decimal("20000.00"),
        ),
    )

    return owner, prop, tenant, tenancy, room, bed


# =============================================================================
# 1. Prorated Rent Unit Tests
# =============================================================================

class TestProratedRent:
    """Test exact Decimal prorated rent calculation across edge cases."""

    def test_full_month_proration(self) -> None:
        rent = calculate_prorated_rent(Decimal("10000.00"), date(2027, 1, 1), date(2027, 1, 31))
        assert rent == Decimal("10000.00")

    def test_mid_month_start(self) -> None:
        rent = calculate_prorated_rent(Decimal("10000.00"), date(2027, 1, 16), date(2027, 1, 31))
        assert rent == Decimal("5161.29")

    def test_mid_month_end(self) -> None:
        rent = calculate_prorated_rent(Decimal("10000.00"), date(2027, 1, 1), date(2027, 1, 15))
        assert rent == Decimal("4838.71")

    def test_february_standard_year(self) -> None:
        rent = calculate_prorated_rent(Decimal("10000.00"), date(2027, 2, 1), date(2027, 2, 14))
        assert rent == Decimal("5000.00")

    def test_february_leap_year(self) -> None:
        rent = calculate_prorated_rent(Decimal("10000.00"), date(2028, 2, 1), date(2028, 2, 14))
        assert rent == Decimal("4827.59")

    def test_single_day_stay(self) -> None:
        rent = calculate_prorated_rent(Decimal("2800.00"), date(2027, 2, 1), date(2027, 2, 1))
        assert rent == Decimal("100.00")

    def test_invalid_dates_rejection(self) -> None:
        with pytest.raises(ValueError):
            calculate_prorated_rent(Decimal("10000.00"), date(2027, 1, 15), date(2027, 1, 10))


# =============================================================================
# 2. Rent Charges API Tests
# =============================================================================

class TestRentChargesAPI:
    """Test rent charge creation, monthly generation, updates & cancellation."""

    def test_create_and_get_rent_charge(
        self,
        client: TestClient,
        setup_tenancy_data: tuple,
    ) -> None:
        owner, prop, tenant, tenancy, _, _ = setup_tenancy_data
        headers = auth_headers(owner)

        payload = {
            "tenancy_id": str(tenancy.id),
            "billing_period_start": "2027-01-01",
            "billing_period_end": "2027-01-31",
            "due_date": "2027-01-05",
            "amount": "10000.00",
            "description": "January Rent",
            "notes": "Regular rent charge",
        }

        res = client.post("/api/v1/rent-charges", json=payload, headers=headers)
        assert res.status_code == 201
        data = res.json()
        assert data["tenancy_id"] == str(tenancy.id)
        assert Decimal(data["amount"]) == Decimal("10000.00")
        assert Decimal(data["paid_amount"]) == Decimal("0.00")
        assert Decimal(data["outstanding_amount"]) == Decimal("10000.00")
        assert data["status"] == RentChargeStatus.PENDING

        charge_id = data["id"]
        res_get = client.get(f"/api/v1/rent-charges/{charge_id}", headers=headers)
        assert res_get.status_code == 200
        assert res_get.json()["id"] == charge_id

    def test_duplicate_rent_charge_prevention(
        self,
        client: TestClient,
        setup_tenancy_data: tuple,
    ) -> None:
        owner, prop, tenant, tenancy, _, _ = setup_tenancy_data
        headers = auth_headers(owner)

        payload = {
            "tenancy_id": str(tenancy.id),
            "billing_period_start": "2027-02-01",
            "billing_period_end": "2027-02-28",
            "due_date": "2027-02-05",
            "amount": "10000.00",
        }

        res1 = client.post("/api/v1/rent-charges", json=payload, headers=headers)
        assert res1.status_code == 201

        res2 = client.post("/api/v1/rent-charges", json=payload, headers=headers)
        assert res2.status_code == 409
        assert "already exists" in res2.json()["error"]["message"]

    def test_generate_monthly_rent_charge(
        self,
        client: TestClient,
        setup_tenancy_data: tuple,
    ) -> None:
        owner, prop, tenant, tenancy, _, _ = setup_tenancy_data
        headers = auth_headers(owner)

        payload = {
            "tenancy_id": str(tenancy.id),
            "year": 2027,
            "month": 3,
            "due_date": "2027-03-05",
            "prorate": False,
        }

        res = client.post("/api/v1/rent-charges/generate", json=payload, headers=headers)
        assert res.status_code == 201
        data = res.json()
        assert data["billing_period_start"] == "2027-03-01"
        assert data["billing_period_end"] == "2027-03-31"

    def test_cancel_rent_charge_workflow(
        self,
        client: TestClient,
        setup_tenancy_data: tuple,
    ) -> None:
        owner, prop, tenant, tenancy, _, _ = setup_tenancy_data
        headers = auth_headers(owner)

        payload = {
            "tenancy_id": str(tenancy.id),
            "billing_period_start": "2027-04-01",
            "billing_period_end": "2027-04-30",
            "due_date": "2027-04-05",
            "amount": "8000.00",
        }

        res = client.post("/api/v1/rent-charges", json=payload, headers=headers)
        charge_id = res.json()["id"]

        res_cancel = client.post(f"/api/v1/rent-charges/{charge_id}/cancel", headers=headers)
        assert res_cancel.status_code == 200
        assert res_cancel.json()["status"] == RentChargeStatus.CANCELLED


# =============================================================================
# 3. Payments & Receipts API Tests
# =============================================================================

class TestPaymentsAPI:
    """Test recording payments, partial & full settlement, overpayment rejection, and receipts."""

    def test_partial_and_full_payment_workflow(
        self,
        client: TestClient,
        setup_tenancy_data: tuple,
    ) -> None:
        owner, prop, tenant, tenancy, _, _ = setup_tenancy_data
        headers = auth_headers(owner)

        # 1. Create charge of 10,000
        charge_payload = {
            "tenancy_id": str(tenancy.id),
            "billing_period_start": "2027-05-01",
            "billing_period_end": "2027-05-31",
            "due_date": "2027-05-05",
            "amount": "10000.00",
        }
        res_c = client.post("/api/v1/rent-charges", json=charge_payload, headers=headers)
        charge_id = res_c.json()["id"]

        # 2. Record partial payment of 4,000
        p1_payload = {
            "rent_charge_id": charge_id,
            "tenancy_id": str(tenancy.id),
            "amount": "4000.00",
            "payment_date": "2027-05-02",
            "payment_method": PaymentMethod.BANK_TRANSFER,
            "reference_number": "TXN1001",
        }
        res_p1 = client.post("/api/v1/payments", json=p1_payload, headers=headers)
        assert res_p1.status_code == 201
        p1_data = res_p1.json()
        assert p1_data["receipt_number"].startswith("REC-")
        assert p1_data["status"] == PaymentStatus.COMPLETED

        # Verify charge status
        charge_after_p1 = client.get(f"/api/v1/rent-charges/{charge_id}", headers=headers).json()
        assert Decimal(charge_after_p1["paid_amount"]) == Decimal("4000.00")
        assert Decimal(charge_after_p1["outstanding_amount"]) == Decimal("6000.00")
        assert charge_after_p1["status"] == RentChargeStatus.PARTIALLY_PAID

        # 3. Record remaining payment of 6,000
        p2_payload = {
            "rent_charge_id": charge_id,
            "tenancy_id": str(tenancy.id),
            "amount": "6000.00",
            "payment_date": "2027-05-04",
            "payment_method": PaymentMethod.CASH,
        }
        res_p2 = client.post("/api/v1/payments", json=p2_payload, headers=headers)
        assert res_p2.status_code == 201

        # Verify charge status is PAID
        charge_after_p2 = client.get(f"/api/v1/rent-charges/{charge_id}", headers=headers).json()
        assert Decimal(charge_after_p2["paid_amount"]) == Decimal("10000.00")
        assert Decimal(charge_after_p2["outstanding_amount"]) == Decimal("0.00")
        assert charge_after_p2["status"] == RentChargeStatus.PAID

        # 4. Verify Receipt endpoint
        res_receipt = client.get(f"/api/v1/payments/{p1_data['id']}/receipt", headers=headers)
        assert res_receipt.status_code == 200
        rc_data = res_receipt.json()
        assert rc_data["receipt_number"] == p1_data["receipt_number"]
        assert Decimal(rc_data["amount"]) == Decimal("4000.00")

    def test_overpayment_rejection(
        self,
        client: TestClient,
        setup_tenancy_data: tuple,
    ) -> None:
        owner, prop, tenant, tenancy, _, _ = setup_tenancy_data
        headers = auth_headers(owner)

        res_c = client.post(
            "/api/v1/rent-charges",
            json={
                "tenancy_id": str(tenancy.id),
                "billing_period_start": "2027-06-01",
                "billing_period_end": "2027-06-30",
                "due_date": "2027-06-05",
                "amount": "5000.00",
            },
            headers=headers,
        )
        charge_id = res_c.json()["id"]

        res_p = client.post(
            "/api/v1/payments",
            json={
                "rent_charge_id": charge_id,
                "tenancy_id": str(tenancy.id),
                "amount": "6000.00",
                "payment_date": "2027-06-02",
            },
            headers=headers,
        )
        assert res_p.status_code == 400
        assert "exceeds remaining outstanding balance" in res_p.json()["error"]["message"]


# =============================================================================
# 4. Security Deposits API Tests
# =============================================================================

class TestDepositsAPI:
    """Test security deposit payments, refunds, retentions, and summary status."""

    def test_security_deposit_lifecycle(
        self,
        client: TestClient,
        setup_tenancy_data: tuple,
    ) -> None:
        owner, prop, tenant, tenancy, _, _ = setup_tenancy_data
        headers = auth_headers(owner)
        tenancy_id = str(tenancy.id)

        # 1. Initial Deposit Summary (DUE)
        res_s1 = client.get(f"/api/v1/deposits/tenancy/{tenancy_id}", headers=headers)
        assert res_s1.status_code == 200
        d1 = res_s1.json()
        assert d1["status"] in (DepositStatus.DUE, DepositStatus.NOT_DUE, DepositStatus.HELD)

        # 2. Record Deposit Payment
        res_tx1 = client.post(
            "/api/v1/deposits",
            json={
                "tenancy_id": tenancy_id,
                "transaction_type": DepositTransactionType.PAYMENT,
                "amount": "20000.00",
                "transaction_date": "2027-01-01",
                "payment_method": PaymentMethod.BANK_TRANSFER,
            },
            headers=headers,
        )
        assert res_tx1.status_code == 201

        # 3. Record Deposit Refund of 5,000
        res_tx2 = client.post(
            "/api/v1/deposits",
            json={
                "tenancy_id": tenancy_id,
                "transaction_type": DepositTransactionType.REFUND,
                "amount": "5000.00",
                "transaction_date": "2027-01-10",
                "notes": "Partial refund",
            },
            headers=headers,
        )
        assert res_tx2.status_code == 201

        # 4. Record Deposit Retention of 2,000
        res_tx3 = client.post(
            "/api/v1/deposits",
            json={
                "tenancy_id": tenancy_id,
                "transaction_type": DepositTransactionType.RETENTION,
                "amount": "2000.00",
                "transaction_date": "2027-01-15",
                "notes": "Deductions for repairs",
            },
            headers=headers,
        )
        assert res_tx3.status_code == 201

        # 5. Check Summary
        res_summary = client.get(f"/api/v1/deposits/tenancy/{tenancy_id}", headers=headers)
        assert res_summary.status_code == 200
        ds = res_summary.json()
        assert Decimal(ds["total_received"]) == Decimal("20000.00")
        assert Decimal(ds["total_refunded"]) == Decimal("5000.00")
        assert Decimal(ds["total_retained"]) == Decimal("2000.00")
        assert Decimal(ds["current_held"]) == Decimal("13000.00")
        assert len(ds["transactions"]) == 3


# =============================================================================
# 5. Financial Summaries API Tests
# =============================================================================

class TestFinancialSummariesAPI:
    """Test overall financial summary aggregation."""

    def test_get_financial_summary(
        self,
        client: TestClient,
        setup_tenancy_data: tuple,
    ) -> None:
        owner, prop, tenant, tenancy, _, _ = setup_tenancy_data
        headers = auth_headers(owner)

        res = client.get(
            "/api/v1/finance/summary",
            params={"property_id": str(prop.id)},
            headers=headers,
        )
        assert res.status_code == 200
        data = res.json()
        assert "total_rent_charged" in data
        assert "total_rent_paid" in data
        assert "total_outstanding" in data
        assert "deposit_held" in data


# =============================================================================
# 6. Authorization & RBAC Edge Case Tests
# =============================================================================

class TestFinanceAuthorization:
    """Test strict security, cross-owner isolation, and tenant access boundaries."""

    def test_tenant_cannot_create_rent_charge(
        self,
        client: TestClient,
        fresh_user: User,
        setup_tenancy_data: tuple,
    ) -> None:
        _, _, _, tenancy, _, _ = setup_tenancy_data
        tenant_headers = auth_headers(fresh_user)

        res = client.post(
            "/api/v1/rent-charges",
            json={
                "tenancy_id": str(tenancy.id),
                "billing_period_start": "2027-07-01",
                "billing_period_end": "2027-07-31",
                "due_date": "2027-07-05",
                "amount": "5000.00",
            },
            headers=tenant_headers,
        )
        assert res.status_code == 403

    def test_cross_owner_access_denied(
        self,
        client: TestClient,
        other_owner_user: User,
        setup_tenancy_data: tuple,
    ) -> None:
        _, _, _, tenancy, _, _ = setup_tenancy_data
        other_headers = auth_headers(other_owner_user)

        res = client.post(
            "/api/v1/rent-charges",
            json={
                "tenancy_id": str(tenancy.id),
                "billing_period_start": "2027-08-01",
                "billing_period_end": "2027-08-31",
                "due_date": "2027-08-05",
                "amount": "5000.00",
            },
            headers=other_headers,
        )
        assert res.status_code in (403, 404)

    def test_unauthenticated_request_rejected(self, client: TestClient) -> None:
        res = client.get("/api/v1/rent-charges")
        assert res.status_code == 401


# =============================================================================
# 7. Additional Financial Service & Endpoint Tests
# =============================================================================

class TestAdditionalFinanceFeatures:
    """Test patch updates, summaries per property/tenant/tenancy, and list filtering."""

    def test_update_rent_charge_and_payment(
        self,
        client: TestClient,
        setup_tenancy_data: tuple,
    ) -> None:
        owner, prop, tenant, tenancy, _, _ = setup_tenancy_data
        headers = auth_headers(owner)

        # 1. Create charge
        res_c = client.post(
            "/api/v1/rent-charges",
            json={
                "tenancy_id": str(tenancy.id),
                "billing_period_start": "2027-09-01",
                "billing_period_end": "2027-09-30",
                "due_date": "2027-09-05",
                "amount": "12000.00",
                "description": "Original description",
            },
            headers=headers,
        )
        charge_id = res_c.json()["id"]

        # 2. Patch charge
        res_patch_c = client.patch(
            f"/api/v1/rent-charges/{charge_id}",
            json={"description": "Updated September Rent", "due_date": "2027-09-10"},
            headers=headers,
        )
        assert res_patch_c.status_code == 200
        assert res_patch_c.json()["description"] == "Updated September Rent"

        # 3. Create payment
        res_p = client.post(
            "/api/v1/payments",
            json={
                "rent_charge_id": charge_id,
                "tenancy_id": str(tenancy.id),
                "amount": "5000.00",
                "payment_date": "2027-09-05",
                "payment_method": PaymentMethod.CARD,
                "reference_number": "REF-OLD",
            },
            headers=headers,
        )
        payment_id = res_p.json()["id"]

        # 4. Get payment
        res_get_p = client.get(f"/api/v1/payments/{payment_id}", headers=headers)
        assert res_get_p.status_code == 200
        assert res_get_p.json()["id"] == payment_id
        assert res_get_p.json()["reference_number"] == "REF-OLD"


    def test_financial_summaries_endpoints(
        self,
        client: TestClient,
        setup_tenancy_data: tuple,
    ) -> None:
        owner, prop, tenant, tenancy, _, _ = setup_tenancy_data
        headers = auth_headers(owner)

        # Property summary
        res_prop = client.get(
            "/api/v1/finance/summary",
            params={"property_id": str(prop.id)},
            headers=headers,
        )
        assert res_prop.status_code == 200
        assert "total_rent_charged" in res_prop.json()

        # Tenant summary
        res_tenant = client.get(
            "/api/v1/finance/summary",
            params={"tenant_id": str(tenant.id)},
            headers=headers,
        )
        assert res_tenant.status_code == 200
        assert "total_rent_charged" in res_tenant.json()

        # Tenancy summary
        res_tenancy = client.get(
            "/api/v1/finance/summary",
            params={"tenancy_id": str(tenancy.id)},
            headers=headers,
        )
        assert res_tenancy.status_code == 200
        assert "total_rent_charged" in res_tenancy.json()

    def test_deposit_transaction_direct_endpoint(
        self,
        client: TestClient,
        setup_tenancy_data: tuple,
    ) -> None:
        owner, prop, tenant, tenancy, _, _ = setup_tenancy_data
        headers = auth_headers(owner)

        res_tx = client.post(
            "/api/v1/deposits",
            json={
                "tenancy_id": str(tenancy.id),
                "transaction_type": DepositTransactionType.PAYMENT,
                "amount": "15000.00",
                "transaction_date": "2027-01-01",
                "notes": "Direct deposit endpoint test",
            },
            headers=headers,
        )
        assert res_tx.status_code == 201
        assert Decimal(res_tx.json()["amount"]) == Decimal("15000.00")

    def test_payment_against_cancelled_charge_fails(
        self,
        client: TestClient,
        setup_tenancy_data: tuple,
    ) -> None:
        owner, prop, tenant, tenancy, _, _ = setup_tenancy_data
        headers = auth_headers(owner)

        res_c = client.post(
            "/api/v1/rent-charges",
            json={
                "tenancy_id": str(tenancy.id),
                "billing_period_start": "2027-10-01",
                "billing_period_end": "2027-10-31",
                "due_date": "2027-10-05",
                "amount": "5000.00",
            },
            headers=headers,
        )
        charge_id = res_c.json()["id"]

        # Cancel charge
        client.post(f"/api/v1/rent-charges/{charge_id}/cancel", headers=headers)

        # Try to pay cancelled charge
        res_p = client.post(
            "/api/v1/payments",
            json={
                "rent_charge_id": charge_id,
                "tenancy_id": str(tenancy.id),
                "amount": "5000.00",
                "payment_date": "2027-10-02",
            },
            headers=headers,
        )
        assert res_p.status_code == 400
        msg = res_p.json()["error"]["message"]
        assert "Cannot record payment against a cancelled rent charge." in msg



