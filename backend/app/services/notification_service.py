"""Notification domain service.

Provides centralized notification creation, recipient scoping, pagination,
anti-IDOR access enforcement, unread counting, status transitions, and
event-driven triggers across platform entities.
"""

from __future__ import annotations

import logging
import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models.enums import NotificationPriority, NotificationType
from app.models.household import HouseholdMembership, HouseholdMembershipStatus
from app.models.notification import Notification
from app.models.property import Property, PropertyManager
from app.models.tenant import Tenant
from app.models.user import User
from app.schemas.common import validate_page
from app.schemas.notification import (
    NotificationCreateInternal,
    NotificationListResponse,
    NotificationResponse,
)
from app.services.access import AccessError

logger = logging.getLogger(__name__)


def _utc_now() -> datetime:
    return datetime.now(UTC)


# ============================================================================
# Core Notification Operations
# ============================================================================


def create_notification(
    db: Session,
    payload: NotificationCreateInternal,
    *,
    auto_commit: bool = False,
) -> Notification:
    """Create an in-app notification with optional deduplication.

    If a deduplication key is provided and an existing notification with the
    same key exists for the recipient, the creation is skipped or returned.
    """
    if payload.deduplication_key:
        existing = db.scalar(
            select(Notification).where(
                Notification.recipient_user_id == payload.recipient_user_id,
                Notification.deduplication_key == payload.deduplication_key,
            )
        )
        if existing is not None:
            return existing

    notification = Notification(
        recipient_user_id=payload.recipient_user_id,
        notification_type=payload.notification_type,
        priority=payload.priority,
        title=payload.title.strip(),
        message=payload.message.strip(),
        is_read=False,
        read_at=None,
        related_entity_type=payload.related_entity_type,
        related_entity_id=payload.related_entity_id,
        target_route=payload.target_route,
        deduplication_key=payload.deduplication_key,
        extra_data=payload.extra_data,
    )
    db.add(notification)

    if auto_commit:
        db.commit()
        db.refresh(notification)
    else:
        db.flush()

    return notification


def create_notifications_batch(
    db: Session,
    notifications_data: list[NotificationCreateInternal],
    *,
    auto_commit: bool = False,
) -> list[Notification]:
    """Create multiple notifications in a batch."""
    created: list[Notification] = []
    for item in notifications_data:
        notif = create_notification(db, item, auto_commit=False)
        created.append(notif)

    if auto_commit:
        db.commit()
        for n in created:
            db.refresh(n)
    else:
        db.flush()

    return created


def list_notifications(
    db: Session,
    user: User,
    *,
    is_read: bool | None = None,
    page: int = 1,
    limit: int = 20,
) -> NotificationListResponse:
    """List notifications strictly scoped to the authenticated recipient."""
    page, limit = validate_page(page, limit)

    query = select(Notification).where(Notification.recipient_user_id == user.id)

    if is_read is not None:
        query = query.where(Notification.is_read == is_read)

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    pages = (total + limit - 1) // limit if limit > 0 else 0

    unread_count = (
        db.scalar(
            select(func.count())
            .select_from(Notification)
            .where(
                Notification.recipient_user_id == user.id,
                Notification.is_read.is_(False),
            )
        )
        or 0
    )

    items_records = db.scalars(
        query.order_by(Notification.created_at.desc())
        .offset((page - 1) * limit)
        .limit(limit)
    ).all()

    items = [NotificationResponse.model_validate(n) for n in items_records]

    return NotificationListResponse(
        items=items,
        total=total,
        unread_count=unread_count,
        page=page,
        limit=limit,
        pages=pages,
    )


def get_unread_count(db: Session, user: User) -> int:
    """Return the unread notification count for the authenticated user."""
    count = db.scalar(
        select(func.count())
        .select_from(Notification)
        .where(
            Notification.recipient_user_id == user.id,
            Notification.is_read.is_(False),
        )
    )
    return count or 0


def require_notification_access(
    db: Session,
    user: User,
    notification_id: uuid.UUID,
) -> Notification:
    """Return notification if owned by the user, or raise 404 AccessError (anti-IDOR)."""
    notification = db.get(Notification, notification_id)
    if notification is None or notification.recipient_user_id != user.id:
        raise AccessError("Notification not found")
    return notification


def mark_notification_read(
    db: Session,
    user: User,
    notification_id: uuid.UUID,
) -> NotificationResponse:
    """Mark a notification as read and record the read timestamp."""
    notification = require_notification_access(db, user, notification_id)

    if not notification.is_read:
        notification.is_read = True
        notification.read_at = _utc_now()
        db.commit()
        db.refresh(notification)

    return NotificationResponse.model_validate(notification)


def mark_notification_unread(
    db: Session,
    user: User,
    notification_id: uuid.UUID,
) -> NotificationResponse:
    """Mark a notification as unread and clear the read timestamp."""
    notification = require_notification_access(db, user, notification_id)

    if notification.is_read:
        notification.is_read = False
        notification.read_at = None
        db.commit()
        db.refresh(notification)

    return NotificationResponse.model_validate(notification)


def mark_all_notifications_read(db: Session, user: User) -> int:
    """Mark all unread notifications of the user as read."""
    now = _utc_now()
    result = db.execute(
        update(Notification)
        .where(
            Notification.recipient_user_id == user.id,
            Notification.is_read.is_(False),
        )
        .values(
            is_read=True,
            read_at=now,
            updated_at=now,
        )
    )
    db.commit()
    rowcount = getattr(result, "rowcount", 0)
    return int(rowcount or 0)


def dismiss_notification(
    db: Session,
    user: User,
    notification_id: uuid.UUID,
) -> None:
    """Permanently delete / dismiss a notification belonging to the user."""
    notification = require_notification_access(db, user, notification_id)
    db.delete(notification)
    db.commit()


# ============================================================================
# Recipient Resolution Helpers
# ============================================================================


def get_property_staff_user_ids(
    db: Session,
    property_id: uuid.UUID,
) -> set[uuid.UUID]:
    """Return the set of User IDs representing the owner and assigned managers for a property."""
    prop = db.get(Property, property_id)
    if prop is None:
        return set()

    staff_ids: set[uuid.UUID] = {prop.owner_id}

    manager_user_ids = db.scalars(
        select(PropertyManager.user_id).where(
            PropertyManager.property_id == property_id
        )
    ).all()
    staff_ids.update(manager_user_ids)

    return staff_ids


def get_tenant_user_id(
    db: Session,
    tenant_id: uuid.UUID,
) -> uuid.UUID | None:
    """Find the platform User ID linked to a Tenant by matching registered email."""
    tenant = db.get(Tenant, tenant_id)
    if tenant is None:
        return None

    user = db.scalar(select(User).where(User.email == tenant.email))
    return user.id if user else None


def get_household_member_user_ids(
    db: Session,
    household_id: uuid.UUID,
    *,
    exclude_tenant_id: uuid.UUID | None = None,
) -> set[uuid.UUID]:
    """Return platform User IDs for all active members of a household."""
    memberships_query = select(HouseholdMembership).where(
        HouseholdMembership.household_id == household_id,
        HouseholdMembership.status == HouseholdMembershipStatus.ACTIVE,
    )
    if exclude_tenant_id is not None:
        memberships_query = memberships_query.where(
            HouseholdMembership.tenant_id != exclude_tenant_id
        )

    memberships = db.scalars(memberships_query).all()
    user_ids: set[uuid.UUID] = set()

    for m in memberships:
        u_id = get_tenant_user_id(db, m.tenant_id)
        if u_id is not None:
            user_ids.add(u_id)

    return user_ids


# ============================================================================
# Safe Event-Driven Notification Dispatchers
# ============================================================================


def notify_maintenance_created(
    db: Session,
    maintenance_request_id: uuid.UUID,
    property_id: uuid.UUID,
    title: str,
    reporter_user_id: uuid.UUID,
) -> None:
    """Notify property owner/managers that a new maintenance request was submitted."""
    try:
        staff_ids = get_property_staff_user_ids(db, property_id)
        # Don't notify the reporter if they happen to be staff
        staff_ids.discard(reporter_user_id)

        for staff_id in staff_ids:
            create_notification(
                db,
                NotificationCreateInternal(
                    recipient_user_id=staff_id,
                    notification_type=NotificationType.MAINTENANCE_CREATED,
                    priority=NotificationPriority.HIGH,
                    title="New Maintenance Request",
                    message=f"A new maintenance request '{title}' has been submitted.",
                    related_entity_type="maintenance_request",
                    related_entity_id=maintenance_request_id,
                    target_route="maintenance",
                    deduplication_key=f"maint_created_{maintenance_request_id}_{staff_id}",
                ),
            )
    except Exception as exc:  # pragma: no cover
        logger.warning("Failed to dispatch maintenance_created notification: %s", exc)


def notify_maintenance_assigned(
    db: Session,
    maintenance_request_id: uuid.UUID,
    assigned_user_id: uuid.UUID,
    title: str,
) -> None:
    """Notify an assigned staff member about their maintenance assignment."""
    try:
        create_notification(
            db,
            NotificationCreateInternal(
                recipient_user_id=assigned_user_id,
                notification_type=NotificationType.MAINTENANCE_ASSIGNED,
                priority=NotificationPriority.HIGH,
                title="Maintenance Request Assigned",
                message=f"You have been assigned to maintenance request '{title}'.",
                related_entity_type="maintenance_request",
                related_entity_id=maintenance_request_id,
                target_route="maintenance",
                deduplication_key=f"maint_assigned_{maintenance_request_id}_{assigned_user_id}",
            ),
        )
    except Exception as exc:  # pragma: no cover
        logger.warning("Failed to dispatch maintenance_assigned notification: %s", exc)


def notify_maintenance_status_changed(
    db: Session,
    maintenance_request_id: uuid.UUID,
    new_status: str,
    title: str,
    recipient_user_ids: set[uuid.UUID],
) -> None:
    """Notify relevant parties (e.g. tenant or staff) about a maintenance status update."""
    try:
        is_completed = new_status in {"RESOLVED", "CLOSED"}
        n_type = (
            NotificationType.MAINTENANCE_COMPLETED
            if is_completed
            else NotificationType.MAINTENANCE_STATUS_CHANGED
        )

        for r_id in recipient_user_ids:
            create_notification(
                db,
                NotificationCreateInternal(
                    recipient_user_id=r_id,
                    notification_type=n_type,
                    priority=NotificationPriority.NORMAL,
                    title=f"Maintenance {new_status.replace('_', ' ').title()}",
                    message=f"Maintenance request '{title}' status changed to {new_status}.",
                    related_entity_type="maintenance_request",
                    related_entity_id=maintenance_request_id,
                    target_route="maintenance",
                    deduplication_key=f"maint_status_{maintenance_request_id}_{new_status}_{r_id}",
                ),
            )
    except Exception as exc:  # pragma: no cover
        logger.warning("Failed to dispatch maintenance_status notification: %s", exc)


def notify_document_uploaded(
    db: Session,
    document_id: uuid.UUID,
    property_id: uuid.UUID | None,
    document_title: str,
    uploader_user_id: uuid.UUID,
) -> None:
    """Notify property staff that a document was uploaded and requires verification."""
    if property_id is None:
        return
    try:
        staff_ids = get_property_staff_user_ids(db, property_id)
        staff_ids.discard(uploader_user_id)

        for staff_id in staff_ids:
            create_notification(
                db,
                NotificationCreateInternal(
                    recipient_user_id=staff_id,
                    notification_type=NotificationType.DOCUMENT_PENDING_VERIFICATION,
                    priority=NotificationPriority.NORMAL,
                    title="Document Awaiting Verification",
                    message=f"Document '{document_title}' was uploaded and requires verification.",
                    related_entity_type="document",
                    related_entity_id=document_id,
                    target_route="documents",
                    deduplication_key=f"doc_pending_{document_id}_{staff_id}",
                ),
            )
    except Exception as exc:  # pragma: no cover
        logger.warning("Failed to dispatch document_uploaded notification: %s", exc)


def notify_document_verified_or_rejected(
    db: Session,
    document_id: uuid.UUID,
    document_title: str,
    is_verified: bool,
    recipient_user_id: uuid.UUID,
    rejection_reason: str | None = None,
) -> None:
    """Notify the document uploader that their document was verified or rejected."""
    try:
        n_type = (
            NotificationType.DOCUMENT_VERIFIED
            if is_verified
            else NotificationType.DOCUMENT_REJECTED
        )
        status_text = "verified" if is_verified else "rejected"
        msg = f"Your document '{document_title}' has been {status_text}."
        if rejection_reason and not is_verified:
            msg += f" Reason: {rejection_reason}"

        create_notification(
            db,
            NotificationCreateInternal(
                recipient_user_id=recipient_user_id,
                notification_type=n_type,
                priority=NotificationPriority.NORMAL,
                title=f"Document {'Verified' if is_verified else 'Rejected'}",
                message=msg,
                related_entity_type="document",
                related_entity_id=document_id,
                target_route="documents",
                deduplication_key=f"doc_verify_{document_id}_{status_text}_{recipient_user_id}",
            ),
        )
    except Exception as exc:  # pragma: no cover
        logger.warning("Failed to dispatch document_verified notification: %s", exc)


def notify_payment_recorded(
    db: Session,
    payment_id: uuid.UUID,
    property_id: uuid.UUID | None,
    tenant_id: uuid.UUID,
    amount_str: str,
    receipt_number: str,
) -> None:
    """Notify tenant and property staff of recorded payment."""
    try:
        tenant_user_id = get_tenant_user_id(db, tenant_id)
        if tenant_user_id:
            create_notification(
                db,
                NotificationCreateInternal(
                    recipient_user_id=tenant_user_id,
                    notification_type=NotificationType.PAYMENT_RECEIVED,
                    priority=NotificationPriority.NORMAL,
                    title="Payment Confirmed",
                    message=(
                        f"Payment of ₹{amount_str} (Receipt: {receipt_number}) "
                        "recorded successfully."
                    ),
                    related_entity_type="payment",
                    related_entity_id=payment_id,
                    target_route="finance",
                    deduplication_key=f"pay_tenant_{payment_id}_{tenant_user_id}",
                ),
            )

        if property_id:
            staff_ids = get_property_staff_user_ids(db, property_id)
            if tenant_user_id:
                staff_ids.discard(tenant_user_id)

            for s_id in staff_ids:
                create_notification(
                    db,
                    NotificationCreateInternal(
                        recipient_user_id=s_id,
                        notification_type=NotificationType.PAYMENT_RECEIVED,
                        priority=NotificationPriority.LOW,
                        title="Rent Payment Received",
                        message=f"Payment of ₹{amount_str} received (Receipt: {receipt_number}).",
                        related_entity_type="payment",
                        related_entity_id=payment_id,
                        target_route="finance",
                        deduplication_key=f"pay_staff_{payment_id}_{s_id}",
                    ),
                )
    except Exception as exc:  # pragma: no cover
        logger.warning("Failed to dispatch payment_recorded notification: %s", exc)


def notify_rent_charge_created(
    db: Session,
    rent_charge_id: uuid.UUID,
    tenant_id: uuid.UUID,
    amount_str: str,
    due_date_str: str,
) -> None:
    """Notify tenant when a rent charge is created."""
    try:
        tenant_user_id = get_tenant_user_id(db, tenant_id)
        if tenant_user_id:
            create_notification(
                db,
                NotificationCreateInternal(
                    recipient_user_id=tenant_user_id,
                    notification_type=NotificationType.RENT_DUE,
                    priority=NotificationPriority.NORMAL,
                    title="Rent Charge Generated",
                    message=f"Rent charge of ₹{amount_str} is due on {due_date_str}.",
                    related_entity_type="rent_charge",
                    related_entity_id=rent_charge_id,
                    target_route="finance",
                    deduplication_key=f"rent_due_{rent_charge_id}_{tenant_user_id}",
                ),
            )
    except Exception as exc:  # pragma: no cover
        logger.warning("Failed to dispatch rent_charge notification: %s", exc)


def notify_tenancy_created(
    db: Session,
    tenancy_id: uuid.UUID,
    tenant_id: uuid.UUID,
    property_name: str,
    start_date_str: str,
) -> None:
    """Notify tenant when a new tenancy lease is established."""
    try:
        tenant_user_id = get_tenant_user_id(db, tenant_id)
        if tenant_user_id:
            create_notification(
                db,
                NotificationCreateInternal(
                    recipient_user_id=tenant_user_id,
                    notification_type=NotificationType.TENANCY_CREATED,
                    priority=NotificationPriority.NORMAL,
                    title="Tenancy Lease Created",
                    message=(
                        f"Your tenancy at {property_name} starting {start_date_str} "
                        "has been created."
                    ),
                    related_entity_type="tenancy",
                    related_entity_id=tenancy_id,
                    target_route="tenants",
                    deduplication_key=f"tenancy_created_{tenancy_id}_{tenant_user_id}",
                ),
            )
    except Exception as exc:  # pragma: no cover
        logger.warning("Failed to dispatch tenancy_created notification: %s", exc)


def notify_household_member_added(
    db: Session,
    household_id: uuid.UUID,
    household_name: str,
    tenant_id: uuid.UUID,
) -> None:
    """Notify tenant when they are added to a household."""
    try:
        tenant_user_id = get_tenant_user_id(db, tenant_id)
        if tenant_user_id:
            create_notification(
                db,
                NotificationCreateInternal(
                    recipient_user_id=tenant_user_id,
                    notification_type=NotificationType.HOUSEHOLD_MEMBER_ADDED,
                    priority=NotificationPriority.NORMAL,
                    title="Added to Household",
                    message=f"You have been added to the household '{household_name}'.",
                    related_entity_type="household",
                    related_entity_id=household_id,
                    target_route="households",
                    deduplication_key=f"hh_added_{household_id}_{tenant_user_id}",
                ),
            )
    except Exception as exc:  # pragma: no cover
        logger.warning("Failed to dispatch household_member_added notification: %s", exc)
