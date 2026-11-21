"""Background scheduling and reminder idempotency ORM models."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import BaseModel
from app.models.user import User


class ScheduledJobExecution(BaseModel):
    """Execution record and distributed lease lock for background scheduler jobs."""

    __tablename__ = "scheduled_job_executions"
    __table_args__ = (
        Index("ix_scheduled_job_name_status", "job_name", "status"),
        Index("ix_scheduled_job_locked_until", "job_name", "locked_until"),
    )

    job_name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), default="RUNNING", nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    locked_by: Mapped[str | None] = mapped_column(String(255), nullable=True)
    records_checked: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reminders_sent: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    details: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"<ScheduledJobExecution id={self.id} job={self.job_name} "
            f"status={self.status} sent={self.reminders_sent}>"
        )


class ScheduledReminderLog(BaseModel):
    """Database-enforced idempotency log for scheduled automated reminders."""

    __tablename__ = "scheduled_reminder_logs"
    __table_args__ = (
        UniqueConstraint("deduplication_key", name="uq_scheduled_reminder_dedup_key"),
        Index("ix_scheduled_reminder_recipient", "recipient_user_id"),
        Index("ix_scheduled_reminder_entity", "entity_type", "entity_id"),
    )

    reminder_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    entity_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    recipient_user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    window_or_bucket: Mapped[str] = mapped_column(String(64), nullable=False)
    deduplication_key: Mapped[str] = mapped_column(
        String(255), nullable=False, unique=True, index=True
    )
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    details: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    recipient: Mapped[User] = relationship("User", lazy="joined")

    def __repr__(self) -> str:  # pragma: no cover
        return (
            f"<ScheduledReminderLog id={self.id} type={self.reminder_type} "
            f"key={self.deduplication_key}>"
        )
