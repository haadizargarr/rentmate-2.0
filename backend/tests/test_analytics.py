"""Integration and regression tests for Analytics & Reporting API (/api/v1/analytics)."""

from __future__ import annotations

from datetime import date, timedelta

from app.core.tokens import create_access_token
from app.models import Property, User
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


def auth_headers(user: User) -> dict[str, str]:
    """Generate authorization header for a given user."""
    token = create_access_token(str(user.id))
    return {"Authorization": f"Bearer {token}"}


class TestAnalyticsEndpoints:
    def test_overview_endpoint_success(
        self, client: TestClient, owner_with_property: tuple[User, Property]
    ) -> None:
        owner, prop = owner_with_property
        headers = auth_headers(owner)

        res = client.get("/api/v1/analytics/overview", headers=headers)
        assert res.status_code == 200
        data = res.json()

        assert "total_properties" in data
        assert data["total_properties"] >= 1
        assert "total_capacity" in data
        assert "occupied_capacity" in data
        assert "vacant_capacity" in data
        assert "occupancy_rate" in data
        assert "active_tenancies" in data
        assert "rent_charged_period" in data
        assert "rent_collected_period" in data
        assert "outstanding_rent" in data
        assert "overdue_rent" in data
        assert "open_maintenance_requests" in data
        assert "total_active_documents" in data
        assert "reporting_period_start" in data
        assert "reporting_period_end" in data

    def test_financial_endpoint_success(
        self, client: TestClient, owner_with_property: tuple[User, Property]
    ) -> None:
        owner, prop = owner_with_property
        headers = auth_headers(owner)

        res = client.get("/api/v1/analytics/financial", headers=headers)
        assert res.status_code == 200
        data = res.json()

        assert "rent_charged" in data
        assert "payments_collected" in data
        assert "outstanding_balance" in data
        assert "overdue_balance" in data
        assert "deposits_held" in data
        assert "deposits_outstanding" in data
        assert "deposits_collected_period" in data
        assert "monthly_trends" in data
        assert "property_breakdown" in data
        assert isinstance(data["monthly_trends"], list)
        assert isinstance(data["property_breakdown"], list)

    def test_occupancy_endpoint_success(
        self, client: TestClient, owner_with_property: tuple[User, Property]
    ) -> None:
        owner, prop = owner_with_property
        headers = auth_headers(owner)

        res = client.get("/api/v1/analytics/occupancy", headers=headers)
        assert res.status_code == 200
        data = res.json()

        assert "total_capacity" in data
        assert "occupied_capacity" in data
        assert "vacant_capacity" in data
        assert "occupancy_rate" in data
        assert "active_tenancies" in data
        assert "upcoming_endings_30d" in data
        assert "new_tenancies_in_period" in data
        assert "ended_tenancies_in_period" in data
        assert "property_breakdown" in data

    def test_maintenance_endpoint_success(
        self, client: TestClient, owner_with_property: tuple[User, Property]
    ) -> None:
        owner, prop = owner_with_property
        headers = auth_headers(owner)

        res = client.get("/api/v1/analytics/maintenance", headers=headers)
        assert res.status_code == 200
        data = res.json()

        assert "total_requests_in_period" in data
        assert "open_requests" in data
        assert "resolved_requests_in_period" in data
        assert "by_status" in data
        assert "by_priority" in data
        assert "property_breakdown" in data
        assert isinstance(data["by_status"], list)
        assert isinstance(data["by_priority"], list)

    def test_properties_comparison_endpoint_success(
        self, client: TestClient, owner_with_property: tuple[User, Property]
    ) -> None:
        owner, prop = owner_with_property
        headers = auth_headers(owner)

        res = client.get("/api/v1/analytics/properties", headers=headers)
        assert res.status_code == 200
        data = res.json()

        assert "rows" in data
        assert "total_properties" in data
        assert data["total_properties"] >= 1
        assert len(data["rows"]) >= 1

        first_row = data["rows"][0]
        assert first_row["property_id"] == str(prop.id)
        assert first_row["property_name"] == prop.name
        assert "total_capacity" in first_row
        assert "occupied_capacity" in first_row
        assert "occupancy_rate" in first_row
        assert "rent_charged" in first_row
        assert "payments_collected" in first_row
        assert "outstanding_rent" in first_row

    def test_trends_endpoint_success(
        self, client: TestClient, owner_with_property: tuple[User, Property]
    ) -> None:
        owner, prop = owner_with_property
        headers = auth_headers(owner)

        res = client.get("/api/v1/analytics/trends", headers=headers)
        assert res.status_code == 200
        data = res.json()

        assert "monthly_financials" in data
        assert isinstance(data["monthly_financials"], list)
        assert "reporting_period_start" in data
        assert "reporting_period_end" in data

    def test_export_csv_endpoint_success(
        self, client: TestClient, owner_with_property: tuple[User, Property]
    ) -> None:
        owner, prop = owner_with_property
        headers = auth_headers(owner)

        res = client.get("/api/v1/analytics/export", headers=headers)
        assert res.status_code == 200
        assert "text/csv" in res.headers.get("content-type", "")
        assert "attachment; filename=" in res.headers.get("content-disposition", "")

        csv_text = res.text
        assert "Property ID,Property Name,Type,Currency" in csv_text
        assert prop.name in csv_text

    def test_manager_access_success(
        self, client: TestClient, manager_with_property: tuple[User, Property]
    ) -> None:
        manager, prop = manager_with_property
        headers = auth_headers(manager)

        res = client.get("/api/v1/analytics/overview", headers=headers)
        assert res.status_code == 200
        assert res.json()["total_properties"] == 1

    def test_tenant_role_forbidden_403(
        self, client: TestClient, fresh_user: User
    ) -> None:
        headers = auth_headers(fresh_user)

        res = client.get("/api/v1/analytics/overview", headers=headers)
        assert res.status_code == 403

        res_csv = client.get("/api/v1/analytics/export", headers=headers)
        assert res_csv.status_code == 403

    def test_unauthenticated_request_401(self, client: TestClient) -> None:
        res = client.get("/api/v1/analytics/overview")
        assert res.status_code == 401

    def test_date_range_filtering_success(
        self, client: TestClient, owner_with_property: tuple[User, Property]
    ) -> None:
        owner, prop = owner_with_property
        headers = auth_headers(owner)

        start = (date.today() - timedelta(days=60)).isoformat()
        end = date.today().isoformat()
        res = client.get(
            f"/api/v1/analytics/overview?start_date={start}&end_date={end}",
            headers=headers,
        )
        assert res.status_code == 200
        data = res.json()
        assert data["reporting_period_start"] == start
        assert data["reporting_period_end"] == end

    def test_date_range_start_after_end_rejected(
        self, client: TestClient, owner_with_property: tuple[User, Property]
    ) -> None:
        owner, prop = owner_with_property
        headers = auth_headers(owner)

        start = "2026-10-15"
        end = "2026-10-01"
        res = client.get(
            f"/api/v1/analytics/overview?start_date={start}&end_date={end}",
            headers=headers,
        )
        assert res.status_code == 400
        assert "start_date must not be after end_date" in res.json()["error"]["message"]

    def test_date_range_exceeding_5_years_rejected(
        self, client: TestClient, owner_with_property: tuple[User, Property]
    ) -> None:
        owner, prop = owner_with_property
        headers = auth_headers(owner)

        start = "2018-01-01"
        end = "2026-01-01"
        res = client.get(
            f"/api/v1/analytics/overview?start_date={start}&end_date={end}",
            headers=headers,
        )
        assert res.status_code == 400
        assert "cannot exceed 5 years" in res.json()["error"]["message"]

    def test_property_id_filter_success(
        self, client: TestClient, owner_with_property: tuple[User, Property]
    ) -> None:
        owner, prop = owner_with_property
        headers = auth_headers(owner)

        res = client.get(f"/api/v1/analytics/overview?property_id={prop.id}", headers=headers)
        assert res.status_code == 200
        assert res.json()["total_properties"] == 1

    def test_property_id_idor_rejection(
        self, client: TestClient, owner_user: User, other_owner_property: Property
    ) -> None:
        headers = auth_headers(owner_user)

        res = client.get(
            f"/api/v1/analytics/overview?property_id={other_owner_property.id}",
            headers=headers,
        )
        # Should be forbidden or not found to protect cross-tenant privacy
        assert res.status_code in (403, 404)

    def test_csv_sanitizes_formula_injection(
        self, db: Session, client: TestClient, owner_user: User
    ) -> None:
        # Create a property with a formula prefix
        malicious_prop = Property(
            owner_id=owner_user.id,
            name="=SUM(1,2)",
            property_type="APARTMENT",
            city="Delhi",
            state="Delhi",
            country="India",
            currency="INR",
        )
        db.add(malicious_prop)
        db.commit()

        headers = auth_headers(owner_user)
        res = client.get(
            f"/api/v1/analytics/export?property_id={malicious_prop.id}",
            headers=headers,
        )
        assert res.status_code == 200
        # The formula must be escaped with a single quote prefix
        assert "'=SUM(1,2)" in res.text
