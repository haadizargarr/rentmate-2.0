"""Notification SQLAlchemy ORM model."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel
from app.models.enums import NotificationPriority, NotificationType
from app.models.user import User


class Notification(BaseModel):
    """In-app persistent notification for a specific platform user."""

    __tablename__ = "notifications"
    __table_args__ = (
        CheckConstraint("length(trim(title)) > 0", name="chk_notifications_title_not_empty"),
        CheckConstraint("length(trim(message)) > 0", name="chk_notifications_message_not_empty"),
        Index("idx_notifications_recipient_unread", "recipient_user_id", "is_read"),
        Index("idx_notifications_recipient_created", "recipient_user_id", "created_at"),
        Index("idx_notifications_dedup", "recipient_user_id", "deduplication_key"),
        Index("idx_notifications_related_entity", "related_entity_type", "related_entity_id"),
    )

    recipient_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    notification_type: Mapped[NotificationType] = mapped_column(
        String(64),
        index=True,
        nullable=False,
    )
    priority: Mapped[NotificationPriority] = mapped_column(
        String(32),
        default=NotificationPriority.NORMAL,
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    related_entity_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    related_entity_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), index=True, nullable=True
    )
    target_route: Mapped[str | None] = mapped_column(String(255), nullable=True)
    deduplication_key: Mapped[str | None] = mapped_column(String(255), index=True, nullable=True)
    extra_data: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    # Relationships
    recipient: Mapped[User] = relationship(
        "User",
        back_populates="notifications",
        lazy="selectin",
    )

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"<Notification id={self.id} recipient={self.recipient_user_id} "
            f"type={self.notification_type} is_read={self.is_read}>"
        )
