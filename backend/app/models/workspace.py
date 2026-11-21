"""Workspace, WorkspaceMembership and SupportSession models for SaaS multi-tenancy."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel

if TYPE_CHECKING:
    from app.models.property import Property
    from app.models.user import User


class Workspace(BaseModel):
    """An independent customer workspace (organization/account) for multi-tenancy."""

    __tablename__ = "workspaces"

    name: Mapped[str] = mapped_column(String(150), nullable=False)
    slug: Mapped[str] = mapped_column(String(160), unique=True, index=True, nullable=False)
    owner_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Relationships
    owner: Mapped[User] = relationship("User", foreign_keys=[owner_id])
    memberships: Mapped[list[WorkspaceMembership]] = relationship(
        "WorkspaceMembership",
        back_populates="workspace",
        cascade="all, delete-orphan",
    )
    properties: Mapped[list[Property]] = relationship(
        "Property",
        back_populates="workspace",
    )

    def __repr__(self) -> str:  # pragma: no cover
        return f"<Workspace id={self.id} name='{self.name}' slug='{self.slug}'>"


class WorkspaceMembership(BaseModel):
    """Associates a User with a Workspace under a specific role."""

    __tablename__ = "workspace_memberships"
    __table_args__ = (
        UniqueConstraint("workspace_id", "user_id", name="uq_workspace_membership_user"),
        Index("ix_workspace_memberships_workspace_user", "workspace_id", "user_id"),
    )

    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role_name: Mapped[str] = mapped_column(String(64), nullable=False, default="property_owner")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # Relationships
    workspace: Mapped[Workspace] = relationship("Workspace", back_populates="memberships")
    user: Mapped[User] = relationship("User", back_populates="workspace_memberships")

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"<WorkspaceMembership ws={self.workspace_id} "
            f"user={self.user_id} role={self.role_name}>"
        )


class SupportSession(BaseModel):
    """Temporary, audited, read-only-default support session initiated by a Platform Super Admin."""

    __tablename__ = "support_sessions"
    __table_args__ = (
        Index("ix_support_sessions_admin_workspace", "admin_user_id", "workspace_id"),
        Index("ix_support_sessions_active_expiry", "is_active", "expires_at"),
    )

    admin_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workspaces.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    is_read_only: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=func.now(),
        nullable=False,
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    # Relationships
    admin_user: Mapped[User] = relationship("User", foreign_keys=[admin_user_id])
    workspace: Mapped[Workspace] = relationship("Workspace", foreign_keys=[workspace_id])

    @property
    def is_expired(self) -> bool:
        now = datetime.now(UTC)
        exp = self.expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=UTC)
        return now > exp
