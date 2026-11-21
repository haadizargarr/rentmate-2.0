"""Document and DocumentHistory SQLAlchemy ORM models."""

from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel
from app.models.enums import (
    DocumentAction,
    DocumentCategory,
    DocumentVerificationStatus,
    DocumentVisibility,
)
from app.models.finance import Payment, RentCharge
from app.models.household import Household
from app.models.maintenance import MaintenanceRequest
from app.models.property import Bed, Building, Property, Room, Unit
from app.models.tenant import Tenancy, Tenant
from app.models.user import User


class Document(BaseModel):
    """Rental property document or agreement metadata."""

    __tablename__ = "documents"
    __table_args__ = (
        CheckConstraint("length(title) > 0", name="chk_documents_title_not_empty"),
        CheckConstraint(
            "length(original_filename) > 0",
            name="chk_documents_filename_not_empty",
        ),
        CheckConstraint(
            "length(storage_key) > 0",
            name="chk_documents_storage_key_not_empty",
        ),
        CheckConstraint("file_size_bytes > 0", name="chk_documents_size_positive"),
        Index("ix_documents_workspace_id", "workspace_id"),
        Index("ix_documents_owner_user_id", "owner_user_id"),
        Index("ix_documents_uploaded_by_user_id", "uploaded_by_user_id"),
        Index("ix_documents_property_id", "property_id"),
        Index("ix_documents_building_id", "building_id"),
        Index("ix_documents_unit_id", "unit_id"),
        Index("ix_documents_room_id", "room_id"),
        Index("ix_documents_bed_id", "bed_id"),
        Index("ix_documents_tenant_id", "tenant_id"),
        Index("ix_documents_tenancy_id", "tenancy_id"),
        Index("ix_documents_household_id", "household_id"),
        Index("ix_documents_maintenance_request_id", "maintenance_request_id"),
        Index("ix_documents_rent_charge_id", "rent_charge_id"),
        Index("ix_documents_payment_id", "payment_id"),
        Index("ix_documents_category", "category"),
        Index("ix_documents_visibility", "visibility"),
        Index("ix_documents_verification_status", "verification_status"),
        Index("ix_documents_expiry_date", "expiry_date"),
        Index("ix_documents_archived_at", "archived_at"),
    )

    workspace_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=True,
    )
    owner_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    uploaded_by_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    # Hierarchy and linked rental entities (all ON DELETE SET NULL to preserve history)
    property_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("properties.id", ondelete="SET NULL"),
        nullable=True,
    )
    building_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("buildings.id", ondelete="SET NULL"),
        nullable=True,
    )
    unit_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("units.id", ondelete="SET NULL"),
        nullable=True,
    )
    room_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("rooms.id", ondelete="SET NULL"),
        nullable=True,
    )
    bed_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("beds.id", ondelete="SET NULL"),
        nullable=True,
    )
    tenant_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenants.id", ondelete="SET NULL"),
        nullable=True,
    )
    tenancy_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("tenancies.id", ondelete="SET NULL"),
        nullable=True,
    )
    household_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("households.id", ondelete="SET NULL"),
        nullable=True,
    )
    maintenance_request_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("maintenance_requests.id", ondelete="SET NULL"),
        nullable=True,
    )
    rent_charge_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("rent_charges.id", ondelete="SET NULL"),
        nullable=True,
    )
    payment_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("payments.id", ondelete="SET NULL"),
        nullable=True,
    )

    # File details
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[DocumentCategory] = mapped_column(
        String(50),
        default=DocumentCategory.OTHER,
        nullable=False,
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        nullable=False,
        index=True,
    )
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_extension: Mapped[str] = mapped_column(String(20), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)

    # Visibility & Verification
    visibility: Mapped[DocumentVisibility] = mapped_column(
        String(32),
        default=DocumentVisibility.OWNER_MANAGER_ONLY,
        nullable=False,
    )
    verification_status: Mapped[DocumentVerificationStatus] = mapped_column(
        String(32),
        default=DocumentVerificationStatus.NOT_REQUIRED,
        nullable=False,
    )
    expiry_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    verified_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    verification_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    archived_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    # Relationships
    owner_user: Mapped[User] = relationship(
        "User",
        foreign_keys=[owner_user_id],
        lazy="joined",
    )
    uploaded_by_user: Mapped[User] = relationship(
        "User",
        foreign_keys=[uploaded_by_user_id],
        lazy="joined",
    )
    verified_by_user: Mapped[User | None] = relationship(
        "User",
        foreign_keys=[verified_by_user_id],
        lazy="joined",
    )
    property: Mapped[Property | None] = relationship("Property", lazy="joined")
    building: Mapped[Building | None] = relationship("Building", lazy="joined")
    unit: Mapped[Unit | None] = relationship("Unit", lazy="joined")
    room: Mapped[Room | None] = relationship("Room", lazy="joined")
    bed: Mapped[Bed | None] = relationship("Bed", lazy="joined")
    tenant: Mapped[Tenant | None] = relationship("Tenant", lazy="joined")
    tenancy: Mapped[Tenancy | None] = relationship("Tenancy", lazy="joined")
    household: Mapped[Household | None] = relationship("Household", lazy="joined")
    maintenance_request: Mapped[MaintenanceRequest | None] = relationship(
        "MaintenanceRequest",
        lazy="joined",
    )
    rent_charge: Mapped[RentCharge | None] = relationship("RentCharge", lazy="joined")
    payment: Mapped[Payment | None] = relationship("Payment", lazy="joined")

    history: Mapped[list[DocumentHistory]] = relationship(
        "DocumentHistory",
        back_populates="document",
        cascade="all, delete-orphan",
        order_by="DocumentHistory.created_at.desc()",
    )


class DocumentHistory(BaseModel):
    """Audit log of document actions (upload, update, verification, archival)."""

    __tablename__ = "document_history"
    __table_args__ = (
        Index("ix_document_history_document_id", "document_id"),
        Index("ix_document_history_actor_user_id", "actor_user_id"),
        Index("ix_document_history_created_at", "created_at"),
    )

    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False,
    )
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    action: Mapped[DocumentAction | str] = mapped_column(
        String(50),
        nullable=False,
    )
    details: Mapped[str | None] = mapped_column(Text, nullable=True)

    document: Mapped[Document] = relationship("Document", back_populates="history")
    actor_user: Mapped[User | None] = relationship("User", lazy="joined")
