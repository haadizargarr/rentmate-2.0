"""Pydantic schemas for Notifications."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import NotificationPriority, NotificationType


class NotificationResponse(BaseModel):
    """Notification response schema."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    recipient_user_id: uuid.UUID
    notification_type: NotificationType
    priority: NotificationPriority
    title: str
    message: str
    is_read: bool
    read_at: datetime | None = None
    related_entity_type: str | None = None
    related_entity_id: uuid.UUID | None = None
    target_route: str | None = None
    deduplication_key: str | None = None
    extra_data: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime


class NotificationListResponse(BaseModel):
    """Paginated list of notifications with unread counter."""

    items: list[NotificationResponse]
    total: int
    unread_count: int
    page: int
    limit: int
    pages: int


class NotificationUnreadCountResponse(BaseModel):
    """Unread notification count response."""

    unread_count: int


class NotificationCreateInternal(BaseModel):
    """Internal service schema for dispatching notifications."""

    recipient_user_id: uuid.UUID
    notification_type: NotificationType
    priority: NotificationPriority = NotificationPriority.NORMAL
    title: str = Field(..., min_length=1, max_length=200)
    message: str = Field(..., min_length=1)
    related_entity_type: str | None = None
    related_entity_id: uuid.UUID | None = None
    target_route: str | None = None
    deduplication_key: str | None = None
    extra_data: dict[str, Any] | None = None
