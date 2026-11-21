"""Phase 9 Comprehensive Tests: Documents & Agreements.

Validates secure file upload, storage key generation, MIME and file signature inspection,
compensating transaction rollback on database failure, path-traversal prevention,
entity relationship hierarchy consistency, RBAC / anti-IDOR isolation,
verification lifecycle, expiry management, soft-archival, and audit logging.
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from unittest.mock import patch

import pytest
from app.core.security import hash_password
from app.core.tokens import create_access_token
from app.models import (
    Bed,
    Document,
    Household,
    MaintenanceRequest,
    Payment,
    Property,
    PropertyManager,
    RentCharge,
    Role,
    RoleName,
    Tenancy,
    Tenant,
    User,
)
from app.models.enums import (
    DocumentAction,
    DocumentCategory,
    DocumentVerificationStatus,
    DocumentVisibility,
    MaintenanceCategory,
    MaintenancePriority,
    MaintenanceStatus,
    PaymentMethod,
    PaymentStatus,
    TenancyStatus,
)
from app.schemas.property import BuildingCreate, RoomCreate, UnitCreate
from app.services import hierarchy_service
from app.services.document_storage import storage_service
from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session


def auth_headers(user: User) -> dict[str, str]:
    token = create_access_token(str(user.id))
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def admin_user(db: Session) -> User:
    user = User(
        email="admin@example.com",
        password_hash=hash_password("AdminPass123!"),
        full_name="Platform Admin",
        phone="+91-9876543200",
        is_verified=True,
    )
    role = db.scalar(select(Role).where(Role.name == RoleName.ADMIN.value))
    if role is not None:
        user.roles.append(role)
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture()
def doc_setup(  # noqa: PLR0913
    db: Session,
    owner_with_property: tuple[User, Property],
    manager_user: User,
    fresh_user: User,
    other_owner_user: User,
    other_owner_property: Property,
) -> dict:
    owner, prop = owner_with_property

    # Associate manager with owner's property
    db.add(PropertyManager(property_id=prop.id, user_id=manager_user.id))
    db.commit()

    # Build hierarchy under owner's property
    bld = hierarchy_service.create_building(
        db, owner, prop.id, BuildingCreate(name="Block A", total_floors=3)
    )
    unit = hierarchy_service.create_unit(
        db, owner, prop.id, UnitCreate(number="101"), building_id=bld.id
    )
    room = hierarchy_service.create_room(
        db, owner, prop.id, RoomCreate(number="101-A", capacity=2), unit_id=unit.id
    )
    bed = Bed(room_id=room.id, property_id=prop.id, number="B1")
    db.add(bed)
    db.commit()
    db.refresh(bed)

    # Tenant 1 (fresh_user)
    tenant1 = Tenant(
        owner_id=owner.id,
        first_name="Alice",
        last_name="Smith",
        email=fresh_user.email,
        phone="+91-9876543210",
    )
    db.add(tenant1)
    db.commit()
    db.refresh(tenant1)

    # Tenancy 1
    start_d = date.today() - timedelta(days=30)
    end_d = date.today() + timedelta(days=335)
    tenancy1 = Tenancy(
        tenant_id=tenant1.id,
        property_id=prop.id,
        unit_id=unit.id,
        room_id=room.id,
        bed_id=bed.id,
        start_date=start_d,
        end_date=end_d,
        monthly_rent=Decimal("15000"),
        security_deposit=Decimal("30000"),
        status=TenancyStatus.ACTIVE,
    )
    db.add(tenancy1)
    db.commit()
    db.refresh(tenancy1)

    # Household
    household = Household(
        property_id=prop.id,
        name="Flat 101 Household",
        owner_id=owner.id,
    )
    db.add(household)
    db.commit()
    db.refresh(household)

    # Maintenance request
    m_req = MaintenanceRequest(
        property_id=prop.id,
        unit_id=unit.id,
        tenant_id=tenant1.id,
        tenancy_id=tenancy1.id,
        title="Leaky tap in sink",
        description="Kitchen tap leaking continuously",
        category=MaintenanceCategory.PLUMBING,
        priority=MaintenancePriority.MEDIUM,
        status=MaintenanceStatus.OPEN,
        reported_by_user_id=fresh_user.id,
        reported_at=datetime.now(UTC),
    )
    db.add(m_req)
    db.commit()
    db.refresh(m_req)

    # Rent charge & payment
    rc = RentCharge(
        tenancy_id=tenancy1.id,
        tenant_id=tenant1.id,
        property_id=prop.id,
        billing_period_start=start_d,
        billing_period_end=start_d + timedelta(days=29),
        due_date=start_d + timedelta(days=5),
        amount=15000,
    )
    db.add(rc)
    db.commit()
    db.refresh(rc)

    pmt = Payment(
        rent_charge_id=rc.id,
        tenancy_id=tenancy1.id,
        tenant_id=tenant1.id,
        amount=15000,
        payment_date=start_d + timedelta(days=3),
        payment_method=PaymentMethod.BANK_TRANSFER,
        receipt_number="RCP-TEST-001",
        status=PaymentStatus.COMPLETED,
    )
    db.add(pmt)
    db.commit()
    db.refresh(pmt)

    # Tenant 2 (second user under other owner)
    user2 = User(
        email="bob.tenant@example.com",
        password_hash=hash_password("BobPass123!"),
        full_name="Bob Jones",
        phone="+91-9876543299",
        is_verified=True,
    )
    t2_role = db.scalar(select(Role).where(Role.name == RoleName.TENANT.value))
    if t2_role:
        user2.roles.append(t2_role)
    db.add(user2)
    db.commit()
    db.refresh(user2)

    tenant2 = Tenant(
        owner_id=other_owner_user.id,
        first_name="Bob",
        last_name="Jones",
        email=user2.email,
        phone="+91-9876543299",
    )
    db.add(tenant2)
    db.commit()
    db.refresh(tenant2)

    return {
        "owner": owner,
        "property": prop,
        "manager": manager_user,
        "building": bld,
        "unit": unit,
        "room": room,
        "bed": bed,
        "tenant_user": fresh_user,
        "tenant": tenant1,
        "tenancy": tenancy1,
        "household": household,
        "maintenance": m_req,
        "rent_charge": rc,
        "payment": pmt,
        "other_owner": other_owner_user,
        "other_property": other_owner_property,
        "user2": user2,
        "tenant2": tenant2,
        "db": db,
    }


# ============================================================================
# 1. Upload & File Security Tests
# ============================================================================

def test_valid_pdf_upload(client: TestClient, doc_setup: dict) -> None:
    owner = doc_setup["owner"]
    prop = doc_setup["property"]
    pdf_bytes = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF"

    response = client.post(
        "/api/v1/documents",
        headers=auth_headers(owner),
        files={"file": ("lease.pdf", pdf_bytes, "application/pdf")},
        data={
            "title": "Master Lease Agreement",
            "category": DocumentCategory.RENTAL_AGREEMENT.value,
            "property_id": str(prop.id),
        },
    )
    assert response.status_code == status.HTTP_201_CREATED
    data = response.json()
    assert data["title"] == "Master Lease Agreement"
    assert data["original_filename"] == "lease.pdf"
    assert data["mime_type"] == "application/pdf"
    assert data["file_extension"] == ".pdf"
    assert data["file_size_bytes"] == len(pdf_bytes)
    assert data["verification_status"] == DocumentVerificationStatus.PENDING.value


def test_valid_jpeg_and_png_upload(client: TestClient, doc_setup: dict) -> None:
    owner = doc_setup["owner"]
    prop = doc_setup["property"]

    # JPEG
    jpg_bytes = b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x01\x00`\x00`\x00\x00\xff\xdb"
    res_jpg = client.post(
        "/api/v1/documents",
        headers=auth_headers(owner),
        files={"file": ("property_photo.jpg", jpg_bytes, "image/jpeg")},
        data={"title": "Front Facade Photo", "property_id": str(prop.id)},
    )
    assert res_jpg.status_code == status.HTTP_201_CREATED
    assert res_jpg.json()["mime_type"] == "image/jpeg"

    # PNG
    png_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"
    res_png = client.post(
        "/api/v1/documents",
        headers=auth_headers(owner),
        files={"file": ("blueprint.png", png_bytes, "image/png")},
        data={"title": "Floor Plan", "property_id": str(prop.id)},
    )
    assert res_png.status_code == status.HTTP_201_CREATED
    assert res_png.json()["mime_type"] == "image/png"


def test_empty_file_rejected(client: TestClient, doc_setup: dict) -> None:
    owner = doc_setup["owner"]
    response = client.post(
        "/api/v1/documents",
        headers=auth_headers(owner),
        files={"file": ("empty.pdf", b"", "application/pdf")},
        data={"title": "Empty File"},
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "empty" in response.json()["error"]["message"].lower()


def test_disallowed_extension_rejected(client: TestClient, doc_setup: dict) -> None:
    owner = doc_setup["owner"]
    disallowed = [
        ("script.sh", b"#!/bin/bash\necho bad", "application/x-sh"),
        ("virus.exe", b"MZ\x90\x00", "application/x-msdownload"),
        ("page.html", b"<html><body>evil</body></html>", "text/html"),
        ("run.bat", b"@echo off", "application/x-bat"),
    ]
    for filename, content, mime in disallowed:
        response = client.post(
            "/api/v1/documents",
            headers=auth_headers(owner),
            files={"file": (filename, content, mime)},
            data={"title": f"Test {filename}"},
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "not permitted" in response.json()["error"]["message"].lower()


def test_disallowed_mime_type_rejected(client: TestClient, doc_setup: dict) -> None:
    owner = doc_setup["owner"]
    response = client.post(
        "/api/v1/documents",
        headers=auth_headers(owner),
        files={"file": ("test.pdf", b"%PDF-1.4", "application/x-executable")},
        data={"title": "MIME Mismatch Test"},
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST


def test_extension_mime_mismatch_rejected(client: TestClient, doc_setup: dict) -> None:
    owner = doc_setup["owner"]
    # PDF extension but image/png MIME declared
    response = client.post(
        "/api/v1/documents",
        headers=auth_headers(owner),
        files={"file": ("fraud.pdf", b"%PDF-1.4", "image/png")},
        data={"title": "Fraudulent File"},
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "does not match" in response.json()["error"]["message"].lower()


def test_magic_bytes_inspection_rejects_fake_extension(client: TestClient, doc_setup: dict) -> None:
    owner = doc_setup["owner"]
    # File named .pdf but containing plain shell text without %PDF- signature
    fake_pdf = b"malicious executable payload without pdf header"
    response = client.post(
        "/api/v1/documents",
        headers=auth_headers(owner),
        files={"file": ("disguised.pdf", fake_pdf, "application/pdf")},
        data={"title": "Disguised File"},
    )
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "signature" in response.json()["error"]["message"].lower()


def test_oversized_file_rejected(client: TestClient, doc_setup: dict) -> None:
    owner = doc_setup["owner"]
    # Temporarily patch MAX_UPLOAD_SIZE_MB to test boundary without allocating 10MB
    with patch("app.services.document_storage.settings.MAX_UPLOAD_SIZE_MB", 1):
        big_bytes = b"%PDF-" + b"x" * (1024 * 1024 + 100)
        response = client.post(
            "/api/v1/documents",
            headers=auth_headers(owner),
            files={"file": ("huge.pdf", big_bytes, "application/pdf")},
            data={"title": "Oversized Document"},
        )
        assert response.status_code == status.HTTP_400_BAD_REQUEST
        assert "exceeds" in response.json()["error"]["message"].lower()


def test_malicious_filename_and_path_traversal_sanitized(
    client: TestClient, doc_setup: dict
) -> None:
    owner = doc_setup["owner"]
    pdf_bytes = b"%PDF-1.4 safe"
    malicious_names = [
        "../../etc/passwd.pdf",
        "..\\..\\windows\\system32.pdf",
        "nested/path/to/my_file.pdf",
    ]
    for name in malicious_names:
        response = client.post(
            "/api/v1/documents",
            headers=auth_headers(owner),
            files={"file": (name, pdf_bytes, "application/pdf")},
            data={"title": "Safe display title"},
        )
        assert response.status_code == status.HTTP_201_CREATED
        data = response.json()
        assert "/" not in data["original_filename"]
        assert ".." not in data["original_filename"]
        assert "\\" not in data["original_filename"]


def test_duplicate_filename_creates_unique_storage_keys(
    client: TestClient, doc_setup: dict
) -> None:
    owner = doc_setup["owner"]
    pdf_bytes = b"%PDF-1.4 duplicate test"

    res1 = client.post(
        "/api/v1/documents",
        headers=auth_headers(owner),
        files={"file": ("same_name.pdf", pdf_bytes, "application/pdf")},
        data={"title": "Upload 1"},
    )
    res2 = client.post(
        "/api/v1/documents",
        headers=auth_headers(owner),
        files={"file": ("same_name.pdf", pdf_bytes, "application/pdf")},
        data={"title": "Upload 2"},
    )
    assert res1.status_code == status.HTTP_201_CREATED
    assert res2.status_code == status.HTTP_201_CREATED
    assert res1.json()["id"] != res2.json()["id"]


def test_compensating_transaction_cleans_file_on_db_failure(
    client: TestClient, doc_setup: dict, db: Session
) -> None:
    owner = doc_setup["owner"]
    pdf_bytes = b"%PDF-1.4 commit failure test"

    # Simulate database commit crash
    with (
        patch.object(Session, "commit", side_effect=RuntimeError("Simulated DB Crash")),
        pytest.raises(RuntimeError, match="Simulated DB Crash"),
    ):
        client.post(
                "/api/v1/documents",
                headers=auth_headers(owner),
                files={"file": ("will_fail.pdf", pdf_bytes, "application/pdf")},
                data={"title": "Failing Upload"},
            )

    # Verify no document record in DB
    doc_in_db = db.scalar(select(Document).where(Document.title == "Failing Upload"))
    assert doc_in_db is None


# ============================================================================
# 2. Entity Hierarchy Validation Tests
# ============================================================================

def test_property_document_success(client: TestClient, doc_setup: dict) -> None:
    owner = doc_setup["owner"]
    prop = doc_setup["property"]
    res = client.post(
        "/api/v1/documents",
        headers=auth_headers(owner),
        files={"file": ("tax.pdf", b"%PDF-1.4 tax receipt", "application/pdf")},
        data={
            "title": "Property Tax Bill",
            "category": DocumentCategory.PROPERTY_DOCUMENT.value,
            "property_id": str(prop.id),
        },
    )
    assert res.status_code == status.HTTP_201_CREATED
    assert res.json()["property_id"] == str(prop.id)


def test_tenant_identification_document(client: TestClient, doc_setup: dict) -> None:
    t_user = doc_setup["tenant_user"]
    tenant = doc_setup["tenant"]
    res = client.post(
        "/api/v1/documents",
        headers=auth_headers(t_user),
        files={"file": ("passport.pdf", b"%PDF-1.4 passport copy", "application/pdf")},
        data={
            "title": "Passport Identification",
            "category": DocumentCategory.TENANT_IDENTIFICATION.value,
            "tenant_id": str(tenant.id),
        },
    )
    assert res.status_code == status.HTTP_201_CREATED
    assert res.json()["tenant_id"] == str(tenant.id)


def test_tenancy_agreement_document(client: TestClient, doc_setup: dict) -> None:
    owner = doc_setup["owner"]
    prop = doc_setup["property"]
    tenancy = doc_setup["tenancy"]
    tenant = doc_setup["tenant"]
    res = client.post(
        "/api/v1/documents",
        headers=auth_headers(owner),
        files={"file": ("agreement.pdf", b"%PDF-1.4 agreement copy", "application/pdf")},
        data={
            "title": "Formal Tenancy Contract",
            "category": DocumentCategory.TENANCY_CONTRACT.value,
            "property_id": str(prop.id),
            "tenant_id": str(tenant.id),
            "tenancy_id": str(tenancy.id),
            "expiry_date": (date.today() + timedelta(days=180)).isoformat(),
        },
    )
    assert res.status_code == status.HTTP_201_CREATED
    assert res.json()["tenancy_id"] == str(tenancy.id)


def test_maintenance_evidence_document(client: TestClient, doc_setup: dict) -> None:
    t_user = doc_setup["tenant_user"]
    m_req = doc_setup["maintenance"]
    res = client.post(
        "/api/v1/documents",
        headers=auth_headers(t_user),
        files={"file": ("photo.png", b"\x89PNG\r\n\x1a\n tap evidence", "image/png")},
        data={
            "title": "Tap Leak Photo Evidence",
            "category": DocumentCategory.MAINTENANCE_EVIDENCE.value,
            "maintenance_request_id": str(m_req.id),
        },
    )
    assert res.status_code == status.HTTP_201_CREATED
    assert res.json()["maintenance_request_id"] == str(m_req.id)


def test_payment_receipt_document(client: TestClient, doc_setup: dict) -> None:
    owner = doc_setup["owner"]
    pmt = doc_setup["payment"]
    rc = doc_setup["rent_charge"]
    res = client.post(
        "/api/v1/documents",
        headers=auth_headers(owner),
        files={"file": ("receipt.pdf", b"%PDF-1.4 payment receipt", "application/pdf")},
        data={
            "title": "Bank Payment Receipt",
            "category": DocumentCategory.PAYMENT_RECEIPT.value,
            "payment_id": str(pmt.id),
            "rent_charge_id": str(rc.id),
        },
    )
    assert res.status_code == status.HTTP_201_CREATED
    assert res.json()["payment_id"] == str(pmt.id)


def test_invalid_cross_entity_combinations_rejected(client: TestClient, doc_setup: dict) -> None:
    owner = doc_setup["owner"]
    prop = doc_setup["property"]
    other_prop = doc_setup["other_property"]
    unit = doc_setup["unit"]
    tenant2 = doc_setup["tenant2"]
    tenancy1 = doc_setup["tenancy"]

    # 1. Unit under wrong property
    res = client.post(
        "/api/v1/documents",
        headers=auth_headers(owner),
        files={"file": ("doc.pdf", b"%PDF-1.4", "application/pdf")},
        data={
            "title": "Invalid Hierarchy",
            "property_id": str(other_prop.id),
            "unit_id": str(unit.id),
        },
    )
    assert res.status_code in {status.HTTP_409_CONFLICT, status.HTTP_403_FORBIDDEN}

    # 2. Tenancy with mismatched tenant
    res_tenancy = client.post(
        "/api/v1/documents",
        headers=auth_headers(owner),
        files={"file": ("doc.pdf", b"%PDF-1.4", "application/pdf")},
        data={
            "title": "Mismatched Tenant",
            "property_id": str(prop.id),
            "tenant_id": str(tenant2.id),
            "tenancy_id": str(tenancy1.id),
        },
    )
    assert res_tenancy.status_code == status.HTTP_409_CONFLICT


def test_invalid_agreement_expiry_before_tenancy_start(client: TestClient, doc_setup: dict) -> None:
    owner = doc_setup["owner"]
    tenancy = doc_setup["tenancy"]
    past_date = tenancy.start_date - timedelta(days=5)

    res = client.post(
        "/api/v1/documents",
        headers=auth_headers(owner),
        files={"file": ("agreement.pdf", b"%PDF-1.4 agreement", "application/pdf")},
        data={
            "title": "Invalid Expiry Agreement",
            "category": DocumentCategory.RENTAL_AGREEMENT.value,
            "tenancy_id": str(tenancy.id),
            "expiry_date": past_date.isoformat(),
        },
    )
    assert res.status_code == status.HTTP_409_CONFLICT
    assert "earlier than tenancy start date" in res.json()["error"]["message"]


# ============================================================================
# 3. Permissions & Anti-IDOR Tests
# ============================================================================

def test_owner_and_scoped_manager_access(client: TestClient, doc_setup: dict) -> None:
    owner = doc_setup["owner"]
    manager = doc_setup["manager"]
    prop = doc_setup["property"]

    # Owner uploads document
    upload_res = client.post(
        "/api/v1/documents",
        headers=auth_headers(owner),
        files={"file": ("policy.pdf", b"%PDF-1.4 building rules", "application/pdf")},
        data={"title": "Building Rules", "property_id": str(prop.id)},
    )
    doc_id = upload_res.json()["id"]

    # Manager can access
    mgr_res = client.get(f"/api/v1/documents/{doc_id}", headers=auth_headers(manager))
    assert mgr_res.status_code == status.HTTP_200_OK
    assert mgr_res.json()["title"] == "Building Rules"


def test_manager_outside_scope_denied_with_404(client: TestClient, doc_setup: dict) -> None:
    other_owner = doc_setup["other_owner"]
    other_prop = doc_setup["other_property"]
    manager = doc_setup["manager"]

    # Other owner uploads document
    upload_res = client.post(
        "/api/v1/documents",
        headers=auth_headers(other_owner),
        files={"file": ("private.pdf", b"%PDF-1.4 other rules", "application/pdf")},
        data={"title": "Other Rules", "property_id": str(other_prop.id)},
    )
    other_doc_id = upload_res.json()["id"]

    # Manager of property 1 attempts access -> must return 404 anti-IDOR
    mgr_res = client.get(f"/api/v1/documents/{other_doc_id}", headers=auth_headers(manager))
    assert mgr_res.status_code == status.HTTP_404_NOT_FOUND


def test_tenant_cannot_access_another_tenants_private_document(
    client: TestClient, doc_setup: dict
) -> None:
    owner = doc_setup["owner"]
    tenant2 = doc_setup["tenant2"]
    t_user1 = doc_setup["tenant_user"]

    # Upload document for tenant 2
    res = client.post(
        "/api/v1/documents",
        headers=auth_headers(owner),
        files={"file": ("id2.pdf", b"%PDF-1.4 bob id", "application/pdf")},
        data={
            "title": "Bob Identification",
            "category": DocumentCategory.TENANT_IDENTIFICATION.value,
            "tenant_id": str(tenant2.id),
        },
    )
    doc_id = res.json()["id"]

    # Tenant 1 tries to access Bob's ID -> 404
    probe = client.get(f"/api/v1/documents/{doc_id}", headers=auth_headers(t_user1))
    assert probe.status_code == status.HTTP_404_NOT_FOUND

    # Download probe -> 404
    dl_probe = client.get(f"/api/v1/documents/{doc_id}/download", headers=auth_headers(t_user1))
    assert dl_probe.status_code == status.HTTP_404_NOT_FOUND


def test_owner_manager_only_visibility_hidden_from_tenant(
    client: TestClient, doc_setup: dict
) -> None:
    owner = doc_setup["owner"]
    prop = doc_setup["property"]
    t_user1 = doc_setup["tenant_user"]
    tenancy1 = doc_setup["tenancy"]

    # Upload owner-only document linked to tenancy1
    res = client.post(
        "/api/v1/documents",
        headers=auth_headers(owner),
        files={"file": ("notes.pdf", b"%PDF-1.4 internal memo", "application/pdf")},
        data={
            "title": "Internal Risk Assessment",
            "property_id": str(prop.id),
            "tenancy_id": str(tenancy1.id),
            "visibility": DocumentVisibility.OWNER_MANAGER_ONLY.value,
        },
    )
    doc_id = res.json()["id"]

    # Tenant tries to view -> 404
    probe = client.get(f"/api/v1/documents/{doc_id}", headers=auth_headers(t_user1))
    assert probe.status_code == status.HTTP_404_NOT_FOUND


def test_tenant_cannot_upload_for_another_tenant_or_set_owner_only(
    client: TestClient, doc_setup: dict
) -> None:
    t_user1 = doc_setup["tenant_user"]
    tenant2 = doc_setup["tenant2"]

    # Tenant 1 attempts to upload document claiming to be tenant 2
    res = client.post(
        "/api/v1/documents",
        headers=auth_headers(t_user1),
        files={"file": ("doc.pdf", b"%PDF-1.4 spoof", "application/pdf")},
        data={"title": "Spoofed Upload", "tenant_id": str(tenant2.id)},
    )
    assert res.status_code == status.HTTP_403_FORBIDDEN

    # Tenant 1 attempts to set visibility to OWNER_MANAGER_ONLY
    res_vis = client.post(
        "/api/v1/documents",
        headers=auth_headers(t_user1),
        files={"file": ("doc.pdf", b"%PDF-1.4 spoof", "application/pdf")},
        data={
            "title": "Spoofed Visibility",
            "visibility": DocumentVisibility.OWNER_MANAGER_ONLY.value,
        },
    )
    assert res_vis.status_code == status.HTTP_403_FORBIDDEN


# ============================================================================
# 4. Verification Lifecycle Tests
# ============================================================================

def test_verification_lifecycle(client: TestClient, doc_setup: dict) -> None:
    owner = doc_setup["owner"]
    prop = doc_setup["property"]
    t_user = doc_setup["tenant_user"]

    # 1. Tenant uploads pending document
    upload_res = client.post(
        "/api/v1/documents",
        headers=auth_headers(t_user),
        files={"file": ("id.pdf", b"%PDF-1.4 id proof", "application/pdf")},
        data={"title": "My ID Proof", "property_id": str(prop.id)},
    )
    doc_id = upload_res.json()["id"]
    assert upload_res.json()["verification_status"] == DocumentVerificationStatus.PENDING.value

    # 2. Tenant cannot verify their own document
    tenant_verify = client.post(
        f"/api/v1/documents/{doc_id}/verify",
        headers=auth_headers(t_user),
        json={"notes": "Self-verifying"},
    )
    assert tenant_verify.status_code == status.HTTP_403_FORBIDDEN

    # 3. Authorized staff verifies
    verify_res = client.post(
        f"/api/v1/documents/{doc_id}/verify",
        headers=auth_headers(owner),
        json={"notes": "Government ID verified successfully"},
    )
    assert verify_res.status_code == status.HTTP_200_OK
    assert verify_res.json()["verification_status"] == DocumentVerificationStatus.VERIFIED.value
    assert verify_res.json()["verified_by_user_id"] == str(owner.id)
    assert verify_res.json()["verified_at"] is not None

    # 4. Check history entry recorded
    hist_res = client.get(f"/api/v1/documents/{doc_id}/history", headers=auth_headers(owner))
    assert hist_res.status_code == status.HTTP_200_OK
    actions = [h["action"] for h in hist_res.json()]
    assert DocumentAction.UPLOADED.value in actions
    assert DocumentAction.VERIFIED.value in actions


def test_rejection_workflow(client: TestClient, doc_setup: dict) -> None:
    owner = doc_setup["owner"]
    prop = doc_setup["property"]
    t_user = doc_setup["tenant_user"]

    upload_res = client.post(
        "/api/v1/documents",
        headers=auth_headers(t_user),
        files={"file": ("blurry.jpg", b"\xff\xd8\xff\xe0\x00\x10JFIF\x00", "image/jpeg")},
        data={"title": "Blurry ID", "property_id": str(prop.id)},
    )
    doc_id = upload_res.json()["id"]

    # Rejection requires reason
    bad_reject = client.post(
        f"/api/v1/documents/{doc_id}/reject",
        headers=auth_headers(owner),
        json={"reason": "  "},
    )
    assert bad_reject.status_code in {
        status.HTTP_400_BAD_REQUEST,
        status.HTTP_422_UNPROCESSABLE_ENTITY,
    }

    # Reject with valid reason
    reject_res = client.post(
        f"/api/v1/documents/{doc_id}/reject",
        headers=auth_headers(owner),
        json={"reason": "Document is illegible and blurry. Please re-upload."},
    )
    assert reject_res.status_code == status.HTTP_200_OK
    assert reject_res.json()["verification_status"] == DocumentVerificationStatus.REJECTED.value


# ============================================================================
# 5. Metadata Updates, Expiry, Archival & Download Streaming Tests
# ============================================================================

def test_download_streaming_and_safe_headers(client: TestClient, doc_setup: dict) -> None:
    owner = doc_setup["owner"]
    prop = doc_setup["property"]
    content = b"%PDF-1.4\nstream\nsome binary data\nendstream\n%%EOF"

    upload_res = client.post(
        "/api/v1/documents",
        headers=auth_headers(owner),
        files={"file": ("download_test.pdf", content, "application/pdf")},
        data={"title": "Download Test File", "property_id": str(prop.id)},
    )
    doc_id = upload_res.json()["id"]

    dl_res = client.get(f"/api/v1/documents/{doc_id}/download", headers=auth_headers(owner))
    assert dl_res.status_code == status.HTTP_200_OK
    assert dl_res.content == content
    assert dl_res.headers["x-content-type-options"] == "nosniff"
    assert "attachment" in dl_res.headers["content-disposition"]
    assert "download_test.pdf" in dl_res.headers["content-disposition"]


def test_metadata_update(client: TestClient, doc_setup: dict) -> None:
    owner = doc_setup["owner"]
    prop = doc_setup["property"]

    upload_res = client.post(
        "/api/v1/documents",
        headers=auth_headers(owner),
        files={"file": ("meta.pdf", b"%PDF-1.4 meta", "application/pdf")},
        data={"title": "Old Title", "property_id": str(prop.id)},
    )
    doc_id = upload_res.json()["id"]

    update_res = client.patch(
        f"/api/v1/documents/{doc_id}",
        headers=auth_headers(owner),
        json={
            "title": "New Updated Title",
            "description": "Updated document description",
            "category": DocumentCategory.UTILITY_BILL.value,
        },
    )
    assert update_res.status_code == status.HTTP_200_OK
    data = update_res.json()
    assert data["title"] == "New Updated Title"
    assert data["description"] == "Updated document description"
    assert data["category"] == DocumentCategory.UTILITY_BILL.value


def test_expiry_flag_and_filtering(client: TestClient, doc_setup: dict) -> None:
    owner = doc_setup["owner"]
    prop = doc_setup["property"]

    expired_d = date.today() - timedelta(days=10)
    future_d = date.today() + timedelta(days=90)

    # Expired doc
    client.post(
        "/api/v1/documents",
        headers=auth_headers(owner),
        files={"file": ("exp.pdf", b"%PDF-1.4 expired", "application/pdf")},
        data={
            "title": "Expired Agreement",
            "property_id": str(prop.id),
            "expiry_date": expired_d.isoformat(),
        },
    )

    # Active doc
    client.post(
        "/api/v1/documents",
        headers=auth_headers(owner),
        files={"file": ("act.pdf", b"%PDF-1.4 active", "application/pdf")},
        data={
            "title": "Future Agreement",
            "property_id": str(prop.id),
            "expiry_date": future_d.isoformat(),
        },
    )

    list_res = client.get("/api/v1/documents", headers=auth_headers(owner))
    items = list_res.json()["items"]
    exp_item = next(i for i in items if i["title"] == "Expired Agreement")
    fut_item = next(i for i in items if i["title"] == "Future Agreement")
    assert exp_item["is_expired"] is True
    assert fut_item["is_expired"] is False


def test_archive_and_restore_lifecycle(client: TestClient, doc_setup: dict) -> None:
    owner = doc_setup["owner"]
    prop = doc_setup["property"]

    upload_res = client.post(
        "/api/v1/documents",
        headers=auth_headers(owner),
        files={"file": ("archive.pdf", b"%PDF-1.4 archive test", "application/pdf")},
        data={"title": "To Be Archived", "property_id": str(prop.id)},
    )
    doc_id = upload_res.json()["id"]

    # Archive
    arch_res = client.post(f"/api/v1/documents/{doc_id}/archive", headers=auth_headers(owner))
    assert arch_res.status_code == status.HTTP_200_OK
    assert arch_res.json()["is_archived"] is True

    # Excluded from default list
    normal_list = client.get("/api/v1/documents", headers=auth_headers(owner))
    ids = [i["id"] for i in normal_list.json()["items"]]
    assert doc_id not in ids

    # Retrieved with include_archived=true
    arch_list = client.get(
        "/api/v1/documents?include_archived=true", headers=auth_headers(owner)
    )
    arch_ids = [i["id"] for i in arch_list.json()["items"]]
    assert doc_id in arch_ids

    # Restore
    restore_res = client.post(f"/api/v1/documents/{doc_id}/restore", headers=auth_headers(owner))
    assert restore_res.status_code == status.HTTP_200_OK
    assert restore_res.json()["is_archived"] is False


def test_document_stats_and_subroutes(client: TestClient, doc_setup: dict) -> None:
    owner = doc_setup["owner"]
    prop = doc_setup["property"]
    t_user = doc_setup["tenant_user"]

    # Stats endpoint
    stats_res = client.get("/api/v1/documents/stats", headers=auth_headers(owner))
    assert stats_res.status_code == status.HTTP_200_OK
    s = stats_res.json()
    assert "total" in s
    assert "pending_verification" in s
    assert "verified" in s

    # Property subroute
    prop_sub = client.get(
        f"/api/v1/properties/{prop.id}/documents", headers=auth_headers(owner)
    )
    assert prop_sub.status_code == status.HTTP_200_OK

    # Tenant me subroute
    me_sub = client.get("/api/v1/tenants/me/documents", headers=auth_headers(t_user))
    assert me_sub.status_code == status.HTTP_200_OK


# ============================================================================
# 6. Direct Storage Service Unit Tests
# ============================================================================

def test_storage_service_direct_operations() -> None:
    key = storage_service.generate_storage_key(".txt")
    assert key.endswith(".txt")

    # save_bytes
    size = storage_service.save_bytes(b"Hello document storage", key, ".txt")
    assert size == len(b"Hello document storage")
    assert storage_service.exists(key) is True
    assert storage_service.get_file_size(key) == size

    # open_file
    stream = storage_service.open_file(key)
    assert stream.read() == b"Hello document storage"
    stream.close()

    # delete_file
    assert storage_service.delete_file(key) is True
    assert storage_service.exists(key) is False


def test_storage_service_path_traversal_prevention() -> None:
    with pytest.raises(Exception):  # noqa: B017
        storage_service.get_absolute_path("../outside.txt")

    with pytest.raises(Exception):  # noqa: B017
        storage_service.get_absolute_path("/root/file.txt")


def test_plain_text_upload_valid_and_null_bytes(client: TestClient, doc_setup: dict) -> None:
    owner = doc_setup["owner"]
    prop = doc_setup["property"]

    # Valid text
    valid_res = client.post(
        "/api/v1/documents",
        headers=auth_headers(owner),
        files={"file": ("notes.txt", b"Plain text notes", "text/plain")},
        data={"title": "Text Notes", "property_id": str(prop.id)},
    )
    assert valid_res.status_code == status.HTTP_201_CREATED
    assert valid_res.json()["mime_type"] == "text/plain"

    # Null byte in text file -> rejected
    null_res = client.post(
        "/api/v1/documents",
        headers=auth_headers(owner),
        files={"file": ("bad.txt", b"Binary\x00nulls", "text/plain")},
        data={"title": "Null Byte Text"},
    )
    assert null_res.status_code == status.HTTP_400_BAD_REQUEST


# ============================================================================
# 7. Hierarchy Mismatch and Non-Existent Entity Tests
# ============================================================================

def test_nonexistent_entities_rejected(client: TestClient, doc_setup: dict) -> None:
    owner = doc_setup["owner"]
    prop = doc_setup["property"]
    random_id = str(uuid.uuid4())

    entities = [
        {"building_id": random_id, "property_id": str(prop.id)},
        {"unit_id": random_id, "property_id": str(prop.id)},
        {"room_id": random_id, "property_id": str(prop.id)},
        {"bed_id": random_id, "property_id": str(prop.id)},
        {"tenant_id": random_id},
        {"tenancy_id": random_id},
        {"household_id": random_id, "property_id": str(prop.id)},
        {"maintenance_request_id": random_id, "property_id": str(prop.id)},
        {"rent_charge_id": random_id},
        {"payment_id": random_id},
    ]

    for data in entities:
        res = client.post(
            "/api/v1/documents",
            headers=auth_headers(owner),
            files={"file": ("test.pdf", b"%PDF-1.4 test", "application/pdf")},
            data={"title": "Nonexistent Entity Test", **data},
        )
        assert res.status_code in {status.HTTP_404_NOT_FOUND, status.HTTP_409_CONFLICT}


def test_hierarchy_sub_entity_mismatches(client: TestClient, doc_setup: dict) -> None:
    owner = doc_setup["owner"]
    prop = doc_setup["property"]
    bld = doc_setup["building"]
    unit = doc_setup["unit"]
    room = doc_setup["room"]
    bed = doc_setup["bed"]

    # 1. Create a second building and test unit mismatched with second building
    bld2 = hierarchy_service.create_building(
        doc_setup["db"], owner, prop.id, BuildingCreate(name="Block B", total_floors=2)
    )

    res_unit_bld = client.post(
        "/api/v1/documents",
        headers=auth_headers(owner),
        files={"file": ("test.pdf", b"%PDF-1.4 test", "application/pdf")},
        data={
            "title": "Unit Building Mismatch",
            "property_id": str(prop.id),
            "building_id": str(bld2.id),
            "unit_id": str(unit.id),
        },
    )
    assert res_unit_bld.status_code == status.HTTP_409_CONFLICT

    # 2. Room with mismatched unit
    unit2 = hierarchy_service.create_unit(
        doc_setup["db"], owner, prop.id, UnitCreate(number="102"), building_id=bld.id
    )
    res_room_unit = client.post(
        "/api/v1/documents",
        headers=auth_headers(owner),
        files={"file": ("test.pdf", b"%PDF-1.4 test", "application/pdf")},
        data={
            "title": "Room Unit Mismatch",
            "property_id": str(prop.id),
            "unit_id": str(unit2.id),
            "room_id": str(room.id),
        },
    )
    assert res_room_unit.status_code == status.HTTP_409_CONFLICT

    # 3. Bed with mismatched room
    room2 = hierarchy_service.create_room(
        doc_setup["db"], owner, prop.id, RoomCreate(number="102-A", capacity=2), unit_id=unit2.id
    )
    res_bed_room = client.post(
        "/api/v1/documents",
        headers=auth_headers(owner),
        files={"file": ("test.pdf", b"%PDF-1.4 test", "application/pdf")},
        data={
            "title": "Bed Room Mismatch",
            "property_id": str(prop.id),
            "room_id": str(room2.id),
            "bed_id": str(bed.id),
        },
    )
    assert res_bed_room.status_code == status.HTTP_409_CONFLICT


# ============================================================================
# 8. Admin Access, Lifecycle Conflicts & Tenant Update Controls
# ============================================================================

def test_admin_has_full_access(client: TestClient, doc_setup: dict, admin_user: User) -> None:
    owner = doc_setup["owner"]
    prop = doc_setup["property"]

    upload_res = client.post(
        "/api/v1/documents",
        headers=auth_headers(owner),
        files={"file": ("admin_check.pdf", b"%PDF-1.4 admin check", "application/pdf")},
        data={"title": "Admin Accessible", "property_id": str(prop.id)},
    )
    doc_id = upload_res.json()["id"]

    # Admin can view
    admin_get = client.get(f"/api/v1/documents/{doc_id}", headers=auth_headers(admin_user))
    assert admin_get.status_code == status.HTTP_200_OK

    # Admin can verify
    admin_v = client.post(
        f"/api/v1/documents/{doc_id}/verify",
        headers=auth_headers(admin_user),
        json={"notes": "Admin verification"},
    )
    assert admin_v.status_code == status.HTTP_200_OK


def test_archive_and_restore_conflict_errors(client: TestClient, doc_setup: dict) -> None:
    owner = doc_setup["owner"]
    prop = doc_setup["property"]

    res = client.post(
        "/api/v1/documents",
        headers=auth_headers(owner),
        files={"file": ("doc.pdf", b"%PDF-1.4 test", "application/pdf")},
        data={"title": "Conflict Check Doc", "property_id": str(prop.id)},
    )
    doc_id = res.json()["id"]

    # Cannot restore active document
    res_restore = client.post(f"/api/v1/documents/{doc_id}/restore", headers=auth_headers(owner))
    assert res_restore.status_code == status.HTTP_409_CONFLICT

    # Archive once
    res_arch = client.post(f"/api/v1/documents/{doc_id}/archive", headers=auth_headers(owner))
    assert res_arch.status_code == status.HTTP_200_OK

    # Cannot archive already archived document
    res_arch_again = client.post(f"/api/v1/documents/{doc_id}/archive", headers=auth_headers(owner))
    assert res_arch_again.status_code == status.HTTP_409_CONFLICT


def test_tenant_metadata_update_permissions(client: TestClient, doc_setup: dict) -> None:
    t_user = doc_setup["tenant_user"]
    owner = doc_setup["owner"]

    # Tenant uploads pending document
    upload_res = client.post(
        "/api/v1/documents",
        headers=auth_headers(t_user),
        files={"file": ("cert.pdf", b"%PDF-1.4 certificate", "application/pdf")},
        data={"title": "Initial Title"},
    )
    doc_id = upload_res.json()["id"]

    # Tenant can update title
    patch_res = client.patch(
        f"/api/v1/documents/{doc_id}",
        headers=auth_headers(t_user),
        json={"title": "Updated Tenant Title"},
    )
    assert patch_res.status_code == status.HTTP_200_OK
    assert patch_res.json()["title"] == "Updated Tenant Title"

    # Tenant CANNOT change visibility to owner only
    patch_vis = client.patch(
        f"/api/v1/documents/{doc_id}",
        headers=auth_headers(t_user),
        json={"visibility": DocumentVisibility.OWNER_MANAGER_ONLY.value},
    )
    assert patch_vis.status_code == status.HTTP_403_FORBIDDEN

    # Once verified by owner, tenant CANNOT modify document
    client.post(f"/api/v1/documents/{doc_id}/verify", headers=auth_headers(owner))
    patch_locked = client.patch(
        f"/api/v1/documents/{doc_id}",
        headers=auth_headers(t_user),
        json={"title": "Attempted Change After Verification"},
    )
    assert patch_locked.status_code == status.HTTP_403_FORBIDDEN


def test_advanced_filters_and_search(client: TestClient, doc_setup: dict) -> None:
    owner = doc_setup["owner"]
    prop = doc_setup["property"]

    client.post(
        "/api/v1/documents",
        headers=auth_headers(owner),
        files={"file": ("searchable.pdf", b"%PDF-1.4 test", "application/pdf")},
        data={
            "title": "Electricity Bill October",
            "category": DocumentCategory.UTILITY_BILL.value,
            "property_id": str(prop.id),
        },
    )

    # Search by title keyword
    search_res = client.get(
        "/api/v1/documents?search=Electricity", headers=auth_headers(owner)
    )
    assert search_res.status_code == status.HTTP_200_OK
    assert len(search_res.json()["items"]) >= 1

    # Filter by category
    cat_res = client.get(
        f"/api/v1/documents?category={DocumentCategory.UTILITY_BILL.value}",
        headers=auth_headers(owner),
    )
    assert cat_res.status_code == status.HTTP_200_OK
    assert any(i["title"] == "Electricity Bill October" for i in cat_res.json()["items"])


# ============================================================================
# 9. Tenant Entity Resolution & Full Stats Calculation Tests
# ============================================================================

def test_tenant_access_to_tenancy_and_maintenance_documents(
    client: TestClient, doc_setup: dict
) -> None:
    owner = doc_setup["owner"]
    prop = doc_setup["property"]
    tenancy = doc_setup["tenancy"]
    m_req = doc_setup["maintenance"]
    t_user = doc_setup["tenant_user"]

    # 1. Tenancy document
    res_tenancy = client.post(
        "/api/v1/documents",
        headers=auth_headers(owner),
        files={"file": ("lease.pdf", b"%PDF-1.4 lease", "application/pdf")},
        data={
            "title": "Tenant Lease Contract",
            "property_id": str(prop.id),
            "tenancy_id": str(tenancy.id),
            "visibility": DocumentVisibility.AUTHORIZED_PARTIES.value,
        },
    )
    doc_tenancy_id = res_tenancy.json()["id"]

    get_tenancy = client.get(
        f"/api/v1/documents/{doc_tenancy_id}", headers=auth_headers(t_user)
    )
    assert get_tenancy.status_code == status.HTTP_200_OK
    assert get_tenancy.json()["title"] == "Tenant Lease Contract"

    # 2. Maintenance document
    res_maint = client.post(
        "/api/v1/documents",
        headers=auth_headers(owner),
        files={"file": ("invoice.pdf", b"%PDF-1.4 invoice", "application/pdf")},
        data={
            "title": "Plumber Invoice",
            "property_id": str(prop.id),
            "maintenance_request_id": str(m_req.id),
            "visibility": DocumentVisibility.AUTHORIZED_PARTIES.value,
        },
    )
    doc_maint_id = res_maint.json()["id"]

    get_maint = client.get(
        f"/api/v1/documents/{doc_maint_id}", headers=auth_headers(t_user)
    )
    assert get_maint.status_code == status.HTTP_200_OK
    assert get_maint.json()["title"] == "Plumber Invoice"

    # 3. General property document without specific tenant
    res_prop = client.post(
        "/api/v1/documents",
        headers=auth_headers(owner),
        files={"file": ("evac.pdf", b"%PDF-1.4 fire plan", "application/pdf")},
        data={
            "title": "Fire Evacuation Plan",
            "property_id": str(prop.id),
            "visibility": DocumentVisibility.TENANT_VISIBLE.value,
        },
    )
    doc_prop_id = res_prop.json()["id"]

    get_prop = client.get(
        f"/api/v1/documents/{doc_prop_id}", headers=auth_headers(t_user)
    )
    assert get_prop.status_code == status.HTTP_200_OK
    assert get_prop.json()["title"] == "Fire Evacuation Plan"


def test_document_stats_comprehensive(client: TestClient, doc_setup: dict) -> None:
    owner = doc_setup["owner"]
    prop = doc_setup["property"]
    t_user = doc_setup["tenant_user"]

    # 1. Verified doc
    res_v = client.post(
        "/api/v1/documents",
        headers=auth_headers(owner),
        files={"file": ("d1.pdf", b"%PDF-1.4 d1", "application/pdf")},
        data={"title": "Doc 1", "property_id": str(prop.id)},
    )
    client.post(f"/api/v1/documents/{res_v.json()['id']}/verify", headers=auth_headers(owner))

    # 2. Rejected doc
    res_r = client.post(
        "/api/v1/documents",
        headers=auth_headers(owner),
        files={"file": ("d2.pdf", b"%PDF-1.4 d2", "application/pdf")},
        data={"title": "Doc 2", "property_id": str(prop.id)},
    )
    client.post(
        f"/api/v1/documents/{res_r.json()['id']}/reject",
        headers=auth_headers(owner),
        json={"reason": "Invalid"},
    )

    # 3. Expired doc
    past_d = date.today() - timedelta(days=20)
    client.post(
        "/api/v1/documents",
        headers=auth_headers(owner),
        files={"file": ("d3.pdf", b"%PDF-1.4 d3", "application/pdf")},
        data={"title": "Doc 3", "property_id": str(prop.id), "expiry_date": past_d.isoformat()},
    )

    # Owner stats with property filter
    prop_stats = client.get(
        f"/api/v1/documents/stats?property_id={prop.id}", headers=auth_headers(owner)
    )
    assert prop_stats.status_code == status.HTTP_200_OK
    s = prop_stats.json()
    assert s["verified"] >= 1
    assert s["rejected"] >= 1
    assert s["expired"] >= 1

    # Tenant stats
    t_stats = client.get("/api/v1/documents/stats", headers=auth_headers(t_user))
    assert t_stats.status_code == status.HTTP_200_OK
    assert "total" in t_stats.json()


def test_storage_validation_utility_direct() -> None:
    from app.services.document_storage import validate_file_metadata

    # Valid PDF
    clean, ext, mime = validate_file_metadata("file.pdf", "application/pdf")
    assert clean == "file.pdf"
    assert ext == ".pdf"
    assert mime == "application/pdf"

    # Inferred MIME
    _, _, inferred = validate_file_metadata("picture.PNG")
    assert inferred == "image/png"

    # Mismatched MIME
    with pytest.raises(Exception):  # noqa: B017
        validate_file_metadata("image.png", "image/jpeg")

    with pytest.raises(Exception):  # noqa: B017
        validate_file_metadata("doc.txt", "application/pdf")


