"""Phase 9 Documents & Agreements domain service layer.

Handles document upload, file storage coordination, relationship hierarchy validation,
RBAC / anti-IDOR authorization checks, verification workflow, expiry calculation,
archival lifecycle, and audit history.
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime
from typing import BinaryIO

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import (
    Bed,
    Building,
    Document,
    DocumentHistory,
    Household,
    MaintenanceRequest,
    Payment,
    Property,
    PropertyManager,
    RentCharge,
    Room,
    Tenancy,
    Tenant,
    Unit,
    User,
)
from app.models.enums import (
    DocumentAction,
    DocumentCategory,
    DocumentVerificationStatus,
    DocumentVisibility,
    HouseholdMembershipStatus,
)
from app.schemas.common import validate_page
from app.schemas.document import (
    DocumentDetailResponse,
    DocumentHistoryResponse,
    DocumentListResponse,
    DocumentResponse,
    DocumentStatsResponse,
    DocumentUpdate,
)
from app.services import notification_service
from app.services.access import AccessError, can_manage_property, is_admin
from app.services.document_storage import storage_service
from app.services.errors import ConflictError, ForbiddenError, NotFoundError, ValidationError


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _today() -> date:
    return datetime.now(UTC).date()


def _get_tenant_for_user(db: Session, user: User) -> Tenant | None:
    return db.scalar(select(Tenant).where(Tenant.email == user.email))


def _record_history(
    db: Session,
    document_id: uuid.UUID,
    actor_user_id: uuid.UUID,
    action: DocumentAction,
    details: str | None = None,
) -> DocumentHistory:
    history = DocumentHistory(
        document_id=document_id,
        actor_user_id=actor_user_id,
        action=action,
        details=details,
        created_at=_utc_now(),
    )
    db.add(history)
    return history


# ============================================================================
# Hierarchy & Entity Validation Helpers
# ============================================================================

def _validate_and_resolve_entities(  # noqa: C901
    db: Session,
    property_id: uuid.UUID | None,
    building_id: uuid.UUID | None,
    unit_id: uuid.UUID | None,
    room_id: uuid.UUID | None,
    bed_id: uuid.UUID | None,
    tenant_id: uuid.UUID | None,
    tenancy_id: uuid.UUID | None,
    household_id: uuid.UUID | None,
    maintenance_request_id: uuid.UUID | None,
    rent_charge_id: uuid.UUID | None,
    payment_id: uuid.UUID | None,
) -> tuple[
    Property | None,
    Building | None,
    Unit | None,
    Room | None,
    Bed | None,
    Tenant | None,
    Tenancy | None,
    Household | None,
    MaintenanceRequest | None,
    RentCharge | None,
    Payment | None,
]:
    """Validate all supplied entities for existence and hierarchical consistency.

    Infers property_id if omitted and ensures that sub-entities strictly belong
    to the property and each other.
    """
    prop: Property | None = None
    if property_id is not None:
        prop = db.get(Property, property_id)
        if prop is None:
            raise NotFoundError("Property not found.")

    b_obj: Building | None = None
    if building_id is not None:
        b_obj = db.get(Building, building_id)
        if b_obj is None:
            raise NotFoundError("Building not found.")
        if prop is not None and b_obj.property_id != prop.id:
            raise ConflictError("Building does not belong to the specified property.")
        if prop is None:
            prop = b_obj.property

    u_obj: Unit | None = None
    if unit_id is not None:
        u_obj = db.get(Unit, unit_id)
        if u_obj is None:
            raise NotFoundError("Unit not found.")
        if prop is not None and u_obj.property_id != prop.id:
            raise ConflictError("Unit does not belong to the specified property.")
        if b_obj is not None and u_obj.building_id != b_obj.id:
            raise ConflictError("Unit does not belong to the specified building.")
        if prop is None:
            prop = u_obj.property

    r_obj: Room | None = None
    if room_id is not None:
        r_obj = db.get(Room, room_id)
        if r_obj is None:
            raise NotFoundError("Room not found.")
        if prop is not None and r_obj.property_id != prop.id:
            raise ConflictError("Room does not belong to the specified property.")
        if u_obj is not None and r_obj.unit_id != u_obj.id:
            raise ConflictError("Room does not belong to the specified unit.")
        if prop is None:
            prop = r_obj.property

    bed_obj: Bed | None = None
    if bed_id is not None:
        bed_obj = db.get(Bed, bed_id)
        if bed_obj is None:
            raise NotFoundError("Bed not found.")
        if prop is not None and bed_obj.property_id != prop.id:
            raise ConflictError("Bed does not belong to the specified property.")
        if r_obj is not None and bed_obj.room_id != r_obj.id:
            raise ConflictError("Bed does not belong to the specified room.")
        if prop is None:
            prop = db.get(Property, bed_obj.property_id)

    t_obj: Tenant | None = None
    if tenant_id is not None:
        t_obj = db.get(Tenant, tenant_id)
        if t_obj is None:
            raise NotFoundError("Tenant not found.")

    tenancy_obj: Tenancy | None = None
    if tenancy_id is not None:
        tenancy_obj = db.get(Tenancy, tenancy_id)
        if tenancy_obj is None:
            raise NotFoundError("Tenancy not found.")
        if prop is not None and tenancy_obj.property_id != prop.id:
            raise ConflictError("Tenancy does not belong to the specified property.")
        if t_obj is not None and tenancy_obj.tenant_id != t_obj.id:
            raise ConflictError("Tenancy does not belong to the specified tenant.")
        if prop is None:
            prop = tenancy_obj.property
        if t_obj is None:
            t_obj = tenancy_obj.tenant

    hh_obj: Household | None = None
    if household_id is not None:
        hh_obj = db.get(Household, household_id)
        if hh_obj is None:
            raise NotFoundError("Household not found.")
        if prop is not None and hh_obj.property_id != prop.id:
            raise ConflictError("Household does not belong to the specified property.")
        if prop is None:
            prop = hh_obj.property

    m_obj: MaintenanceRequest | None = None
    if maintenance_request_id is not None:
        m_obj = db.get(MaintenanceRequest, maintenance_request_id)
        if m_obj is None:
            raise NotFoundError("Maintenance request not found.")
        if prop is not None and m_obj.property_id != prop.id:
            raise ConflictError("Maintenance request does not belong to the specified property.")
        if t_obj is not None and m_obj.tenant_id is not None and m_obj.tenant_id != t_obj.id:
            raise ConflictError("Maintenance request does not belong to the specified tenant.")
        if prop is None:
            prop = m_obj.property

    rc_obj: RentCharge | None = None
    if rent_charge_id is not None:
        rc_obj = db.get(RentCharge, rent_charge_id)
        if rc_obj is None:
            raise NotFoundError("Rent charge not found.")
        if prop is not None and rc_obj.property_id != prop.id:
            raise ConflictError("Rent charge does not belong to the specified property.")
        if tenancy_obj is not None and rc_obj.tenancy_id != tenancy_obj.id:
            raise ConflictError("Rent charge does not belong to the specified tenancy.")
        if t_obj is not None and rc_obj.tenant_id != t_obj.id:
            raise ConflictError("Rent charge does not belong to the specified tenant.")
        if prop is None:
            prop = rc_obj.property
        if tenancy_obj is None:
            tenancy_obj = rc_obj.tenancy
        if t_obj is None:
            t_obj = rc_obj.tenant

    p_obj: Payment | None = None
    if payment_id is not None:
        p_obj = db.get(Payment, payment_id)
        if p_obj is None:
            raise NotFoundError("Payment not found.")
        if (
            rc_obj is not None
            and p_obj.rent_charge_id is not None
            and p_obj.rent_charge_id != rc_obj.id
        ):
            raise ConflictError("Payment does not belong to the specified rent charge.")
        if tenancy_obj is not None and p_obj.tenancy_id != tenancy_obj.id:
            raise ConflictError("Payment does not belong to the specified tenancy.")
        if t_obj is not None and p_obj.tenant_id != t_obj.id:
            raise ConflictError("Payment does not belong to the specified tenant.")
        if prop is not None and p_obj.tenancy.property_id != prop.id:
            raise ConflictError("Payment does not belong to the specified property.")
        if prop is None:
            prop = p_obj.tenancy.property
        if tenancy_obj is None:
            tenancy_obj = p_obj.tenancy
        if t_obj is None:
            t_obj = p_obj.tenant

    return prop, b_obj, u_obj, r_obj, bed_obj, t_obj, tenancy_obj, hh_obj, m_obj, rc_obj, p_obj


# ============================================================================
# Authorization Helpers (Anti-IDOR / RBAC)
# ============================================================================

def require_document_access(  # noqa: C901
    db: Session,
    user: User,
    document_id: uuid.UUID,
    allow_archived: bool = True,
) -> Document:
    """Return document if the user is authorized to view it, else raise 404 AccessError.

    Enforces role-based visibility rules, entity relationship checks, and anti-IDOR
    isolation so callers never learn of documents outside their permitted scope.
    """
    doc = db.get(Document, document_id)
    if doc is None:
        raise AccessError("Document not found.")

    if is_admin(user):
        return doc

    # If document is archived, only authorized staff can access it
    is_staff = False
    if doc.property_id is not None:
        if doc.property and can_manage_property(db, user, doc.property):
            is_staff = True
    elif (user.has_role("property_owner") or user.has_role("property_manager")) and (
        doc.owner_user_id == user.id or doc.uploaded_by_user_id == user.id
    ):
        is_staff = True

    if doc.archived_at is not None:
        if not is_staff or not allow_archived:
            raise AccessError("Document not found.")
        return doc

    # Staff access to active documents
    if is_staff:
        return doc

    # Tenant / Non-staff access checks
    if user.has_role("tenant"):
        # 1. Tenant must never see OWNER_MANAGER_ONLY documents
        if doc.visibility == DocumentVisibility.OWNER_MANAGER_ONLY:
            raise AccessError("Document not found.")

        # 2. Uploader tenant can see their own uploaded documents
        if doc.uploaded_by_user_id == user.id:
            return doc

        tenant = _get_tenant_for_user(db, user)
        if tenant is None:
            raise AccessError("Document not found.")

        # 3. Document tied directly to tenant
        if doc.tenant_id is not None:
            if doc.tenant_id == tenant.id:
                return doc
            # Attached to another tenant -> strictly forbidden
            raise AccessError("Document not found.")

        # 4. Document tied to a tenancy
        if doc.tenancy_id is not None:
            tenancy = db.get(Tenancy, doc.tenancy_id)
            if tenancy and tenancy.tenant_id == tenant.id:
                return doc
            raise AccessError("Document not found.")

        # 5. Document tied to a maintenance request
        if doc.maintenance_request_id is not None:
            m = db.get(MaintenanceRequest, doc.maintenance_request_id)
            if m and (m.reported_by_user_id == user.id or m.tenant_id == tenant.id):
                return doc
            raise AccessError("Document not found.")

        # 6. Document tied to a household
        if doc.household_id is not None:
            from app.models.household import HouseholdMembership

            membership = db.scalar(
                select(HouseholdMembership).where(
                    HouseholdMembership.household_id == doc.household_id,
                    HouseholdMembership.tenant_id == tenant.id,
                    HouseholdMembership.status == HouseholdMembershipStatus.ACTIVE,
                )
            )
            if membership is not None:
                return doc
            raise AccessError("Document not found.")

        # 7. General property-level document (no specific tenant, tenancy, or maintenance request)
        if (
            doc.property_id is not None
            and doc.tenant_id is None
            and doc.tenancy_id is None
            and doc.maintenance_request_id is None
            and doc.rent_charge_id is None
            and doc.payment_id is None
        ):
            # Accessible if tenant has an active/valid tenancy on this property
            has_tenancy = db.scalar(
                select(Tenancy.id).where(
                    Tenancy.property_id == doc.property_id,
                    Tenancy.tenant_id == tenant.id,
                )
            )
            if has_tenancy is not None:
                return doc

        raise AccessError("Document not found.")

    # Generic check for other non-tenant users who uploaded or own the document
    if doc.owner_user_id == user.id or doc.uploaded_by_user_id == user.id:
        return doc

    raise AccessError("Document not found.")


def can_verify_or_archive_document(db: Session, user: User, doc: Document) -> bool:
    """Return True if user has authorized staff rights to verify, reject, or archive."""
    if is_admin(user):
        return True
    if doc.property_id is not None and doc.property:
        return can_manage_property(db, user, doc.property)
    return bool(
        (user.has_role("property_owner") or user.has_role("property_manager"))
        and (doc.owner_user_id == user.id or doc.uploaded_by_user_id == user.id)
    )


# ============================================================================
# Response Assemblers
# ============================================================================

def _build_history_response(entry: DocumentHistory) -> DocumentHistoryResponse:
    actor_name = entry.actor_user.full_name if entry.actor_user else None
    return DocumentHistoryResponse(
        id=entry.id,
        document_id=entry.document_id,
        actor_user_id=entry.actor_user_id,
        actor_name=actor_name,
        action=entry.action,
        details=entry.details,
        created_at=entry.created_at,
    )


def _build_document_response(doc: Document, db: Session) -> DocumentResponse:
    prop_name = doc.property.name if doc.property else None
    b_name = doc.building.name if doc.building else None
    u_name = doc.unit.number if doc.unit else None
    r_num = doc.room.number if doc.room else None
    bed_label = doc.bed.number if doc.bed else None
    t_name = doc.tenant.full_name if doc.tenant else None
    hh_name = doc.household.name if doc.household else None
    m_title = doc.maintenance_request.title if doc.maintenance_request else None

    uploaded_name = doc.uploaded_by_user.full_name if doc.uploaded_by_user else None
    verified_name = doc.verified_by_user.full_name if doc.verified_by_user else None

    is_expired = False
    if doc.expiry_date is not None and doc.expiry_date < _today():
        is_expired = True

    return DocumentResponse(
        id=doc.id,
        owner_user_id=doc.owner_user_id,
        property_id=doc.property_id,
        property_name=prop_name,
        building_id=doc.building_id,
        building_name=b_name,
        unit_id=doc.unit_id,
        unit_name=u_name,
        room_id=doc.room_id,
        room_number=r_num,
        bed_id=doc.bed_id,
        bed_label=bed_label,
        tenant_id=doc.tenant_id,
        tenant_name=t_name,
        tenancy_id=doc.tenancy_id,
        household_id=doc.household_id,
        household_name=hh_name,
        maintenance_request_id=doc.maintenance_request_id,
        maintenance_title=m_title,
        rent_charge_id=doc.rent_charge_id,
        payment_id=doc.payment_id,
        title=doc.title,
        description=doc.description,
        category=doc.category,
        original_filename=doc.original_filename,
        mime_type=doc.mime_type,
        file_extension=doc.file_extension,
        file_size_bytes=doc.file_size_bytes,
        visibility=doc.visibility,
        verification_status=doc.verification_status,
        expiry_date=doc.expiry_date,
        is_expired=is_expired,
        uploaded_by_user_id=doc.uploaded_by_user_id,
        uploaded_by_name=uploaded_name,
        verified_by_user_id=doc.verified_by_user_id,
        verified_by_name=verified_name,
        verified_at=doc.verified_at,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
        archived_at=doc.archived_at,
        is_archived=doc.archived_at is not None,
    )


def _build_detail_response(doc: Document, db: Session) -> DocumentDetailResponse:
    base = _build_document_response(doc, db)
    history_entries = db.scalars(
        select(DocumentHistory)
        .where(DocumentHistory.document_id == doc.id)
        .order_by(DocumentHistory.created_at.asc())
    ).all()
    history_responses = [_build_history_response(h) for h in history_entries]
    return DocumentDetailResponse(
        **base.model_dump(),
        history=history_responses,
    )


# ============================================================================
# Service Operations: Upload, Retrieve, Download, Update, Verify, Reject, Archive
# ============================================================================

def upload_document(  # noqa: C901
    db: Session,
    user: User,
    file_bytes_or_stream: BinaryIO,
    filename: str,
    title: str,
    category: DocumentCategory = DocumentCategory.OTHER,
    visibility: DocumentVisibility = DocumentVisibility.AUTHORIZED_PARTIES,
    description: str | None = None,
    property_id: uuid.UUID | None = None,
    building_id: uuid.UUID | None = None,
    unit_id: uuid.UUID | None = None,
    room_id: uuid.UUID | None = None,
    bed_id: uuid.UUID | None = None,
    tenant_id: uuid.UUID | None = None,
    tenancy_id: uuid.UUID | None = None,
    household_id: uuid.UUID | None = None,
    maintenance_request_id: uuid.UUID | None = None,
    rent_charge_id: uuid.UUID | None = None,
    payment_id: uuid.UUID | None = None,
    expiry_date: date | None = None,
    requires_verification: bool = True,
    client_content_type: str | None = None,
) -> DocumentResponse:
    """Coordinate file validation, storage writing, database transaction, and rollback."""
    # 1. Clean and validate title
    clean_title = title.strip() if title else ""
    if not clean_title:
        raise ValidationError("Document title is required and cannot be empty.")

    # 2. Check tenant role restrictions
    is_staff = (
        is_admin(user)
        or user.has_role("property_owner")
        or user.has_role("property_manager")
    )
    if not is_staff and user.has_role("tenant"):
        # Tenants cannot create OWNER_MANAGER_ONLY documents
        if visibility == DocumentVisibility.OWNER_MANAGER_ONLY:
            raise ForbiddenError("Tenants cannot set document visibility to OWNER_MANAGER_ONLY.")

        # Derive or enforce tenant's own identity
        tenant = _get_tenant_for_user(db, user)
        if tenant is None:
            raise ForbiddenError("Authenticated user does not have a linked tenant profile.")

        if tenant_id is not None and tenant_id != tenant.id:
            raise ForbiddenError("Tenants cannot upload documents for other tenants.")
        tenant_id = tenant.id

        if tenancy_id is not None:
            tenancy = db.get(Tenancy, tenancy_id)
            if tenancy is None or tenancy.tenant_id != tenant.id:
                raise ForbiddenError("Tenancy does not belong to the authenticated tenant.")

    # 3. Hierarchy and entity validation
    (
        prop_obj,
        b_obj,
        u_obj,
        r_obj,
        bed_obj,
        t_obj,
        tenancy_obj,
        hh_obj,
        m_obj,
        rc_obj,
        p_obj,
    ) = _validate_and_resolve_entities(
        db=db,
        property_id=property_id,
        building_id=building_id,
        unit_id=unit_id,
        room_id=room_id,
        bed_id=bed_id,
        tenant_id=tenant_id,
        tenancy_id=tenancy_id,
        household_id=household_id,
        maintenance_request_id=maintenance_request_id,
        rent_charge_id=rent_charge_id,
        payment_id=payment_id,
    )

    resolved_prop_id = prop_obj.id if prop_obj else None

    # Verify property access for staff
    if (
        is_staff
        and not is_admin(user)
        and prop_obj is not None
        and not can_manage_property(db, user, prop_obj)
    ):
        raise ForbiddenError("You do not have management access for this property.")

    # 4. Expiry date consistency check
    if (
        expiry_date is not None
        and tenancy_obj is not None
        and tenancy_obj.start_date
        and expiry_date < tenancy_obj.start_date
    ):
        raise ConflictError("Document expiry date cannot be earlier than tenancy start date.")

    # 5. Determine owner user ID and verification status
    if prop_obj is not None:
        owner_user_id = prop_obj.owner_id
    elif t_obj is not None:
        owner_user_id = t_obj.owner_id
    else:
        owner_user_id = user.id

    if not requires_verification:
        init_verification_status = DocumentVerificationStatus.NOT_REQUIRED
    else:
        init_verification_status = DocumentVerificationStatus.PENDING

    # 6. Save file to storage
    storage_key, clean_orig_name, ext, mime_type, total_size = storage_service.save_file(
        file_bytes_or_stream,
        filename,
        client_content_type=client_content_type,
    )

    # 7. Create database record with compensating transaction rollback on failure
    doc = Document(
        owner_user_id=owner_user_id,
        property_id=resolved_prop_id,
        building_id=b_obj.id if b_obj else None,
        unit_id=u_obj.id if u_obj else None,
        room_id=r_obj.id if r_obj else None,
        bed_id=bed_obj.id if bed_obj else None,
        tenant_id=t_obj.id if t_obj else None,
        tenancy_id=tenancy_obj.id if tenancy_obj else None,
        household_id=hh_obj.id if hh_obj else None,
        maintenance_request_id=m_obj.id if m_obj else None,
        rent_charge_id=rc_obj.id if rc_obj else None,
        payment_id=p_obj.id if p_obj else None,
        title=clean_title,
        description=description.strip() if description else None,
        category=category,
        original_filename=clean_orig_name,
        storage_key=storage_key,
        mime_type=mime_type,
        file_extension=ext,
        file_size_bytes=total_size,
        visibility=visibility,
        verification_status=init_verification_status,
        expiry_date=expiry_date,
        uploaded_by_user_id=user.id,
        created_at=_utc_now(),
        updated_at=_utc_now(),
    )

    try:
        db.add(doc)
        db.flush()
        _record_history(
            db,
            doc.id,
            user.id,
            DocumentAction.UPLOADED,
            f"Uploaded document '{clean_orig_name}' ({total_size} bytes)",
        )
        if doc.verification_status == DocumentVerificationStatus.PENDING and doc.property_id:
            notification_service.notify_document_uploaded(
                db, doc.id, doc.property_id, doc.title, user.id
            )
        db.commit()
        db.refresh(doc)
    except Exception:
        db.rollback()
        # Compensating cleanup: Delete physical stored file
        storage_service.delete_file(storage_key)
        raise

    return _build_document_response(doc, db)


def get_document(
    db: Session,
    user: User,
    document_id: uuid.UUID,
) -> DocumentDetailResponse:
    """Retrieve document details and audit history."""
    doc = require_document_access(db, user, document_id)
    return _build_detail_response(doc, db)


def get_document_for_download(
    db: Session,
    user: User,
    document_id: uuid.UUID,
) -> tuple[Document, BinaryIO]:
    """Retrieve authorized document and open file stream for safe downloading."""
    doc = require_document_access(db, user, document_id)
    file_stream = storage_service.open_file(doc.storage_key)

    # Record download history
    _record_history(
        db,
        doc.id,
        user.id,
        DocumentAction.DOWNLOADED,
        f"File downloaded by user {user.email}",
    )
    db.commit()

    return doc, file_stream


def update_document(
    db: Session,
    user: User,
    document_id: uuid.UUID,
    payload: DocumentUpdate,
) -> DocumentResponse:
    """Update permitted metadata such as title, description, visibility, or expiry date."""
    doc = require_document_access(db, user, document_id)

    is_staff = can_verify_or_archive_document(db, user, doc)
    if not is_staff:
        # Tenant or non-staff user updating
        if doc.uploaded_by_user_id != user.id:
            raise ForbiddenError("You cannot modify documents uploaded by another user.")
        if doc.verification_status == DocumentVerificationStatus.VERIFIED:
            raise ForbiddenError("Verified documents cannot be modified by tenants.")
        if payload.visibility is not None and payload.visibility != doc.visibility:
            raise ForbiddenError("Tenants cannot change document visibility.")

    changes: list[str] = []
    if payload.title is not None:
        new_title = payload.title.strip()
        if not new_title:
            raise ValidationError("Title cannot be empty.")
        if new_title != doc.title:
            changes.append(f"title from '{doc.title}' to '{new_title}'")
            doc.title = new_title

    if payload.description is not None:
        new_desc = payload.description.strip() if payload.description else None
        if new_desc != doc.description:
            changes.append("description updated")
            doc.description = new_desc

    if payload.category is not None and payload.category != doc.category:
        changes.append(f"category to {payload.category.value}")
        doc.category = payload.category

    if payload.visibility is not None and payload.visibility != doc.visibility:
        changes.append(f"visibility to {payload.visibility.value}")
        doc.visibility = payload.visibility

    if payload.expiry_date is not None:
        if doc.tenancy and doc.tenancy.start_date and payload.expiry_date < doc.tenancy.start_date:
            raise ConflictError("Document expiry date cannot be earlier than tenancy start date.")
        if payload.expiry_date != doc.expiry_date:
            changes.append(f"expiry_date to {payload.expiry_date.isoformat()}")
            doc.expiry_date = payload.expiry_date

    if changes:
        doc.updated_at = _utc_now()
        _record_history(
            db,
            doc.id,
            user.id,
            DocumentAction.METADATA_UPDATED,
            f"Metadata updated: {', '.join(changes)}",
        )
        db.commit()
        db.refresh(doc)

    return _build_document_response(doc, db)


def verify_document(
    db: Session,
    user: User,
    document_id: uuid.UUID,
    notes: str | None = None,
) -> DocumentResponse:
    """Mark a document as verified (staff only)."""
    doc = require_document_access(db, user, document_id)

    if not can_verify_or_archive_document(db, user, doc):
        raise ForbiddenError("Only authorized staff can verify documents.")

    doc.verification_status = DocumentVerificationStatus.VERIFIED
    doc.verified_by_user_id = user.id
    doc.verified_at = _utc_now()
    doc.updated_at = _utc_now()

    detail_str = (
        f"Document verified. Notes: {notes.strip()}"
        if notes and notes.strip()
        else "Document verified."
    )
    _record_history(db, doc.id, user.id, DocumentAction.VERIFIED, detail_str)
    if doc.uploaded_by_user_id != user.id:
        notification_service.notify_document_verified_or_rejected(
            db, doc.id, doc.title, True, doc.uploaded_by_user_id
        )
    db.commit()
    db.refresh(doc)

    return _build_document_response(doc, db)


def reject_document(
    db: Session,
    user: User,
    document_id: uuid.UUID,
    reason: str,
) -> DocumentResponse:
    """Mark a document as rejected with reason (staff only)."""
    clean_reason = reason.strip() if reason else ""
    if not clean_reason:
        raise ValidationError("A rejection reason is required.")

    doc = require_document_access(db, user, document_id)

    if not can_verify_or_archive_document(db, user, doc):
        raise ForbiddenError("Only authorized staff can reject documents.")

    doc.verification_status = DocumentVerificationStatus.REJECTED
    doc.verified_by_user_id = user.id
    doc.verified_at = _utc_now()
    doc.updated_at = _utc_now()

    _record_history(
        db,
        doc.id,
        user.id,
        DocumentAction.REJECTED,
        f"Document rejected. Reason: {clean_reason}",
    )
    if doc.uploaded_by_user_id != user.id:
        notification_service.notify_document_verified_or_rejected(
            db, doc.id, doc.title, False, doc.uploaded_by_user_id, clean_reason
        )
    db.commit()
    db.refresh(doc)

    return _build_document_response(doc, db)


def archive_document(
    db: Session,
    user: User,
    document_id: uuid.UUID,
) -> DocumentResponse:
    """Archive a document without deleting file bytes or historical audit trail (staff only)."""
    doc = require_document_access(db, user, document_id)

    if not can_verify_or_archive_document(db, user, doc):
        raise ForbiddenError("Only authorized staff can archive documents.")

    if doc.archived_at is not None:
        raise ConflictError("Document is already archived.")

    doc.archived_at = _utc_now()
    doc.updated_at = _utc_now()

    _record_history(db, doc.id, user.id, DocumentAction.ARCHIVED, "Document archived.")
    db.commit()
    db.refresh(doc)

    return _build_document_response(doc, db)


def restore_document(
    db: Session,
    user: User,
    document_id: uuid.UUID,
) -> DocumentResponse:
    """Restore an archived document (staff only)."""
    doc = require_document_access(db, user, document_id, allow_archived=True)

    if not can_verify_or_archive_document(db, user, doc):
        raise ForbiddenError("Only authorized staff can restore documents.")

    if doc.archived_at is None:
        raise ConflictError("Document is not archived.")

    doc.archived_at = None
    doc.updated_at = _utc_now()

    _record_history(db, doc.id, user.id, DocumentAction.RESTORED, "Document restored from archive.")
    db.commit()
    db.refresh(doc)

    return _build_document_response(doc, db)


def get_document_history(
    db: Session,
    user: User,
    document_id: uuid.UUID,
) -> list[DocumentHistoryResponse]:
    """Retrieve audit history entries for an authorized document."""
    doc = require_document_access(db, user, document_id)
    entries = db.scalars(
        select(DocumentHistory)
        .where(DocumentHistory.document_id == doc.id)
        .order_by(DocumentHistory.created_at.asc())
    ).all()
    return [_build_history_response(e) for e in entries]


# ============================================================================
# Query & Listing Operations
# ============================================================================

def list_documents(  # noqa: C901
    db: Session,
    user: User,
    property_id: uuid.UUID | None = None,
    tenant_id: uuid.UUID | None = None,
    tenancy_id: uuid.UUID | None = None,
    household_id: uuid.UUID | None = None,
    maintenance_request_id: uuid.UUID | None = None,
    rent_charge_id: uuid.UUID | None = None,
    payment_id: uuid.UUID | None = None,
    category: DocumentCategory | None = None,
    visibility: DocumentVisibility | None = None,
    verification_status: DocumentVerificationStatus | None = None,
    expiry_from: date | None = None,
    expiry_to: date | None = None,
    include_archived: bool = False,
    search: str | None = None,
    page: int = 1,
    limit: int = 10,
) -> DocumentListResponse:
    """List authorized documents with comprehensive filters and pagination."""
    page, limit = validate_page(page, limit)

    query = select(Document)

    # Scoping by role
    if not is_admin(user):
        if user.has_role("tenant"):
            tenant = _get_tenant_for_user(db, user)
            t_id = tenant.id if tenant else uuid.uuid4()

            # Active tenancies and households for tenant
            tenant_tenancies = db.scalars(
                select(Tenancy.id).where(Tenancy.tenant_id == t_id)
            ).all()
            from app.models.household import HouseholdMembership

            tenant_households = db.scalars(
                select(HouseholdMembership.household_id).where(
                    HouseholdMembership.tenant_id == t_id,
                    HouseholdMembership.status == HouseholdMembershipStatus.ACTIVE,
                )
            ).all()
            tenant_props = db.scalars(
                select(Tenancy.property_id).where(Tenancy.tenant_id == t_id)
            ).all()

            # Tenant visibility conditions
            tenant_conds = [
                Document.uploaded_by_user_id == user.id,
                Document.tenant_id == t_id,
            ]
            if tenant_tenancies:
                tenant_conds.append(Document.tenancy_id.in_(tenant_tenancies))
            if tenant_households:
                tenant_conds.append(Document.household_id.in_(tenant_households))
            if tenant_props:
                tenant_conds.append(
                    Document.property_id.in_(tenant_props)
                    & Document.tenant_id.is_(None)
                    & Document.tenancy_id.is_(None)
                    & Document.maintenance_request_id.is_(None)
                    & Document.rent_charge_id.is_(None)
                    & Document.payment_id.is_(None)
                )

            query = query.where(
                Document.visibility != DocumentVisibility.OWNER_MANAGER_ONLY,
                or_(*tenant_conds),
            )
        else:
            # Property owner or manager
            managed_props = db.scalars(
                select(Property.id).where(Property.owner_id == user.id)
            ).all()
            pm_props = db.scalars(
                select(PropertyManager.property_id).where(PropertyManager.user_id == user.id)
            ).all()
            all_props = set(managed_props) | set(pm_props)

            staff_conds = [
                Document.owner_user_id == user.id,
                Document.uploaded_by_user_id == user.id,
            ]
            if all_props:
                staff_conds.append(Document.property_id.in_(all_props))

            query = query.where(or_(*staff_conds))

    # Exclude archived documents unless staff explicitly requests include_archived
    is_staff = (
        is_admin(user)
        or user.has_role("property_owner")
        or user.has_role("property_manager")
    )
    if not (include_archived and is_staff):
        query = query.where(Document.archived_at.is_(None))

    # Explicit filter parameters
    if property_id is not None:
        query = query.where(Document.property_id == property_id)
    if tenant_id is not None:
        query = query.where(Document.tenant_id == tenant_id)
    if tenancy_id is not None:
        query = query.where(Document.tenancy_id == tenancy_id)
    if household_id is not None:
        query = query.where(Document.household_id == household_id)
    if maintenance_request_id is not None:
        query = query.where(Document.maintenance_request_id == maintenance_request_id)
    if rent_charge_id is not None:
        query = query.where(Document.rent_charge_id == rent_charge_id)
    if payment_id is not None:
        query = query.where(Document.payment_id == payment_id)
    if category is not None:
        query = query.where(Document.category == category)
    if visibility is not None:
        query = query.where(Document.visibility == visibility)
    if verification_status is not None:
        query = query.where(Document.verification_status == verification_status)
    if expiry_from is not None:
        query = query.where(Document.expiry_date >= expiry_from)
    if expiry_to is not None:
        query = query.where(Document.expiry_date <= expiry_to)

    if search:
        term = f"%{search.strip()}%"
        query = query.where(
            or_(
                Document.title.ilike(term),
                Document.original_filename.ilike(term),
                Document.description.ilike(term),
            )
        )

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    pages = (total + limit - 1) // limit if total > 0 else 0
    offset = (page - 1) * limit

    documents = db.scalars(
        query.order_by(Document.created_at.desc()).offset(offset).limit(limit)
    ).all()

    items = [_build_document_response(doc, db) for doc in documents]
    return DocumentListResponse(
        items=items,
        total=total,
        page=page,
        limit=limit,
        pages=pages,
    )


def get_document_stats(
    db: Session,
    user: User,
    property_id: uuid.UUID | None = None,
) -> DocumentStatsResponse:
    """Compute document stats scoped to the calling user."""
    # Base query for all documents in scope
    query = select(Document)

    if not is_admin(user):
        if user.has_role("tenant"):
            tenant = _get_tenant_for_user(db, user)
            t_id = tenant.id if tenant else uuid.uuid4()
            query = query.where(
                Document.visibility != DocumentVisibility.OWNER_MANAGER_ONLY,
                or_(
                    Document.uploaded_by_user_id == user.id,
                    Document.tenant_id == t_id,
                ),
            )
        else:
            managed_props = db.scalars(
                select(Property.id).where(Property.owner_id == user.id)
            ).all()
            pm_props = db.scalars(
                select(PropertyManager.property_id).where(PropertyManager.user_id == user.id)
            ).all()
            all_props = set(managed_props) | set(pm_props)
            staff_conds = [
                Document.owner_user_id == user.id,
                Document.uploaded_by_user_id == user.id,
            ]
            if all_props:
                staff_conds.append(Document.property_id.in_(all_props))
            query = query.where(or_(*staff_conds))

    if property_id is not None:
        query = query.where(Document.property_id == property_id)

    docs = db.scalars(query).all()
    today_dt = _today()

    total = len(docs)
    pending = 0
    verified = 0
    rejected = 0
    expired = 0
    archived = 0

    for d in docs:
        if d.archived_at is not None:
            archived += 1
        elif d.verification_status == DocumentVerificationStatus.PENDING:
            pending += 1
        elif d.verification_status == DocumentVerificationStatus.VERIFIED:
            verified += 1
        elif d.verification_status == DocumentVerificationStatus.REJECTED:
            rejected += 1

        if d.expiry_date is not None and d.expiry_date < today_dt and d.archived_at is None:
            expired += 1

    return DocumentStatsResponse(
        total=total,
        pending_verification=pending,
        verified=verified,
        rejected=rejected,
        expired=expired,
        archived=archived,
    )
