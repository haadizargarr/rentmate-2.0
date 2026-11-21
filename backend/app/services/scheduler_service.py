"""Background scheduler service and automated reminder jobs.

Provides atomic distributed lease locking via ScheduledJobExecution, durable reminder
deduplication via ScheduledReminderLog, and scheduled job runners for:
1. Document expiry reminders (30-day, 7-day, day-of expiry windows)
2. Overdue rent alerts (grace periods, balance checks, partial payments, and frequency cooldowns)
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import SessionLocal
from app.models.document import Document
from app.models.enums import (
    DocumentVerificationStatus,
    DocumentVisibility,
    NotificationPriority,
    NotificationType,
    RentChargeStatus,
    TenancyStatus,
)
from app.models.finance import RentCharge
from app.models.scheduler import ScheduledJobExecution, ScheduledReminderLog
from app.models.tenant import Tenancy
from app.schemas.notification import NotificationCreateInternal
from app.services import notification_service
from app.services.finance_service import _sync_rent_charge_status

logger = logging.getLogger("rentmate.scheduler")


@dataclass
class JobExecutionResult:
    """Outcome of a scheduled job execution attempt."""

    job_name: str
    status: str  # "COMPLETED", "FAILED", "SKIPPED_LOCKED"
    records_checked: int = 0
    reminders_sent: int = 0
    execution_id: uuid.UUID | None = None
    error_message: str | None = None
    details: dict[str, Any] | None = None


def _ensure_utc(dt: datetime | None) -> datetime | None:
    """Normalize SQLite naive datetimes or aware datetimes to UTC."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


# ============================================================================
# Distributed Lease Locking via ScheduledJobExecution
# ============================================================================


def acquire_job_lease(
    db: Session,
    job_name: str,
    worker_id: str,
    lease_duration_seconds: int | None = None,
) -> ScheduledJobExecution | None:
    """Atomically acquire a lease to execute a named job.

    Returns the ScheduledJobExecution record if the lease is successfully
    acquired, or None if another worker holds an active unexpired lease.
    Expired leases from crashed workers are atomically recovered.
    """
    duration = lease_duration_seconds or settings.SCHEDULER_LEASE_DURATION_SECONDS
    now = datetime.now(UTC)
    lease_expires_at = now + timedelta(seconds=duration)

    # 1. Atomically mark any expired leases from crashed workers as EXPIRED
    stmt = (
        update(ScheduledJobExecution)
        .where(
            ScheduledJobExecution.job_name == job_name,
            ScheduledJobExecution.status == "RUNNING",
            ScheduledJobExecution.locked_until <= now,
        )
        .values(
            status="EXPIRED",
            completed_at=now,
            error_message="Worker lease expired",
        )
        .execution_options(synchronize_session=False)
    )
    db.execute(stmt)
    db.commit()

    # 2. Check for any currently active unexpired lease
    active_lease = db.scalar(
        select(ScheduledJobExecution).where(
            ScheduledJobExecution.job_name == job_name,
            ScheduledJobExecution.status == "RUNNING",
            ScheduledJobExecution.locked_until > now,
        )
    )
    if active_lease is not None:
        logger.info(
            "Job '%s' is locked by worker '%s' until %s. Skipping run.",
            job_name,
            active_lease.locked_by,
            active_lease.locked_until,
        )
        return None

    # 3. Insert fresh execution record
    try:
        execution = ScheduledJobExecution(
            job_name=job_name,
            status="RUNNING",
            started_at=now,
            locked_until=lease_expires_at,
            locked_by=worker_id,
            records_checked=0,
            reminders_sent=0,
            details={"history": []},
        )
        db.add(execution)
        db.commit()
        db.refresh(execution)
    except IntegrityError:
        # Concurrent insert hit a uniqueness conflict
        db.rollback()
        logger.info("Concurrent insert conflict on job '%s'. Lease skipped.", job_name)
        return None

    # 4. Handle concurrent inserts:
    # Deterministically ensure that at most one worker owns a valid RUNNING lease.
    running_leases = db.scalars(
        select(ScheduledJobExecution)
        .where(
            ScheduledJobExecution.job_name == job_name,
            ScheduledJobExecution.status == "RUNNING",
        )
        .order_by(ScheduledJobExecution.started_at.asc(), ScheduledJobExecution.id.asc())
    ).all()
    if len(running_leases) > 1:
        winner = running_leases[0]
        if execution.id != winner.id:
            # This worker lost the race to another concurrent worker
            execution.status = "EXPIRED"
            execution.completed_at = now
            execution.error_message = "Lost lease race to competing worker"
            execution.locked_until = None
            db.commit()
            logger.info("Worker '%s' conceded lease race for job '%s'.", worker_id, job_name)
            return None

    logger.info(
        "Worker '%s' acquired lease for job '%s' until %s.",
        worker_id,
        job_name,
        lease_expires_at,
    )
    return execution


def renew_job_lease(
    db: Session,
    execution_id: uuid.UUID,
    worker_id: str,
    extend_seconds: int | None = None,
) -> bool:
    """Atomically extend the lease if caller still owns an active unexpired lease.

    Returns True if successfully extended, False if ownership lost or lease expired.
    """
    now = datetime.now(UTC)
    extension = extend_seconds or settings.SCHEDULER_LEASE_DURATION_SECONDS
    new_expires_at = now + timedelta(seconds=extension)

    stmt = (
        update(ScheduledJobExecution)
        .where(
            ScheduledJobExecution.id == execution_id,
            ScheduledJobExecution.status == "RUNNING",
            ScheduledJobExecution.locked_by == worker_id,
            ScheduledJobExecution.locked_until > now,
        )
        .values(locked_until=new_expires_at)
        .execution_options(synchronize_session=False)
    )
    result = db.execute(stmt)
    db.commit()
    rowcount = int(getattr(result, "rowcount", 0) or 0)
    if rowcount == 1:
        logger.debug(
            "Worker '%s' renewed lease for execution %s until %s.",
            worker_id,
            execution_id,
            new_expires_at,
        )
        return True

    logger.warning(
        "Worker '%s' failed to renew lease for execution %s: ownership lost or expired.",
        worker_id,
        execution_id,
    )
    return False


def complete_job_execution(
    db: Session,
    execution_id: uuid.UUID,
    records_checked: int,
    reminders_sent: int,
    details: dict[str, Any] | None = None,
    worker_id: str | None = None,
) -> bool:
    """Mark a job execution as successfully completed and release its lock.

    Only succeeds if the caller still owns the active lease.
    Returns True if updated, False if lease was lost or already superseded.
    """
    now = datetime.now(UTC)
    execution = db.get(ScheduledJobExecution, execution_id)
    if execution is None:
        logger.warning("Cannot complete execution %s: record not found.", execution_id)
        return False

    if execution.status != "RUNNING" or (worker_id and execution.locked_by != worker_id):
        logger.warning(
            "Rejecting completion of job '%s' (exec %s): worker '%s' no longer owns lease "
            "(status='%s', locked_by='%s').",
            execution.job_name,
            execution_id,
            worker_id,
            execution.status,
            execution.locked_by,
        )
        return False

    current_details = dict(execution.details or {})
    history = list(current_details.get("history", []))
    history.append({
        "status": "COMPLETED",
        "worker_id": worker_id or execution.locked_by,
        "started_at": execution.started_at.isoformat() if execution.started_at else None,
        "completed_at": now.isoformat(),
        "records_checked": records_checked,
        "reminders_sent": reminders_sent,
        "run_details": details,
    })
    current_details["history"] = history[-50:]
    if details:
        current_details.update(details)

    execution.status = "COMPLETED"
    execution.completed_at = now
    execution.locked_until = None
    execution.records_checked = records_checked
    execution.reminders_sent = reminders_sent
    execution.details = current_details
    db.commit()
    return True


def fail_job_execution(
    db: Session,
    execution_id: uuid.UUID,
    error_message: str,
    records_checked: int = 0,
    reminders_sent: int = 0,
    worker_id: str | None = None,
) -> bool:
    """Mark a job execution as failed and release its lock.

    Only succeeds if the caller still owns the active lease.
    Returns True if updated, False if lease was lost or already superseded.
    """
    now = datetime.now(UTC)
    execution = db.get(ScheduledJobExecution, execution_id)
    if execution is None:
        logger.warning("Cannot fail execution %s: record not found.", execution_id)
        return False

    if execution.status != "RUNNING" or (worker_id and execution.locked_by != worker_id):
        logger.warning(
            "Rejecting failure marking of job '%s' (exec %s): worker '%s' no longer owns lease "
            "(status='%s', locked_by='%s').",
            execution.job_name,
            execution_id,
            worker_id,
            execution.status,
            execution.locked_by,
        )
        return False

    current_details = dict(execution.details or {})
    history = list(current_details.get("history", []))
    history.append({
        "status": "FAILED",
        "worker_id": worker_id or execution.locked_by,
        "started_at": execution.started_at.isoformat() if execution.started_at else None,
        "completed_at": now.isoformat(),
        "error_message": error_message,
        "records_checked": records_checked,
        "reminders_sent": reminders_sent,
    })
    current_details["history"] = history[-50:]

    execution.status = "FAILED"
    execution.completed_at = now
    execution.locked_until = None
    execution.error_message = error_message
    execution.records_checked = records_checked
    execution.reminders_sent = reminders_sent
    execution.details = current_details
    db.commit()
    return True


# ============================================================================
# Job 1: Automated Document-Expiry Reminders
# ============================================================================


def run_document_expiry_reminders(
    db: Session,
    worker_id: str = "worker-default",
    reference_date: date | None = None,
    lease_duration_seconds: int | None = None,
) -> JobExecutionResult:
    """Process documents approaching expiry and dispatch deduplicated reminders.

    Reminder Windows:
    - 30 days before expiry ("30_DAYS"): 7 < days_remaining <= 30
    - 7 days before expiry ("7_DAYS"): 0 < days_remaining <= 7
    - On expiry date ("EXPIRY_DAY"): days_remaining == 0
    """
    job_name = "document_expiry_reminders"
    execution = acquire_job_lease(db, job_name, worker_id, lease_duration_seconds)
    if execution is None:
        return JobExecutionResult(
            job_name=job_name,
            status="SKIPPED_LOCKED",
            error_message="Job is currently locked by another worker.",
        )

    ref_date = reference_date or date.today()
    now_utc = datetime.now(UTC)
    records_checked = 0
    reminders_sent = 0

    try:
        # Query non-archived documents with an expiry date and non-rejected status
        query = select(Document).where(
            Document.archived_at.is_(None),
            Document.expiry_date.is_not(None),
            Document.verification_status != DocumentVerificationStatus.REJECTED,
        )
        documents = db.scalars(query).all()

        for doc in documents:
            if doc.expiry_date is None:  # pragma: no cover
                continue

            now_utc = datetime.now(UTC)
            locked_until_utc = _ensure_utc(execution.locked_until)
            # Check lease validity before processing next candidate
            if (
                locked_until_utc
                and (locked_until_utc - now_utc).total_seconds() < 60
            ):
                if not renew_job_lease(db, execution.id, worker_id):
                    logger.warning(
                        "Worker '%s' lost lease for '%s'. Aborting processing.", worker_id, job_name
                    )
                    break
                execution.locked_until = now_utc + timedelta(
                    seconds=settings.SCHEDULER_LEASE_DURATION_SECONDS
                )
            elif locked_until_utc and now_utc >= locked_until_utc:
                logger.warning(
                    "Worker '%s' lease expired for '%s'. Aborting processing.", worker_id, job_name
                )
                break

            records_checked += 1
            days_remaining = (doc.expiry_date - ref_date).days

            # Determine reminder window bucket
            window_bucket: str | None = None
            if days_remaining == 0:
                window_bucket = "EXPIRY_DAY"
            elif 0 < days_remaining <= 7:
                window_bucket = "7_DAYS"
            elif 7 < days_remaining <= 30:
                window_bucket = "30_DAYS"
            else:
                # Outside supported reminder policy (already expired or > 30 days out)
                continue

            # Resolve recipients
            recipient_ids: set[uuid.UUID] = set()

            # 1. Staff recipients (property owner & assigned managers, or document owner)
            if doc.property_id:
                staff_ids = notification_service.get_property_staff_user_ids(db, doc.property_id)
                recipient_ids.update(staff_ids)
            if doc.owner_user_id:
                recipient_ids.add(doc.owner_user_id)

            # 2. Tenant recipient (only if visibility permits tenant viewing)
            if doc.visibility != DocumentVisibility.OWNER_MANAGER_ONLY:
                tenant_user_id: uuid.UUID | None = None
                if doc.tenant_id:
                    tenant_user_id = notification_service.get_tenant_user_id(db, doc.tenant_id)
                elif doc.tenancy_id:
                    tenancy = db.get(Tenancy, doc.tenancy_id)
                    if tenancy:
                        tenant_user_id = notification_service.get_tenant_user_id(
                            db, tenancy.tenant_id
                        )
                if tenant_user_id:
                    recipient_ids.add(tenant_user_id)

            # Dispatch deduplicated reminders for each recipient
            for recipient_user_id in recipient_ids:
                dedup_key = (
                    f"doc_exp_{doc.id}_{doc.expiry_date.isoformat()}_"
                    f"{window_bucket}_{recipient_user_id}"
                )

                # Check database-backed deduplication log
                already_sent = db.scalar(
                    select(ScheduledReminderLog.id).where(
                        ScheduledReminderLog.deduplication_key == dedup_key
                    )
                )
                if already_sent is not None:
                    continue

                # Prepare notification details
                is_expiry_day = window_bucket == "EXPIRY_DAY"
                notif_type = (
                    NotificationType.DOCUMENT_EXPIRED
                    if is_expiry_day
                    else NotificationType.DOCUMENT_EXPIRING_SOON
                )
                priority = (
                    NotificationPriority.HIGH if is_expiry_day else NotificationPriority.NORMAL
                )
                title = (
                    f"Document Expiring Today: {doc.title}"
                    if is_expiry_day
                    else f"Document Expiring Soon: {doc.title}"
                )
                msg = (
                    f"The document '{doc.title}' expires today ({doc.expiry_date.isoformat()})."
                    if is_expiry_day
                    else (
                        f"The document '{doc.title}' expires in {days_remaining} day(s) "
                        f"on {doc.expiry_date.isoformat()}."
                    )
                )

                try:
                    # Create in-app notification (flushed within active session)
                    notification_service.create_notification(
                        db,
                        NotificationCreateInternal(
                            recipient_user_id=recipient_user_id,
                            notification_type=notif_type,
                            priority=priority,
                            title=title,
                            message=msg,
                            related_entity_type="document",
                            related_entity_id=doc.id,
                            target_route="documents",
                            deduplication_key=dedup_key,
                            extra_data={
                                "expiry_date": doc.expiry_date.isoformat(),
                                "days_remaining": days_remaining,
                                "window_bucket": window_bucket,
                            },
                        ),
                        auto_commit=False,
                    )

                    # Record persistent deduplication entry
                    reminder_log = ScheduledReminderLog(
                        reminder_type="DOCUMENT_EXPIRY",
                        entity_type="document",
                        entity_id=doc.id,
                        recipient_user_id=recipient_user_id,
                        window_or_bucket=window_bucket,
                        deduplication_key=dedup_key,
                        sent_at=now_utc,
                        details={
                            "document_title": doc.title,
                            "expiry_date": doc.expiry_date.isoformat(),
                            "days_remaining": days_remaining,
                        },
                    )
                    db.add(reminder_log)
                    db.commit()
                    reminders_sent += 1
                except IntegrityError:
                    db.rollback()
                    logger.debug("Deduplication conflict for '%s'. Skipped.", dedup_key)
                except Exception as dispatch_err:
                    db.rollback()
                    logger.warning(
                        "Failed to dispatch document reminder '%s': %s", dedup_key, dispatch_err
                    )

        complete_job_execution(
            db,
            execution.id,
            records_checked=records_checked,
            reminders_sent=reminders_sent,
            details={"reference_date": ref_date.isoformat()},
            worker_id=worker_id,
        )
        return JobExecutionResult(
            job_name=job_name,
            status="COMPLETED",
            records_checked=records_checked,
            reminders_sent=reminders_sent,
            execution_id=execution.id,
            details={"reference_date": ref_date.isoformat()},
        )

    except Exception as exc:
        logger.exception("Error in document_expiry_reminders job: %s", exc)
        try:
            db.rollback()
        except Exception as rb_exc:
            logger.warning("Error during session rollback: %s", rb_exc)

        try:
            fail_job_execution(
                db,
                execution.id,
                error_message=str(exc),
                records_checked=records_checked,
                reminders_sent=reminders_sent,
                worker_id=worker_id,
            )
        except Exception as fail_err:
            logger.exception("Failed to record job failure in DB: %s", fail_err)

        return JobExecutionResult(
            job_name=job_name,
            status="FAILED",
            records_checked=records_checked,
            reminders_sent=reminders_sent,
            execution_id=execution.id,
            error_message=str(exc),
        )


# ============================================================================
# Job 2: Automated Overdue-Rent Alerts
# ============================================================================


def run_overdue_rent_reminders(
    db: Session,
    worker_id: str = "worker-default",
    reference_date: date | None = None,
    grace_period_days: int | None = None,
    cooldown_days: int | None = None,
    lease_duration_seconds: int | None = None,
) -> JobExecutionResult:
    """Identify overdue rent charges, account for partial payments, and dispatch alerts.

    Respects grace period and cooldown interval (default 7 days) to prevent spamming.
    """
    job_name = "overdue_rent_reminders"
    execution = acquire_job_lease(db, job_name, worker_id, lease_duration_seconds)
    if execution is None:
        return JobExecutionResult(
            job_name=job_name,
            status="SKIPPED_LOCKED",
            error_message="Job is currently locked by another worker.",
        )

    ref_date = reference_date or date.today()
    grace_days = (
        grace_period_days
        if grace_period_days is not None
        else settings.REMINDER_OVERDUE_GRACE_PERIOD_DAYS
    )
    cooldown = (
        cooldown_days
        if cooldown_days is not None
        else settings.REMINDER_OVERDUE_COOLDOWN_DAYS
    )
    cooldown = max(1, cooldown)

    now_utc = datetime.now(UTC)
    records_checked = 0
    reminders_sent = 0

    try:
        # Exclude cancelled or fully paid charges
        query = select(RentCharge).where(
            RentCharge.status != RentChargeStatus.CANCELLED,
            RentCharge.status != RentChargeStatus.PAID,
        )
        charges = db.scalars(query).all()

        for charge in charges:
            now_utc = datetime.now(UTC)
            locked_until_utc = _ensure_utc(execution.locked_until)
            # Check lease validity before processing next candidate
            if (
                locked_until_utc
                and (locked_until_utc - now_utc).total_seconds() < 60
            ):
                if not renew_job_lease(db, execution.id, worker_id):
                    logger.warning(
                        "Worker '%s' lost lease for '%s'. Aborting processing.", worker_id, job_name
                    )
                    break
                execution.locked_until = now_utc + timedelta(
                    seconds=settings.SCHEDULER_LEASE_DURATION_SECONDS
                )
            elif locked_until_utc and now_utc >= locked_until_utc:
                logger.warning(
                    "Worker '%s' lease expired for '%s'. Aborting processing.", worker_id, job_name
                )
                break

            records_checked += 1

            # Tenancy check: skip if tenancy is cancelled
            tenancy = db.get(Tenancy, charge.tenancy_id)
            if tenancy is None or tenancy.status == TenancyStatus.CANCELLED:
                continue

            # Recalculate status and balance using exact domain rules
            _sync_rent_charge_status(charge)
            outstanding_balance = max(Decimal("0.00"), charge.amount - charge.paid_amount)
            if outstanding_balance <= Decimal("0.00"):
                continue

            # Grace period evaluation: must be past due date + grace period
            effective_due_date = charge.due_date + timedelta(days=grace_days)
            if ref_date <= effective_due_date:
                # Still within due date or grace period
                continue

            days_overdue = (ref_date - charge.due_date).days
            days_past_grace = (ref_date - effective_due_date).days
            cycle_idx = max(0, (days_past_grace - 1) // cooldown)
            window_bucket = f"OVERDUE_CYCLE_{cycle_idx}"

            # Format money values
            outstanding_str = f"{outstanding_balance:.2f}"
            total_str = f"{charge.amount:.2f}"

            # 1. Notify the tenant
            tenant_user_id = notification_service.get_tenant_user_id(db, charge.tenant_id)
            if tenant_user_id:
                dedup_key_tenant = (
                    f"rent_overdue_{charge.id}_{charge.due_date.isoformat()}_"
                    f"c{cycle_idx}_t_{tenant_user_id}"
                )

                already_logged = db.scalar(
                    select(ScheduledReminderLog.id).where(
                        ScheduledReminderLog.deduplication_key == dedup_key_tenant
                    )
                )
                if already_logged is None:
                    try:
                        notification_service.create_notification(
                            db,
                            NotificationCreateInternal(
                                recipient_user_id=tenant_user_id,
                                notification_type=NotificationType.RENT_OVERDUE,
                                priority=NotificationPriority.HIGH,
                                title="Overdue Rent Reminder",
                                message=(
                                    f"Your rent payment of ₹{outstanding_str} "
                                    f"(total ₹{total_str}) was due on "
                                    f"{charge.due_date.isoformat()} "
                                    f"and is now overdue by {days_overdue} day(s)."
                                ),
                                related_entity_type="rent_charge",
                                related_entity_id=charge.id,
                                target_route="finance",
                                deduplication_key=dedup_key_tenant,
                                extra_data={
                                    "rent_charge_id": str(charge.id),
                                    "due_date": charge.due_date.isoformat(),
                                    "outstanding_amount": str(outstanding_balance),
                                    "days_overdue": days_overdue,
                                },
                            ),
                            auto_commit=False,
                        )

                        log_tenant = ScheduledReminderLog(
                            reminder_type="OVERDUE_RENT",
                            entity_type="rent_charge",
                            entity_id=charge.id,
                            recipient_user_id=tenant_user_id,
                            window_or_bucket=window_bucket,
                            deduplication_key=dedup_key_tenant,
                            sent_at=now_utc,
                            details={
                                "outstanding_amount": str(outstanding_balance),
                                "days_overdue": days_overdue,
                                "role": "tenant",
                            },
                        )
                        db.add(log_tenant)
                        db.commit()
                        reminders_sent += 1
                    except IntegrityError:
                        db.rollback()
                        logger.debug("Deduplication conflict for tenant '%s'.", dedup_key_tenant)
                    except Exception as t_err:
                        db.rollback()
                        logger.warning(
                            "Failed to dispatch tenant reminder '%s': %s", dedup_key_tenant, t_err
                        )

            # 2. Notify authorized property staff (owner & assigned managers)
            staff_ids = notification_service.get_property_staff_user_ids(db, charge.property_id)
            if tenant_user_id:
                staff_ids.discard(tenant_user_id)

            for staff_id in staff_ids:
                dedup_key_staff = (
                    f"rent_overdue_{charge.id}_{charge.due_date.isoformat()}_"
                    f"c{cycle_idx}_s_{staff_id}"
                )

                already_logged = db.scalar(
                    select(ScheduledReminderLog.id).where(
                        ScheduledReminderLog.deduplication_key == dedup_key_staff
                    )
                )
                if already_logged is not None:
                    continue

                try:
                    notification_service.create_notification(
                        db,
                        NotificationCreateInternal(
                            recipient_user_id=staff_id,
                            notification_type=NotificationType.RENT_OVERDUE,
                            priority=NotificationPriority.NORMAL,
                            title="Overdue Rent Alert",
                            message=(
                                f"Rent payment of ₹{outstanding_str} for tenancy at "
                                f"property is overdue by {days_overdue} day(s) "
                                f"(due {charge.due_date.isoformat()})."
                            ),
                            related_entity_type="rent_charge",
                            related_entity_id=charge.id,
                            target_route="finance",
                            deduplication_key=dedup_key_staff,
                            extra_data={
                                "rent_charge_id": str(charge.id),
                                "property_id": str(charge.property_id),
                                "outstanding_amount": str(outstanding_balance),
                                "days_overdue": days_overdue,
                            },
                        ),
                        auto_commit=False,
                    )

                    log_staff = ScheduledReminderLog(
                        reminder_type="OVERDUE_RENT",
                        entity_type="rent_charge",
                        entity_id=charge.id,
                        recipient_user_id=staff_id,
                        window_or_bucket=window_bucket,
                        deduplication_key=dedup_key_staff,
                        sent_at=now_utc,
                        details={
                            "outstanding_amount": str(outstanding_balance),
                            "days_overdue": days_overdue,
                            "role": "staff",
                        },
                    )
                    db.add(log_staff)
                    db.commit()
                    reminders_sent += 1
                except IntegrityError:
                    db.rollback()
                    logger.debug("Deduplication conflict for staff '%s'.", dedup_key_staff)
                except Exception as s_err:
                    db.rollback()
                    logger.warning(
                        "Failed to dispatch staff reminder '%s': %s", dedup_key_staff, s_err
                    )

        complete_job_execution(
            db,
            execution.id,
            records_checked=records_checked,
            reminders_sent=reminders_sent,
            details={"reference_date": ref_date.isoformat(), "grace_days": grace_days},
            worker_id=worker_id,
        )
        return JobExecutionResult(
            job_name=job_name,
            status="COMPLETED",
            records_checked=records_checked,
            reminders_sent=reminders_sent,
            execution_id=execution.id,
            details={"reference_date": ref_date.isoformat()},
        )

    except Exception as exc:
        logger.exception("Error in overdue_rent_reminders job: %s", exc)
        try:
            db.rollback()
        except Exception as rb_exc:
            logger.warning("Error during session rollback: %s", rb_exc)

        try:
            fail_job_execution(
                db,
                execution.id,
                error_message=str(exc),
                records_checked=records_checked,
                reminders_sent=reminders_sent,
                worker_id=worker_id,
            )
        except Exception as fail_err:
            logger.exception("Failed to record job failure in DB: %s", fail_err)

        return JobExecutionResult(
            job_name=job_name,
            status="FAILED",
            records_checked=records_checked,
            reminders_sent=reminders_sent,
            execution_id=execution.id,
            error_message=str(exc),
        )


# ============================================================================
# Job Registry & Synchronous Runners
# ============================================================================

REGISTERED_JOBS: dict[str, Callable[..., JobExecutionResult]] = {
    "document_expiry_reminders": run_document_expiry_reminders,
    "overdue_rent_reminders": run_overdue_rent_reminders,
}


def run_job_now(
    job_name: str,
    db: Session | None = None,
    worker_id: str = "manual-runner",
    **kwargs: Any,
) -> JobExecutionResult:
    """Run a specific named job synchronously."""
    if job_name not in REGISTERED_JOBS:
        raise ValueError(
            f"Unknown job '{job_name}'. Registered jobs: {list(REGISTERED_JOBS.keys())}"
        )

    runner = REGISTERED_JOBS[job_name]

    if db is not None:
        return runner(db=db, worker_id=worker_id, **kwargs)

    session = SessionLocal()
    try:
        return runner(db=session, worker_id=worker_id, **kwargs)
    finally:
        session.close()


def run_all_scheduled_jobs(
    db: Session | None = None,
    worker_id: str = "batch-runner",
    **kwargs: Any,
) -> list[JobExecutionResult]:
    """Execute all registered scheduled jobs in sequence."""
    results: list[JobExecutionResult] = []
    for job_name in REGISTERED_JOBS:
        res = run_job_now(job_name, db=db, worker_id=worker_id, **kwargs)
        results.append(res)
    return results
