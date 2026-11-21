"""Phase 9 Documents & Agreements API endpoints."""

from __future__ import annotations

import urllib.parse
import uuid
from datetime import date

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    Query,
    UploadFile,
    status,
)
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, get_db, require_permission
from app.models.enums import (
    DocumentCategory,
    DocumentVerificationStatus,
    DocumentVisibility,
)
from app.models.user import User
from app.schemas.document import (
    DocumentDetailResponse,
    DocumentHistoryResponse,
    DocumentListResponse,
    DocumentRejectRequest,
    DocumentResponse,
    DocumentStatsResponse,
    DocumentUpdate,
    DocumentVerifyRequest,
)
from app.services import document_service

router = APIRouter(prefix="/documents", tags=["Documents & Agreements"])
property_router = APIRouter(prefix="/properties", tags=["Properties"])
tenant_router = APIRouter(prefix="/tenants/me", tags=["Tenants & Tenancies"])


@router.post("", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
def upload_document(  # noqa: PLR0913
    file: UploadFile = File(...),
    title: str = Form(...),
    description: str | None = Form(None),
    category: DocumentCategory = Form(DocumentCategory.OTHER),
    visibility: DocumentVisibility = Form(DocumentVisibility.AUTHORIZED_PARTIES),
    property_id: uuid.UUID | None = Form(None),
    building_id: uuid.UUID | None = Form(None),
    unit_id: uuid.UUID | None = Form(None),
    room_id: uuid.UUID | None = Form(None),
    bed_id: uuid.UUID | None = Form(None),
    tenant_id: uuid.UUID | None = Form(None),
    tenancy_id: uuid.UUID | None = Form(None),
    household_id: uuid.UUID | None = Form(None),
    maintenance_request_id: uuid.UUID | None = Form(None),
    rent_charge_id: uuid.UUID | None = Form(None),
    payment_id: uuid.UUID | None = Form(None),
    expiry_date: date | None = Form(None),
    requires_verification: bool = Form(True),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_permission("documents.upload")),
) -> DocumentResponse:
    """Upload a document file with entity relationship linkage and security inspection."""
    return document_service.upload_document(
        db=db,
        user=current_user,
        file_bytes_or_stream=file.file,
        filename=file.filename or "upload.bin",
        title=title,
        category=category,
        visibility=visibility,
        description=description,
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
        expiry_date=expiry_date,
        requires_verification=requires_verification,
        client_content_type=file.content_type,
    )


@router.get("/stats", response_model=DocumentStatsResponse)
def get_document_stats(
    property_id: uuid.UUID | None = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DocumentStatsResponse:
    """Get high-level status counts for documents operational dashboards."""
    return document_service.get_document_stats(db, current_user, property_id=property_id)


@router.get("", response_model=DocumentListResponse)
def list_documents(  # noqa: PLR0913
    property_id: uuid.UUID | None = Query(None),
    tenant_id: uuid.UUID | None = Query(None),
    tenancy_id: uuid.UUID | None = Query(None),
    household_id: uuid.UUID | None = Query(None),
    maintenance_request_id: uuid.UUID | None = Query(None),
    rent_charge_id: uuid.UUID | None = Query(None),
    payment_id: uuid.UUID | None = Query(None),
    category: DocumentCategory | None = Query(None),
    visibility: DocumentVisibility | None = Query(None),
    verification_status: DocumentVerificationStatus | None = Query(None),
    expiry_from: date | None = Query(None),
    expiry_to: date | None = Query(None),
    include_archived: bool = Query(False),
    search: str | None = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DocumentListResponse:
    """List documents accessible to the current user with flexible filtering."""
    return document_service.list_documents(
        db=db,
        user=current_user,
        property_id=property_id,
        tenant_id=tenant_id,
        tenancy_id=tenancy_id,
        household_id=household_id,
        maintenance_request_id=maintenance_request_id,
        rent_charge_id=rent_charge_id,
        payment_id=payment_id,
        category=category,
        visibility=visibility,
        verification_status=verification_status,
        expiry_from=expiry_from,
        expiry_to=expiry_to,
        include_archived=include_archived,
        search=search,
        page=page,
        limit=limit,
    )


@router.get("/{document_id}", response_model=DocumentDetailResponse)
def get_document(
    document_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DocumentDetailResponse:
    """Retrieve metadata and history for a specific document."""
    return document_service.get_document(db, current_user, document_id)


@router.get("/{document_id}/download")
def download_document(
    document_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> StreamingResponse:
    """Safely stream the document file contents to authorized users."""
    doc, file_stream = document_service.get_document_for_download(db, current_user, document_id)

    # Sanitize and encode filename for Content-Disposition header
    safe_ascii_filename = "".join(c for c in doc.original_filename if c.isalnum() or c in "._- ")
    if not safe_ascii_filename.strip():
        safe_ascii_filename = f"document{doc.file_extension}"

    encoded_filename = urllib.parse.quote(doc.original_filename)

    headers = {
        "Content-Disposition": (
            f'attachment; filename="{safe_ascii_filename}"; '
            f"filename*=UTF-8''{encoded_filename}"
        ),
        "Content-Length": str(doc.file_size_bytes),
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "private, no-cache, no-store, must-revalidate",
    }

    return StreamingResponse(
        file_stream,
        media_type=doc.mime_type,
        headers=headers,
    )


@router.patch("/{document_id}", response_model=DocumentResponse)
def update_document(
    document_id: uuid.UUID,
    payload: DocumentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DocumentResponse:
    """Update editable document metadata."""
    return document_service.update_document(db, current_user, document_id, payload)


@router.post("/{document_id}/verify", response_model=DocumentResponse)
def verify_document(
    document_id: uuid.UUID,
    payload: DocumentVerifyRequest | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DocumentResponse:
    """Mark a document as verified (authorized staff only)."""
    notes = payload.notes if payload else None
    return document_service.verify_document(db, current_user, document_id, notes=notes)


@router.post("/{document_id}/reject", response_model=DocumentResponse)
def reject_document(
    document_id: uuid.UUID,
    payload: DocumentRejectRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DocumentResponse:
    """Reject a document with an audit reason (authorized staff only)."""
    return document_service.reject_document(db, current_user, document_id, reason=payload.reason)


@router.post("/{document_id}/archive", response_model=DocumentResponse)
def archive_document(
    document_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DocumentResponse:
    """Archive a document without destroying file bytes or audit history (staff only)."""
    return document_service.archive_document(db, current_user, document_id)


@router.post("/{document_id}/restore", response_model=DocumentResponse)
def restore_document(
    document_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DocumentResponse:
    """Restore an archived document (staff only)."""
    return document_service.restore_document(db, current_user, document_id)


@router.get("/{document_id}/history", response_model=list[DocumentHistoryResponse])
def get_document_history(
    document_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[DocumentHistoryResponse]:
    """Retrieve audit history entries for a document."""
    return document_service.get_document_history(db, current_user, document_id)


# ============================================================================
# Subroute Endpoints
# ============================================================================

@property_router.get("/{property_id}/documents", response_model=DocumentListResponse)
def list_property_documents(
    property_id: uuid.UUID,
    category: DocumentCategory | None = Query(None),
    verification_status: DocumentVerificationStatus | None = Query(None),
    include_archived: bool = Query(False),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DocumentListResponse:
    """Convenience endpoint to list documents scoped to a specific property."""
    return document_service.list_documents(
        db=db,
        user=current_user,
        property_id=property_id,
        category=category,
        verification_status=verification_status,
        include_archived=include_archived,
        page=page,
        limit=limit,
    )


@tenant_router.get("/documents", response_model=DocumentListResponse)
def list_my_documents(
    category: DocumentCategory | None = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DocumentListResponse:
    """Convenience endpoint for tenants to list their own visible documents."""
    return document_service.list_documents(
        db=db,
        user=current_user,
        category=category,
        page=page,
        limit=limit,
    )
