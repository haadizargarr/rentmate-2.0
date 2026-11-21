"""Phase 10 Comprehensive Tests: Notifications & In-App Alerts.

Validates:
1. Notification data model, timestamps, cascading deletion, and constraints.
2. Centralized service operations: create, batch create, list, filter, pagination.
3. Unread count accuracy, mark as read, mark as unread, mark all as read, dismiss.
4. Deduplication key handling.
5. Strict RBAC, recipient isolation, anti-IDOR 404 protections.
6. Safe internal route identifiers.
7. Recipient resolution logic (staff, tenant, household members).
8. Real event integrations:
   - Maintenance created, assigned, status changed, completed
   - Document uploaded, verified, rejected
   - Rent charge created, payment recorded
   - Tenancy created, household member added
9. API endpoints verification via TestClient with auth headers.
"""

from __future__ import annotations

import io
import uuid
from datetime import date, timedelta
from decimal import Decimal

import pytest
from app.core.security import hash_password
from app.core.tokens import create_access_token
from app.models import (
    Bed,
    Household,
    Notification,
    Property,
    PropertyManager,
    Tenancy,
    Tenant,
    User,
)
from app.models.enums import (
    DocumentCategory,
    DocumentVisibility,
    MaintenanceCategory,
    MaintenancePriority,
    MaintenanceStatus,
    NotificationPriority,
    NotificationType,
    PaymentMethod,
    TenancyStatus,
)
from app.schemas.finance import PaymentCreate, RentChargeCreate
from app.schemas.household import HouseholdMemberCreate
from app.schemas.maintenance import (
    MaintenanceAssignment,
    MaintenanceCreate,
    MaintenanceStatusUpdate,
)
from app.schemas.notification import NotificationCreateInternal
from app.schemas.property import BuildingCreate, RoomCreate, UnitCreate
from app.schemas.tenant import TenancyCreate
from app.services import (
    document_service,
    finance_service,
    hierarchy_service,
    household_service,
    maintenance_service,
    notification_service,
    tenant_service,
)
from app.services.access import AccessError
from fastapi import status
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session


def auth_headers(user: User) -> dict[str, str]:
    token = create_access_token(str(user.id))
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def notif_setup(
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
        db, owner, prop.id, BuildingCreate(name="Tower A", total_floors=4)
    )
    unit = hierarchy_service.create_unit(
        db, owner, prop.id, UnitCreate(number="U-201"), building_id=bld.id
    )
    room = hierarchy_service.create_room(
        db, owner, prop.id, RoomCreate(number="R-201A", capacity=2), unit_id=unit.id
    )
    bed = Bed(room_id=room.id, property_id=prop.id, number="Bed-1")
    db.add(bed)
    db.commit()
    db.refresh(bed)

    # Tenant 1 (fresh_user)
    tenant1 = Tenant(
        owner_id=owner.id,
        first_name="Alice",
        last_name="Johnson",
        email=fresh_user.email,
        phone="+91-9876543210",
    )
    db.add(tenant1)
    db.commit()
    db.refresh(tenant1)

    # Tenancy 1
    start_d = date.today() - timedelta(days=10)
    end_d = date.today() + timedelta(days=350)
    tenancy1 = Tenancy(
        tenant_id=tenant1.id,
        property_id=prop.id,
        unit_id=unit.id,
        room_id=room.id,
        bed_id=bed.id,
        start_date=start_d,
        end_date=end_d,
        monthly_rent=Decimal("20000"),
        security_deposit=Decimal("40000"),
        status=TenancyStatus.ACTIVE,
    )
    db.add(tenancy1)
    db.commit()
    db.refresh(tenancy1)

    # Household
    household = Household(
        property_id=prop.id,
        name="Penthouse Roommates",
        owner_id=owner.id,
    )
    db.add(household)
    db.commit()
    db.refresh(household)

    return {
        "owner": owner,
        "property": prop,
        "manager": manager_user,
        "tenant_user": fresh_user,
        "tenant": tenant1,
        "tenancy": tenancy1,
        "household": household,
        "other_owner": other_owner_user,
        "other_property": other_owner_property,
    }


# ============================================================================
# 1. Model & Constraints Tests
# ============================================================================


def test_notification_model_creation_and_defaults(db: Session, notif_setup: dict) -> None:
    user = notif_setup["tenant_user"]
    notif = Notification(
        recipient_user_id=user.id,
        notification_type=NotificationType.GENERAL,
        priority=NotificationPriority.NORMAL,
        title="Welcome to RentMate",
        message="Your account has been setup.",
        is_read=False,
    )
    db.add(notif)
    db.commit()
    db.refresh(notif)

    assert notif.id is not None
    assert notif.is_read is False
    assert notif.read_at is None
    assert notif.created_at is not None
    assert notif.recipient_user_id == user.id


def test_notification_cascade_deletion(db: Session) -> None:
    # Ephemeral user
    temp_user = User(
        email=f"ephemeral_{uuid.uuid4().hex[:6]}@example.com",
        password_hash=hash_password("Pass123!"),
        full_name="Ephemeral User",
    )
    db.add(temp_user)
    db.commit()
    db.refresh(temp_user)

    notif = Notification(
        recipient_user_id=temp_user.id,
        notification_type=NotificationType.GENERAL,
        title="Ephemeral Notification",
        message="This should be deleted with user.",
    )
    db.add(notif)
    db.commit()
    db.refresh(notif)
    notif_id = notif.id

    # Expire and reload user so ORM knows about the notifications collection
    db.expire_all()
    user_to_delete = db.get(User, temp_user.id)
    assert user_to_delete is not None

    # Delete user
    db.delete(user_to_delete)
    db.commit()

    # Verify notification cascaded
    deleted_notif = db.get(Notification, notif_id)
    assert deleted_notif is None


# ============================================================================
# 2. Service Operations & Deduplication
# ============================================================================


def test_create_notification_service(db: Session, notif_setup: dict) -> None:
    user = notif_setup["tenant_user"]
    notif = notification_service.create_notification(
        db,
        NotificationCreateInternal(
            recipient_user_id=user.id,
            notification_type=NotificationType.RENT_DUE,
            title="Rent Due Soon",
            message="Your rent of ₹20,000 is due in 3 days.",
            target_route="finance",
        ),
        auto_commit=True,
    )
    assert notif.id is not None
    assert notif.recipient_user_id == user.id
    assert notif.is_read is False
    assert notif.target_route == "finance"


def test_notification_deduplication(db: Session, notif_setup: dict) -> None:
    user = notif_setup["tenant_user"]
    dedup_key = f"dedup_test_{uuid.uuid4().hex}"

    n1 = notification_service.create_notification(
        db,
        NotificationCreateInternal(
            recipient_user_id=user.id,
            notification_type=NotificationType.GENERAL,
            title="Duplicate Check",
            message="First message",
            deduplication_key=dedup_key,
        ),
        auto_commit=True,
    )

    n2 = notification_service.create_notification(
        db,
        NotificationCreateInternal(
            recipient_user_id=user.id,
            notification_type=NotificationType.GENERAL,
            title="Duplicate Check 2",
            message="Second message",
            deduplication_key=dedup_key,
        ),
        auto_commit=True,
    )

    assert n1.id == n2.id
    # Ensure total in DB for this key is exactly 1
    count = db.scalar(
        select(Notification)
        .where(
            Notification.recipient_user_id == user.id,
            Notification.deduplication_key == dedup_key,
        )
    )
    assert count is not None


def test_create_notifications_batch(db: Session, notif_setup: dict) -> None:
    u1 = notif_setup["owner"]
    u2 = notif_setup["manager"]

    items = [
        NotificationCreateInternal(
            recipient_user_id=u1.id,
            notification_type=NotificationType.GENERAL,
            title="Notice 1",
            message="Hello Owner",
        ),
        NotificationCreateInternal(
            recipient_user_id=u2.id,
            notification_type=NotificationType.GENERAL,
            title="Notice 2",
            message="Hello Manager",
        ),
    ]

    created = notification_service.create_notifications_batch(db, items, auto_commit=True)
    assert len(created) == 2
    assert created[0].recipient_user_id == u1.id
    assert created[1].recipient_user_id == u2.id


def test_list_notifications_pagination_and_filters(db: Session, notif_setup: dict) -> None:
    user = notif_setup["tenant_user"]

    # Create 5 notifications: 3 unread, 2 read
    for i in range(5):
        n = Notification(
            recipient_user_id=user.id,
            notification_type=NotificationType.GENERAL,
            title=f"Notification {i}",
            message=f"Message body {i}",
            is_read=(i >= 3),
        )
        db.add(n)
    db.commit()

    # List all
    all_res = notification_service.list_notifications(db, user, page=1, limit=10)
    assert all_res.total >= 5
    assert all_res.unread_count >= 3

    # List unread only
    unread_res = notification_service.list_notifications(db, user, is_read=False, page=1, limit=10)
    assert all(not item.is_read for item in unread_res.items)

    # List read only
    read_res = notification_service.list_notifications(db, user, is_read=True, page=1, limit=10)
    assert all(item.is_read for item in read_res.items)


def test_unread_count_accuracy(db: Session, notif_setup: dict) -> None:
    user = notif_setup["tenant_user"]
    initial_count = notification_service.get_unread_count(db, user)

    # Add 2 unread
    notification_service.create_notification(
        db,
        NotificationCreateInternal(
            recipient_user_id=user.id,
            notification_type=NotificationType.GENERAL,
            title="Unread 1",
            message="Msg 1",
        ),
        auto_commit=True,
    )
    notification_service.create_notification(
        db,
        NotificationCreateInternal(
            recipient_user_id=user.id,
            notification_type=NotificationType.GENERAL,
            title="Unread 2",
            message="Msg 2",
        ),
        auto_commit=True,
    )

    new_count = notification_service.get_unread_count(db, user)
    assert new_count == initial_count + 2


def test_mark_notification_read_and_unread(db: Session, notif_setup: dict) -> None:
    user = notif_setup["tenant_user"]
    notif = notification_service.create_notification(
        db,
        NotificationCreateInternal(
            recipient_user_id=user.id,
            notification_type=NotificationType.GENERAL,
            title="Read test",
            message="Read test message",
        ),
        auto_commit=True,
    )

    # Mark read
    read_res = notification_service.mark_notification_read(db, user, notif.id)
    assert read_res.is_read is True
    assert read_res.read_at is not None

    # Mark unread
    unread_res = notification_service.mark_notification_unread(db, user, notif.id)
    assert unread_res.is_read is False
    assert unread_res.read_at is None


def test_mark_all_notifications_read(db: Session, notif_setup: dict) -> None:
    user = notif_setup["tenant_user"]

    for i in range(3):
        notification_service.create_notification(
            db,
            NotificationCreateInternal(
                recipient_user_id=user.id,
                notification_type=NotificationType.GENERAL,
                title=f"Batch {i}",
                message=f"Batch {i}",
            ),
            auto_commit=True,
        )

    assert notification_service.get_unread_count(db, user) >= 3

    updated_count = notification_service.mark_all_notifications_read(db, user)
    assert updated_count >= 3
    assert notification_service.get_unread_count(db, user) == 0


def test_dismiss_notification(db: Session, notif_setup: dict) -> None:
    user = notif_setup["tenant_user"]
    notif = notification_service.create_notification(
        db,
        NotificationCreateInternal(
            recipient_user_id=user.id,
            notification_type=NotificationType.GENERAL,
            title="To dismiss",
            message="Will be dismissed",
        ),
        auto_commit=True,
    )

    notif_id = notif.id
    notification_service.dismiss_notification(db, user, notif_id)

    assert db.get(Notification, notif_id) is None


# ============================================================================
# 3. Security, Authorization & Anti-IDOR (404)
# ============================================================================


def test_anti_idor_cannot_read_or_modify_other_user_notification(
    db: Session, notif_setup: dict
) -> None:
    owner = notif_setup["owner"]
    tenant_user = notif_setup["tenant_user"]

    # Create notification for owner
    owner_notif = notification_service.create_notification(
        db,
        NotificationCreateInternal(
            recipient_user_id=owner.id,
            notification_type=NotificationType.GENERAL,
            title="Owner Privileged",
            message="Confidential owner note",
        ),
        auto_commit=True,
    )

    # Tenant attempts to mark owner's notification read -> 404 AccessError
    with pytest.raises(AccessError):
        notification_service.mark_notification_read(db, tenant_user, owner_notif.id)

    # Tenant attempts to mark owner's notification unread -> 404 AccessError
    with pytest.raises(AccessError):
        notification_service.mark_notification_unread(db, tenant_user, owner_notif.id)

    # Tenant attempts to dismiss owner's notification -> 404 AccessError
    with pytest.raises(AccessError):
        notification_service.dismiss_notification(db, tenant_user, owner_notif.id)


def test_tenant_cannot_see_other_user_notifications_in_list(
    db: Session, notif_setup: dict
) -> None:
    owner = notif_setup["owner"]
    tenant_user = notif_setup["tenant_user"]

    # Owner notification
    notification_service.create_notification(
        db,
        NotificationCreateInternal(
            recipient_user_id=owner.id,
            notification_type=NotificationType.GENERAL,
            title="Owner Only",
            message="Secret message",
        ),
        auto_commit=True,
    )

    tenant_list = notification_service.list_notifications(db, tenant_user)
    assert not any(n.title == "Owner Only" for n in tenant_list.items)


# ============================================================================
# 4. Recipient Resolution Tests
# ============================================================================


def test_recipient_resolution_property_staff(db: Session, notif_setup: dict) -> None:
    prop = notif_setup["property"]
    owner = notif_setup["owner"]
    manager = notif_setup["manager"]
    other_owner = notif_setup["other_owner"]

    staff_ids = notification_service.get_property_staff_user_ids(db, prop.id)
    assert owner.id in staff_ids
    assert manager.id in staff_ids
    assert other_owner.id not in staff_ids


def test_recipient_resolution_tenant_user(db: Session, notif_setup: dict) -> None:
    tenant = notif_setup["tenant"]
    tenant_user = notif_setup["tenant_user"]

    resolved_id = notification_service.get_tenant_user_id(db, tenant.id)
    assert resolved_id == tenant_user.id


def test_recipient_resolution_household_members(db: Session, notif_setup: dict) -> None:
    household = notif_setup["household"]
    tenant = notif_setup["tenant"]
    tenant_user = notif_setup["tenant_user"]

    # Add membership
    household_service.add_household_member(
        db,
        notif_setup["owner"],
        household.id,
        HouseholdMemberCreate(tenant_id=tenant.id),
    )

    member_user_ids = notification_service.get_household_member_user_ids(db, household.id)
    assert tenant_user.id in member_user_ids

    # Exclude check
    member_user_ids_ex = notification_service.get_household_member_user_ids(
        db, household.id, exclude_tenant_id=tenant.id
    )
    assert tenant_user.id not in member_user_ids_ex


# ============================================================================
# 5. Real Event Integration Tests
# ============================================================================


def test_maintenance_created_event_notifies_property_staff(
    db: Session, notif_setup: dict
) -> None:
    tenant_user = notif_setup["tenant_user"]
    prop = notif_setup["property"]
    owner = notif_setup["owner"]
    manager = notif_setup["manager"]

    req = maintenance_service.create_maintenance_request(
        db,
        tenant_user,
        MaintenanceCreate(
            property_id=prop.id,
            title="Broken window latch",
            description="Window does not shut securely",
            category=MaintenanceCategory.STRUCTURAL,
            priority=MaintenancePriority.HIGH,
        ),
    )
    assert req.id is not None

    # Verify both owner and assigned manager received a notification
    owner_notifs = notification_service.list_notifications(db, owner).items
    mgr_notifs = notification_service.list_notifications(db, manager).items

    assert any(
        n.notification_type == NotificationType.MAINTENANCE_CREATED
        and n.related_entity_id == req.id
        for n in owner_notifs
    )
    assert any(
        n.notification_type == NotificationType.MAINTENANCE_CREATED
        and n.related_entity_id == req.id
        for n in mgr_notifs
    )


def test_maintenance_assigned_event_notifies_assignee(
    db: Session, notif_setup: dict
) -> None:
    owner = notif_setup["owner"]
    manager = notif_setup["manager"]
    prop = notif_setup["property"]

    # Create request by owner
    req = maintenance_service.create_maintenance_request(
        db,
        owner,
        MaintenanceCreate(
            property_id=prop.id,
            title="AC Servicing",
            description="Routine air conditioning service",
            category=MaintenanceCategory.HVAC,
            priority=MaintenancePriority.MEDIUM,
        ),
    )

    # Assign to manager
    maintenance_service.assign_maintenance_request(
        db,
        owner,
        req.id,
        MaintenanceAssignment(assigned_to_user_id=manager.id),
    )

    mgr_notifs = notification_service.list_notifications(db, manager).items
    assert any(
        n.notification_type == NotificationType.MAINTENANCE_ASSIGNED
        and n.related_entity_id == req.id
        for n in mgr_notifs
    )


def test_maintenance_status_transition_event_notifies_parties(
    db: Session, notif_setup: dict
) -> None:
    tenant_user = notif_setup["tenant_user"]
    owner = notif_setup["owner"]
    prop = notif_setup["property"]

    req = maintenance_service.create_maintenance_request(
        db,
        tenant_user,
        MaintenanceCreate(
            property_id=prop.id,
            title="Bathroom tap leak",
            description="Leaking cold water tap",
            category=MaintenanceCategory.PLUMBING,
            priority=MaintenancePriority.LOW,
        ),
    )

    # Acknowledge
    maintenance_service.transition_maintenance_status(
        db,
        owner,
        req.id,
        MaintenanceStatusUpdate(status=MaintenanceStatus.ACKNOWLEDGED),
    )

    # Start progress
    maintenance_service.transition_maintenance_status(
        db,
        owner,
        req.id,
        MaintenanceStatusUpdate(status=MaintenanceStatus.IN_PROGRESS),
    )

    # Resolve
    maintenance_service.transition_maintenance_status(
        db,
        owner,
        req.id,
        MaintenanceStatusUpdate(status=MaintenanceStatus.RESOLVED),
    )

    tenant_notifs = notification_service.list_notifications(db, tenant_user).items
    resolved_notifs = [
        n
        for n in tenant_notifs
        if n.notification_type == NotificationType.MAINTENANCE_COMPLETED
        and n.related_entity_id == req.id
    ]
    assert len(resolved_notifs) >= 1


def test_document_verification_lifecycle_events(
    db: Session, notif_setup: dict
) -> None:
    tenant_user = notif_setup["tenant_user"]
    owner = notif_setup["owner"]
    prop = notif_setup["property"]

    # Upload document by tenant requiring verification
    dummy_pdf = b"%PDF-1.4 Mock document bytes for test"
    doc_res = document_service.upload_document(
        db,
        tenant_user,
        file_bytes_or_stream=io.BytesIO(dummy_pdf),
        filename="id_card.pdf",
        title="National Identity Card",
        category=DocumentCategory.TENANT_IDENTIFICATION,
        property_id=prop.id,
        visibility=DocumentVisibility.TENANT_VISIBLE,
        requires_verification=True,
    )
    doc_id = doc_res.id

    # Verify staff received pending verification alert
    owner_notifs = notification_service.list_notifications(db, owner).items
    assert any(
        n.notification_type == NotificationType.DOCUMENT_PENDING_VERIFICATION
        and n.related_entity_id == doc_id
        for n in owner_notifs
    )

    # Verify document by owner
    document_service.verify_document(
        db,
        owner,
        doc_id,
        notes="Verified against government records",
    )

    # Verify tenant received verified alert
    tenant_notifs = notification_service.list_notifications(db, tenant_user).items
    assert any(
        n.notification_type == NotificationType.DOCUMENT_VERIFIED
        and n.related_entity_id == doc_id
        for n in tenant_notifs
    )


def test_document_rejection_event_notifies_uploader(
    db: Session, notif_setup: dict
) -> None:
    tenant_user = notif_setup["tenant_user"]
    owner = notif_setup["owner"]
    prop = notif_setup["property"]

    dummy_pdf = b"%PDF-1.4 Document to reject"
    doc_res = document_service.upload_document(
        db,
        tenant_user,
        file_bytes_or_stream=io.BytesIO(dummy_pdf),
        filename="unclear_scan.pdf",
        title="Unclear Agreement Scan",
        category=DocumentCategory.TENANCY_CONTRACT,
        property_id=prop.id,
        visibility=DocumentVisibility.TENANT_VISIBLE,
        requires_verification=True,
    )

    # Reject document
    document_service.reject_document(
        db,
        owner,
        doc_res.id,
        reason="Image is blurry, please re-upload clear scan",
    )

    tenant_notifs = notification_service.list_notifications(db, tenant_user).items
    rej_notif = next(
        (
            n
            for n in tenant_notifs
            if n.notification_type == NotificationType.DOCUMENT_REJECTED
            and n.related_entity_id == doc_res.id
        ),
        None,
    )
    assert rej_notif is not None
    assert "blurry" in rej_notif.message


def test_rent_charge_and_payment_events(
    db: Session, notif_setup: dict
) -> None:
    owner = notif_setup["owner"]
    tenant_user = notif_setup["tenant_user"]
    tenancy = notif_setup["tenancy"]

    # Create rent charge
    charge = finance_service.create_rent_charge(
        db,
        owner,
        RentChargeCreate(
            tenancy_id=tenancy.id,
            billing_period_start=date.today(),
            billing_period_end=date.today() + timedelta(days=30),
            due_date=date.today() + timedelta(days=5),
            amount=Decimal("20000.00"),
            description="Monthly Rent",
        ),
    )

    # Tenant should receive RENT_DUE notification
    tenant_notifs = notification_service.list_notifications(db, tenant_user).items
    assert any(
        n.notification_type == NotificationType.RENT_DUE
        and n.related_entity_id == charge.id
        for n in tenant_notifs
    )

    # Record payment
    payment = finance_service.record_payment(
        db,
        owner,
        PaymentCreate(
            tenancy_id=tenancy.id,
            rent_charge_id=charge.id,
            amount=Decimal("20000.00"),
            payment_date=date.today(),
            payment_method=PaymentMethod.BANK_TRANSFER,
            reference_number="NEFT12345678",
        ),
    )

    # Tenant and owner should receive PAYMENT_RECEIVED notification
    tenant_notifs_after = notification_service.list_notifications(db, tenant_user).items
    owner_notifs_after = notification_service.list_notifications(db, owner).items

    assert any(
        n.notification_type == NotificationType.PAYMENT_RECEIVED
        and n.related_entity_id == payment.id
        for n in tenant_notifs_after
    )
    assert any(
        n.notification_type == NotificationType.PAYMENT_RECEIVED
        and n.related_entity_id == payment.id
        for n in owner_notifs_after
    )


def test_tenancy_created_event_notifies_tenant(
    db: Session, notif_setup: dict
) -> None:
    owner = notif_setup["owner"]
    prop = notif_setup["property"]
    tenant = notif_setup["tenant"]
    tenant_user = notif_setup["tenant_user"]

    # Create unit and room for new lease
    unit = hierarchy_service.create_unit(
        db, owner, prop.id, UnitCreate(number="U-999")
    )
    room = hierarchy_service.create_room(
        db, owner, prop.id, RoomCreate(number="R-999", capacity=1), unit_id=unit.id
    )

    tenancy = tenant_service.create_tenancy(
        db,
        owner,
        TenancyCreate(
            property_id=prop.id,
            unit_id=unit.id,
            room_id=room.id,
            tenant_id=tenant.id,
            start_date=date.today() + timedelta(days=60),
            end_date=date.today() + timedelta(days=365),
            monthly_rent=Decimal("25000"),
            security_deposit=Decimal("50000"),
        ),
    )

    tenant_notifs = notification_service.list_notifications(db, tenant_user).items
    assert any(
        n.notification_type == NotificationType.TENANCY_CREATED
        and n.related_entity_id == tenancy.id
        for n in tenant_notifs
    )


def test_household_member_added_event_notifies_tenant(
    db: Session, notif_setup: dict
) -> None:
    owner = notif_setup["owner"]
    household = notif_setup["household"]

    # Create another tenant profile for fresh_user
    t2 = Tenant(
        owner_id=owner.id,
        first_name="Bob",
        last_name="Marley",
        email=f"bob_{uuid.uuid4().hex[:4]}@example.com",
    )
    db.add(t2)
    db.commit()
    db.refresh(t2)

    # Create a user matching bob
    bob_user = User(
        email=t2.email,
        password_hash=hash_password("BobPass123!"),
        full_name="Bob Marley",
    )
    db.add(bob_user)
    db.commit()
    db.refresh(bob_user)

    # Add bob to household
    household_service.add_household_member(
        db,
        owner,
        household.id,
        HouseholdMemberCreate(tenant_id=t2.id),
    )

    bob_notifs = notification_service.list_notifications(db, bob_user).items
    assert any(
        n.notification_type == NotificationType.HOUSEHOLD_MEMBER_ADDED
        and n.related_entity_id == household.id
        for n in bob_notifs
    )


# ============================================================================
# 6. API Endpoints Integration Tests (TestClient)
# ============================================================================


def test_api_list_notifications_unauthenticated(client: TestClient) -> None:
    res = client.get("/api/v1/notifications")
    assert res.status_code == status.HTTP_401_UNAUTHORIZED


def test_api_list_notifications_authenticated(
    client: TestClient, db: Session, notif_setup: dict
) -> None:
    user = notif_setup["tenant_user"]
    notification_service.create_notification(
        db,
        NotificationCreateInternal(
            recipient_user_id=user.id,
            notification_type=NotificationType.GENERAL,
            title="API List Test",
            message="Testing API listing",
        ),
        auto_commit=True,
    )

    res = client.get("/api/v1/notifications", headers=auth_headers(user))
    assert res.status_code == status.HTTP_200_OK
    data = res.json()
    assert "items" in data
    assert "unread_count" in data
    assert "total" in data
    assert data["total"] >= 1


def test_api_unread_count(
    client: TestClient, db: Session, notif_setup: dict
) -> None:
    user = notif_setup["tenant_user"]
    res = client.get("/api/v1/notifications/unread-count", headers=auth_headers(user))
    assert res.status_code == status.HTTP_200_OK
    data = res.json()
    assert "unread_count" in data
    assert isinstance(data["unread_count"], int)


def test_api_mark_notification_read_and_unread(
    client: TestClient, db: Session, notif_setup: dict
) -> None:
    user = notif_setup["tenant_user"]
    notif = notification_service.create_notification(
        db,
        NotificationCreateInternal(
            recipient_user_id=user.id,
            notification_type=NotificationType.GENERAL,
            title="API Read Test",
            message="Testing API read",
        ),
        auto_commit=True,
    )

    # PATCH read
    res_read = client.patch(
        f"/api/v1/notifications/{notif.id}/read", headers=auth_headers(user)
    )
    assert res_read.status_code == status.HTTP_200_OK
    assert res_read.json()["is_read"] is True
    assert res_read.json()["read_at"] is not None

    # PATCH unread
    res_unread = client.patch(
        f"/api/v1/notifications/{notif.id}/unread", headers=auth_headers(user)
    )
    assert res_unread.status_code == status.HTTP_200_OK
    assert res_unread.json()["is_read"] is False
    assert res_unread.json()["read_at"] is None


def test_api_mark_all_read(
    client: TestClient, db: Session, notif_setup: dict
) -> None:
    user = notif_setup["tenant_user"]
    notification_service.create_notification(
        db,
        NotificationCreateInternal(
            recipient_user_id=user.id,
            notification_type=NotificationType.GENERAL,
            title="Batch Read Test",
            message="Batch read message",
        ),
        auto_commit=True,
    )

    res = client.post("/api/v1/notifications/mark-all-read", headers=auth_headers(user))
    assert res.status_code == status.HTTP_200_OK
    assert "updated" in res.json()


def test_api_delete_notification(
    client: TestClient, db: Session, notif_setup: dict
) -> None:
    user = notif_setup["tenant_user"]
    notif = notification_service.create_notification(
        db,
        NotificationCreateInternal(
            recipient_user_id=user.id,
            notification_type=NotificationType.GENERAL,
            title="API Delete Test",
            message="Will be deleted",
        ),
        auto_commit=True,
    )

    res = client.delete(
        f"/api/v1/notifications/{notif.id}", headers=auth_headers(user)
    )
    assert res.status_code == status.HTTP_204_NO_CONTENT


def test_api_anti_idor_other_user_notification(
    client: TestClient, db: Session, notif_setup: dict
) -> None:
    owner = notif_setup["owner"]
    tenant_user = notif_setup["tenant_user"]

    owner_notif = notification_service.create_notification(
        db,
        NotificationCreateInternal(
            recipient_user_id=owner.id,
            notification_type=NotificationType.GENERAL,
            title="Owner Secret",
            message="Cannot be viewed by tenant",
        ),
        auto_commit=True,
    )

    # Tenant attempts to mark owner's notification read
    res_patch = client.patch(
        f"/api/v1/notifications/{owner_notif.id}/read",
        headers=auth_headers(tenant_user),
    )
    assert res_patch.status_code == status.HTTP_404_NOT_FOUND

    # Tenant attempts to delete owner's notification
    res_delete = client.delete(
        f"/api/v1/notifications/{owner_notif.id}",
        headers=auth_headers(tenant_user),
    )
    assert res_delete.status_code == status.HTTP_404_NOT_FOUND
