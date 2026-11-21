"""Phase 11 Comprehensive Tests: Background Scheduling and Automated Reminders.

Validates:
1. Scheduler disabled mode and lifecycle handling.
2. Distributed lease locking via ScheduledJobExecution:
   - Atomic acquisition.
   - Rejection of competing workers on active lease.
   - Expired lease recovery from crashed workers.
   - Failure recording and clean lock release.
3. Automated Document-Expiry Reminders:
   - 30-day, 7-day, and day-of reminder windows.
   - No reminders outside configured windows.
   - Missing expiry date, archived, and rejected document exclusions.
   - Strict recipient scoping (owner/managers and tenant when visible).
   - Database-enforced deduplication via ScheduledReminderLog.
4. Automated Overdue-Rent Reminders:
   - Accurate outstanding balance calculation with partial payments.
   - Exclusion of fully paid and cancelled charges.
   - Exclusion of cancelled tenancies.
   - Grace period handling.
   - Cooldown interval / cycle deduplication via ScheduledReminderLog.
   - Recipient permissions (isolated tenant and property staff).
5. Existing notification integration and read-state compatibility.
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from app.core.config import settings
from app.models import (
    Document,
    Property,
    PropertyManager,
    RentCharge,
    ScheduledJobExecution,
    ScheduledReminderLog,
    Tenancy,
    Tenant,
    User,
)
from app.models.enums import (
    DocumentCategory,
    DocumentVerificationStatus,
    DocumentVisibility,
    NotificationPriority,
    NotificationType,
    RentChargeStatus,
    TenancyStatus,
)
from app.services import notification_service
from app.services.scheduler_service import (
    acquire_job_lease,
    complete_job_execution,
    fail_job_execution,
    renew_job_lease,
    run_all_scheduled_jobs,
    run_document_expiry_reminders,
    run_job_now,
    run_overdue_rent_reminders,
)
from app.workers.scheduler import BackgroundScheduler
from sqlalchemy import select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

# ============================================================================
# Fixtures
# ============================================================================


@pytest.fixture()
def scheduler_setup(
    db: Session,
    owner_with_property: tuple[User, Property],
    manager_user: User,
    fresh_user: User,
    other_owner_user: User,
    other_owner_property: Property,
) -> dict:
    owner, prop = owner_with_property

    # Assign manager to property
    db.add(PropertyManager(property_id=prop.id, user_id=manager_user.id))

    # Tenant 1 mapped to fresh_user
    tenant1 = Tenant(
        owner_id=owner.id,
        first_name="Alice",
        last_name="Smith",
        email=fresh_user.email,
        phone="+91-9876543210",
    )
    db.add(tenant1)
    db.commit()
    db.refresh(tenant1)

    # Tenancy 1
    today = date.today()
    tenancy1 = Tenancy(
        tenant_id=tenant1.id,
        property_id=prop.id,
        start_date=today - timedelta(days=60),
        end_date=today + timedelta(days=300),
        monthly_rent=Decimal("25000.00"),
        security_deposit=Decimal("50000.00"),
        status=TenancyStatus.ACTIVE,
    )
    db.add(tenancy1)
    db.commit()
    db.refresh(tenancy1)

    return {
        "owner": owner,
        "property": prop,
        "manager": manager_user,
        "tenant_user": fresh_user,
        "tenant": tenant1,
        "tenancy": tenancy1,
        "other_owner": other_owner_user,
        "other_property": other_owner_property,
    }


# ============================================================================
# 1. Scheduler Disabled Mode & Lifecycle
# ============================================================================


def test_scheduler_disabled_mode() -> None:
    """When SCHEDULER_ENABLED is False, start() must not launch a background task."""
    original = settings.SCHEDULER_ENABLED
    try:
        settings.SCHEDULER_ENABLED = False
        sched = BackgroundScheduler()
        sched.start()
        assert sched.is_running is False
    finally:
        settings.SCHEDULER_ENABLED = original


def test_registered_job_dispatch(db: Session, scheduler_setup: dict) -> None:
    """run_job_now executes registered jobs and rejects unknown job names."""
    res = run_job_now("document_expiry_reminders", db=db, worker_id="test-worker")
    assert res.job_name == "document_expiry_reminders"
    assert res.status == "COMPLETED"

    with pytest.raises(ValueError, match="Unknown job"):
        run_job_now("non_existent_job", db=db)


def test_run_all_scheduled_jobs(db: Session, scheduler_setup: dict) -> None:
    """run_all_scheduled_jobs executes both document and rent reminder jobs."""
    results = run_all_scheduled_jobs(db=db, worker_id="test-batch")
    assert len(results) == 2
    job_names = [r.job_name for r in results]
    assert "document_expiry_reminders" in job_names
    assert "overdue_rent_reminders" in job_names


# ============================================================================
# 2. Distributed Lease Locking via ScheduledJobExecution
# ============================================================================


def test_lease_acquisition_and_competing_worker_rejection(db: Session) -> None:
    """A worker holding an active lease blocks concurrent workers from running the same job."""
    job_name = "test_lease_job"

    # Worker 1 acquires lease
    lease1 = acquire_job_lease(db, job_name, worker_id="worker-1", lease_duration_seconds=300)
    assert lease1 is not None
    assert lease1.job_name == job_name
    assert lease1.status == "RUNNING"
    assert lease1.locked_by == "worker-1"

    # Worker 2 attempts lease for same job
    lease2 = acquire_job_lease(db, job_name, worker_id="worker-2", lease_duration_seconds=300)
    assert lease2 is None

    # Complete lease 1
    complete_job_execution(db, lease1.id, records_checked=5, reminders_sent=2)

    # Worker 2 can now acquire lease
    lease3 = acquire_job_lease(db, job_name, worker_id="worker-2", lease_duration_seconds=300)
    assert lease3 is not None
    assert lease3.locked_by == "worker-2"
    complete_job_execution(db, lease3.id, records_checked=0, reminders_sent=0)


def test_expired_lease_recovery(db: Session) -> None:
    """An expired lease from a crashed worker is recovered by the next run."""
    job_name = "crashed_worker_job"
    now = datetime.now(UTC)

    # Create an artificially expired lease
    crashed_exec = ScheduledJobExecution(
        job_name=job_name,
        status="RUNNING",
        started_at=now - timedelta(seconds=1200),
        locked_until=now - timedelta(seconds=600),
        locked_by="crashed-worker",
    )
    db.add(crashed_exec)
    db.commit()

    # New worker acquires lease
    new_lease = acquire_job_lease(
        db, job_name, worker_id="recovery-worker", lease_duration_seconds=300
    )
    assert new_lease is not None
    assert new_lease.locked_by == "recovery-worker"

    # The crashed execution was marked EXPIRED
    db.refresh(crashed_exec)
    assert crashed_exec.status == "EXPIRED"

    complete_job_execution(db, new_lease.id, records_checked=0, reminders_sent=0)


def test_job_failure_releases_lock(db: Session) -> None:
    """Failed execution logs the error and clears locked_until."""
    job_name = "failing_job"
    lease = acquire_job_lease(db, job_name, worker_id="fail-worker", lease_duration_seconds=300)
    assert lease is not None

    fail_job_execution(db, lease.id, error_message="Simulated database timeout", records_checked=10)

    db.refresh(lease)
    assert lease.status == "FAILED"
    assert lease.locked_until is None
    assert "Simulated database timeout" in (lease.error_message or "")


# ============================================================================
# 3. Document-Expiry Reminders
# ============================================================================


def test_document_expiry_reminders_all_three_windows(db: Session, scheduler_setup: dict) -> None:
    """Documents expiring in 30 days, 7 days, and today trigger reminders."""
    setup = scheduler_setup
    today = date.today()

    # Doc 1: expires in 30 days
    doc_30d = Document(
        owner_user_id=setup["owner"].id,
        uploaded_by_user_id=setup["owner"].id,
        property_id=setup["property"].id,
        tenant_id=setup["tenant"].id,
        title="Lease Agreement 30d",
        original_filename="lease_30d.pdf",
        storage_key=f"lease_30d_{uuid.uuid4().hex}.pdf",
        mime_type="application/pdf",
        file_extension="pdf",
        file_size_bytes=1024,
        category=DocumentCategory.RENTAL_AGREEMENT,
        visibility=DocumentVisibility.TENANT_VISIBLE,
        verification_status=DocumentVerificationStatus.VERIFIED,
        expiry_date=today + timedelta(days=30),
    )

    # Doc 2: expires in 7 days
    doc_7d = Document(
        owner_user_id=setup["owner"].id,
        uploaded_by_user_id=setup["owner"].id,
        property_id=setup["property"].id,
        tenant_id=setup["tenant"].id,
        title="Insurance Policy 7d",
        original_filename="ins_7d.pdf",
        storage_key=f"ins_7d_{uuid.uuid4().hex}.pdf",
        mime_type="application/pdf",
        file_extension="pdf",
        file_size_bytes=1024,
        category=DocumentCategory.PROPERTY_DOCUMENT,
        visibility=DocumentVisibility.OWNER_MANAGER_ONLY,
        verification_status=DocumentVerificationStatus.VERIFIED,
        expiry_date=today + timedelta(days=7),
    )

    # Doc 3: expires today
    doc_0d = Document(
        owner_user_id=setup["owner"].id,
        uploaded_by_user_id=setup["owner"].id,
        property_id=setup["property"].id,
        tenant_id=setup["tenant"].id,
        title="Identity Proof Expiring Today",
        original_filename="id_0d.pdf",
        storage_key=f"id_0d_{uuid.uuid4().hex}.pdf",
        mime_type="application/pdf",
        file_extension="pdf",
        file_size_bytes=1024,
        category=DocumentCategory.TENANT_IDENTIFICATION,
        visibility=DocumentVisibility.TENANT_VISIBLE,
        verification_status=DocumentVerificationStatus.VERIFIED,
        expiry_date=today,
    )

    db.add_all([doc_30d, doc_7d, doc_0d])
    db.commit()

    res = run_document_expiry_reminders(db, reference_date=today)
    assert res.status == "COMPLETED"
    assert res.reminders_sent > 0

    # Verify doc_30d notified owner, manager, and tenant (visibility=TENANT_VISIBLE)
    notifs_tenant = notification_service.list_notifications(db, setup["tenant_user"]).items
    tenant_titles = [n.title for n in notifs_tenant]
    assert any("Lease Agreement 30d" in t for t in tenant_titles)
    assert any("Identity Proof Expiring Today" in t for t in tenant_titles)

    # Verify doc_7d notified owner and manager, but NOT tenant (visibility=OWNER_MANAGER_ONLY)
    assert not any("Insurance Policy 7d" in t for t in tenant_titles)

    notifs_owner = notification_service.list_notifications(db, setup["owner"]).items
    owner_titles = [n.title for n in notifs_owner]
    assert any("Insurance Policy 7d" in t for t in owner_titles)

    # Verify EXPIRY_DAY priority is HIGH and type is DOCUMENT_EXPIRED
    exp_today_notif = next(n for n in notifs_tenant if "Identity Proof Expiring Today" in n.title)
    assert exp_today_notif.priority == NotificationPriority.HIGH
    assert exp_today_notif.notification_type == NotificationType.DOCUMENT_EXPIRED


def test_document_reminder_deduplication_on_repeated_runs(
    db: Session, scheduler_setup: dict
) -> None:
    """Running document reminders twice on the same day produces 0 duplicate notifications."""
    setup = scheduler_setup
    today = date.today()

    doc = Document(
        owner_user_id=setup["owner"].id,
        uploaded_by_user_id=setup["owner"].id,
        property_id=setup["property"].id,
        title="Inspection Certificate",
        original_filename="insp.pdf",
        storage_key=f"insp_{uuid.uuid4().hex}.pdf",
        mime_type="application/pdf",
        file_extension="pdf",
        file_size_bytes=1024,
        category=DocumentCategory.PROPERTY_DOCUMENT,
        visibility=DocumentVisibility.OWNER_MANAGER_ONLY,
        expiry_date=today + timedelta(days=7),
    )
    db.add(doc)
    db.commit()

    # First run
    res1 = run_document_expiry_reminders(db, reference_date=today)
    initial_sent = res1.reminders_sent
    assert initial_sent > 0

    # Second run immediately on same day
    res2 = run_document_expiry_reminders(db, reference_date=today)
    assert res2.reminders_sent == 0

    # Deduplication logs verified
    logs = db.scalars(
        select(ScheduledReminderLog).where(ScheduledReminderLog.entity_id == doc.id)
    ).all()
    assert len(logs) == initial_sent
    # Distinct deduplication keys
    assert len({log.deduplication_key for log in logs}) == len(logs)


def test_document_reminder_exclusions(db: Session, scheduler_setup: dict) -> None:
    """Archived docs, missing expiry dates, rejected docs, and out-of-window docs are excluded."""
    setup = scheduler_setup
    today = date.today()

    # 1. Archived doc
    doc_archived = Document(
        owner_user_id=setup["owner"].id,
        uploaded_by_user_id=setup["owner"].id,
        property_id=setup["property"].id,
        title="Old Agreement Archived",
        original_filename="old.pdf",
        storage_key=f"old_{uuid.uuid4().hex}.pdf",
        mime_type="application/pdf",
        file_extension="pdf",
        file_size_bytes=1024,
        expiry_date=today + timedelta(days=7),
        archived_at=datetime.now(UTC),
    )

    # 2. No expiry date
    doc_no_exp = Document(
        owner_user_id=setup["owner"].id,
        uploaded_by_user_id=setup["owner"].id,
        property_id=setup["property"].id,
        title="Floor Plan",
        original_filename="plan.pdf",
        storage_key=f"plan_{uuid.uuid4().hex}.pdf",
        mime_type="application/pdf",
        file_extension="pdf",
        file_size_bytes=1024,
        expiry_date=None,
    )

    # 3. Rejected verification
    doc_rejected = Document(
        owner_user_id=setup["owner"].id,
        uploaded_by_user_id=setup["owner"].id,
        property_id=setup["property"].id,
        title="Fake ID",
        original_filename="fake.pdf",
        storage_key=f"fake_{uuid.uuid4().hex}.pdf",
        mime_type="application/pdf",
        file_extension="pdf",
        file_size_bytes=1024,
        verification_status=DocumentVerificationStatus.REJECTED,
        expiry_date=today + timedelta(days=7),
    )

    # 4. Out of window: 60 days out
    doc_far_future = Document(
        owner_user_id=setup["owner"].id,
        uploaded_by_user_id=setup["owner"].id,
        property_id=setup["property"].id,
        title="Long term lease",
        original_filename="long.pdf",
        storage_key=f"long_{uuid.uuid4().hex}.pdf",
        mime_type="application/pdf",
        file_extension="pdf",
        file_size_bytes=1024,
        expiry_date=today + timedelta(days=60),
    )

    # 5. Already expired: 15 days ago
    doc_past = Document(
        owner_user_id=setup["owner"].id,
        uploaded_by_user_id=setup["owner"].id,
        property_id=setup["property"].id,
        title="Past lease",
        original_filename="past.pdf",
        storage_key=f"past_{uuid.uuid4().hex}.pdf",
        mime_type="application/pdf",
        file_extension="pdf",
        file_size_bytes=1024,
        expiry_date=today - timedelta(days=15),
    )

    db.add_all([doc_archived, doc_no_exp, doc_rejected, doc_far_future, doc_past])
    db.commit()

    res = run_document_expiry_reminders(db, reference_date=today)
    assert res.status == "COMPLETED"
    assert res.reminders_sent == 0


# ============================================================================
# 4. Overdue-Rent Reminders
# ============================================================================


def test_overdue_rent_reminder_calculation_and_recipients(
    db: Session, scheduler_setup: dict
) -> None:
    """Overdue rent charge alerts both the tenant and authorized property staff."""
    setup = scheduler_setup
    today = date.today()

    charge = RentCharge(
        tenancy_id=setup["tenancy"].id,
        tenant_id=setup["tenant"].id,
        property_id=setup["property"].id,
        billing_period_start=today - timedelta(days=35),
        billing_period_end=today - timedelta(days=6),
        due_date=today - timedelta(days=5),
        amount=Decimal("25000.00"),
        paid_amount=Decimal("0.00"),
        status=RentChargeStatus.PENDING,
    )
    db.add(charge)
    db.commit()

    res = run_overdue_rent_reminders(db, reference_date=today, grace_period_days=0)
    assert res.status == "COMPLETED"
    assert res.reminders_sent > 0

    # Tenant receives overdue reminder
    t_notifs = notification_service.list_notifications(db, setup["tenant_user"]).items
    assert any(n.notification_type == NotificationType.RENT_OVERDUE for n in t_notifs)
    t_overdue = next(n for n in t_notifs if n.notification_type == NotificationType.RENT_OVERDUE)
    assert "₹25000.00" in t_overdue.message
    assert t_overdue.priority == NotificationPriority.HIGH

    # Property owner receives overdue alert
    o_notifs = notification_service.list_notifications(db, setup["owner"]).items
    assert any(n.notification_type == NotificationType.RENT_OVERDUE for n in o_notifs)

    # Manager receives overdue alert
    m_notifs = notification_service.list_notifications(db, setup["manager"]).items
    assert any(n.notification_type == NotificationType.RENT_OVERDUE for n in m_notifs)

    # Other owner does NOT receive alert (anti-IDOR isolation)
    other_notifs = notification_service.list_notifications(db, setup["other_owner"]).items
    assert len(other_notifs) == 0


def test_overdue_rent_partial_payment_balance(db: Session, scheduler_setup: dict) -> None:
    """Partial payment reflects only remaining outstanding balance in reminder."""
    setup = scheduler_setup
    today = date.today()

    charge = RentCharge(
        tenancy_id=setup["tenancy"].id,
        tenant_id=setup["tenant"].id,
        property_id=setup["property"].id,
        billing_period_start=today - timedelta(days=40),
        billing_period_end=today - timedelta(days=10),
        due_date=today - timedelta(days=3),
        amount=Decimal("20000.00"),
        paid_amount=Decimal("12000.00"),  # Partial payment
        status=RentChargeStatus.PARTIALLY_PAID,
    )
    db.add(charge)
    db.commit()

    res = run_overdue_rent_reminders(db, reference_date=today, grace_period_days=0)
    assert res.status == "COMPLETED"

    t_notifs = notification_service.list_notifications(db, setup["tenant_user"]).items
    t_overdue = next(n for n in t_notifs if n.notification_type == NotificationType.RENT_OVERDUE)
    # Remaining balance should be ₹8000.00
    assert "₹8000.00" in t_overdue.message
    assert "(total ₹20000.00)" in t_overdue.message


def test_overdue_rent_exclusions(db: Session, scheduler_setup: dict) -> None:
    """Fully paid, cancelled, and within-grace-period charges produce no alerts."""
    setup = scheduler_setup
    today = date.today()

    # 1. Fully paid charge
    c_paid = RentCharge(
        tenancy_id=setup["tenancy"].id,
        tenant_id=setup["tenant"].id,
        property_id=setup["property"].id,
        billing_period_start=today - timedelta(days=40),
        billing_period_end=today - timedelta(days=10),
        due_date=today - timedelta(days=5),
        amount=Decimal("20000.00"),
        paid_amount=Decimal("20000.00"),
        status=RentChargeStatus.PAID,
    )

    # 2. Cancelled charge (distinct billing period)
    c_cancelled = RentCharge(
        tenancy_id=setup["tenancy"].id,
        tenant_id=setup["tenant"].id,
        property_id=setup["property"].id,
        billing_period_start=today - timedelta(days=75),
        billing_period_end=today - timedelta(days=45),
        due_date=today - timedelta(days=40),
        amount=Decimal("20000.00"),
        paid_amount=Decimal("0.00"),
        status=RentChargeStatus.CANCELLED,
    )

    # 3. Within grace period: due 2 days ago, grace period 3 days
    c_grace = RentCharge(
        tenancy_id=setup["tenancy"].id,
        tenant_id=setup["tenant"].id,
        property_id=setup["property"].id,
        billing_period_start=today - timedelta(days=32),
        billing_period_end=today - timedelta(days=2),
        due_date=today - timedelta(days=2),
        amount=Decimal("20000.00"),
        paid_amount=Decimal("0.00"),
        status=RentChargeStatus.PENDING,
    )

    # 4. Cancelled tenancy charge
    tenancy_cancelled = Tenancy(
        tenant_id=setup["tenant"].id,
        property_id=setup["property"].id,
        start_date=today - timedelta(days=90),
        end_date=today - timedelta(days=10),
        monthly_rent=Decimal("15000.00"),
        status=TenancyStatus.CANCELLED,
    )
    db.add(tenancy_cancelled)
    db.commit()

    c_tenancy_cancelled = RentCharge(
        tenancy_id=tenancy_cancelled.id,
        tenant_id=setup["tenant"].id,
        property_id=setup["property"].id,
        billing_period_start=today - timedelta(days=40),
        billing_period_end=today - timedelta(days=10),
        due_date=today - timedelta(days=5),
        amount=Decimal("15000.00"),
        paid_amount=Decimal("0.00"),
        status=RentChargeStatus.PENDING,
    )

    db.add_all([c_paid, c_cancelled, c_grace, c_tenancy_cancelled])
    db.commit()

    res = run_overdue_rent_reminders(db, reference_date=today, grace_period_days=3)
    assert res.status == "COMPLETED"
    assert res.reminders_sent == 0


def test_overdue_rent_cooldown_deduplication(db: Session, scheduler_setup: dict) -> None:
    """Repeated scheduler runs within cooldown window do not send duplicate overdue alerts."""
    setup = scheduler_setup
    today = date.today()

    charge = RentCharge(
        tenancy_id=setup["tenancy"].id,
        tenant_id=setup["tenant"].id,
        property_id=setup["property"].id,
        billing_period_start=today - timedelta(days=35),
        billing_period_end=today - timedelta(days=6),
        due_date=today - timedelta(days=2),
        amount=Decimal("18000.00"),
        paid_amount=Decimal("0.00"),
        status=RentChargeStatus.PENDING,
    )
    db.add(charge)
    db.commit()

    # Day 1: sends reminders
    res1 = run_overdue_rent_reminders(db, reference_date=today, cooldown_days=7)
    sent_day1 = res1.reminders_sent
    assert sent_day1 > 0

    # Day 1 immediate rerun: 0 reminders
    res1_repeat = run_overdue_rent_reminders(db, reference_date=today, cooldown_days=7)
    assert res1_repeat.reminders_sent == 0

    # Day 3 (still within 7-day cooldown): 0 reminders
    res_day3 = run_overdue_rent_reminders(
        db, reference_date=today + timedelta(days=3), cooldown_days=7
    )
    assert res_day3.reminders_sent == 0

    # Day 8 (entered next 7-day cycle): triggers next cycle reminder
    res_day8 = run_overdue_rent_reminders(
        db, reference_date=today + timedelta(days=8), cooldown_days=7
    )
    assert res_day8.reminders_sent == sent_day1


# ============================================================================
# 5. Step 3B Safety Audit Regression Tests
# ============================================================================


def test_concurrent_workers_new_job_lease_arbitration(db: Session) -> None:
    """When multiple workers compete for a new job lease, exactly one worker succeeds."""
    job_name = "concurrent_new_job"
    now = datetime.now(UTC)

    # Worker A acquires lease
    lease_a = acquire_job_lease(db, job_name, worker_id="worker-A", lease_duration_seconds=300)
    assert lease_a is not None
    assert lease_a.locked_by == "worker-A"

    # Worker B immediately attempts lease on same job
    lease_b = acquire_job_lease(db, job_name, worker_id="worker-B", lease_duration_seconds=300)
    assert lease_b is None

    # Simulate an artificial concurrent insert where another worker committed an active record
    duplicate_lease = ScheduledJobExecution(
        job_name=job_name,
        status="RUNNING",
        started_at=now,
        locked_until=now + timedelta(seconds=300),
        locked_by="worker-B-concurrent",
    )
    db.add(duplicate_lease)
    db.commit()

    # Worker C calls acquire_job_lease: sees unexpired RUNNING lease and is safely rejected
    lease_c = acquire_job_lease(db, job_name, worker_id="worker-C", lease_duration_seconds=300)
    assert lease_c is None

    # Clean up
    complete_job_execution(
        db, lease_a.id, records_checked=0, reminders_sent=0, worker_id="worker-A"
    )
    db.delete(duplicate_lease)
    db.commit()


def test_concurrent_workers_expired_lease_recovery(db: Session) -> None:
    """Two workers competing to recover an expired lease: only one succeeds, old marked EXPIRED."""
    job_name = "competing_recovery_job"
    now = datetime.now(UTC)

    # Artificially expired lease from crashed worker
    crashed = ScheduledJobExecution(
        job_name=job_name,
        status="RUNNING",
        started_at=now - timedelta(seconds=1000),
        locked_until=now - timedelta(seconds=200),
        locked_by="crashed-worker",
    )
    db.add(crashed)
    db.commit()

    # Worker 1 recovers
    lease1 = acquire_job_lease(db, job_name, worker_id="recovery-1", lease_duration_seconds=300)
    assert lease1 is not None
    assert lease1.locked_by == "recovery-1"

    # The crashed execution was marked EXPIRED
    db.refresh(crashed)
    assert crashed.status == "EXPIRED"

    # Worker 2 immediately attempts recovery: blocked because Worker 1 now holds active lease
    lease2 = acquire_job_lease(db, job_name, worker_id="recovery-2", lease_duration_seconds=300)
    assert lease2 is None

    complete_job_execution(
        db, lease1.id, records_checked=0, reminders_sent=0, worker_id="recovery-1"
    )


def test_stale_worker_cannot_mark_job_completed(db: Session) -> None:
    """A worker whose lease expired or was superseded cannot mark the job COMPLETED."""
    job_name = "stale_completion_job"

    # Worker 1 acquires lease
    lease1 = acquire_job_lease(db, job_name, worker_id="worker-1", lease_duration_seconds=300)
    assert lease1 is not None

    # Simulate Worker 2 superseding Worker 1 (e.g. after lease expiration)
    lease1.status = "EXPIRED"
    lease1.locked_by = "worker-2"
    db.commit()

    # Stale Worker 1 attempts to complete
    success = complete_job_execution(
        db, lease1.id, records_checked=10, reminders_sent=3, worker_id="worker-1"
    )
    assert success is False

    # Status remains EXPIRED and was not overwritten
    db.refresh(lease1)
    assert lease1.status == "EXPIRED"
    assert lease1.locked_by == "worker-2"


def test_stale_worker_cannot_mark_job_failed(db: Session) -> None:
    """A worker who lost lease ownership cannot mark the job FAILED."""
    job_name = "stale_failure_job"

    lease1 = acquire_job_lease(db, job_name, worker_id="worker-1", lease_duration_seconds=300)
    assert lease1 is not None

    # Worker 2 takes over
    lease1.locked_by = "worker-2"
    db.commit()

    # Stale Worker 1 attempts failure marking
    success = fail_job_execution(
        db, lease1.id, error_message="Worker 1 failed", records_checked=0, worker_id="worker-1"
    )
    assert success is False

    # Status remains RUNNING with worker-2
    db.refresh(lease1)
    assert lease1.locked_by == "worker-2"
    assert lease1.status == "RUNNING"

    complete_job_execution(db, lease1.id, records_checked=0, reminders_sent=0, worker_id="worker-2")


def test_lease_renewal_by_current_owner(db: Session) -> None:
    """The lease owner can successfully renew and extend its lock."""
    job_name = "lease_renewal_job"

    lease = acquire_job_lease(db, job_name, worker_id="renew-worker", lease_duration_seconds=100)
    assert lease is not None
    orig_locked_until = lease.locked_until

    # Renew lease by 500 seconds
    renewed = renew_job_lease(db, lease.id, worker_id="renew-worker", extend_seconds=500)
    assert renewed is True

    db.refresh(lease)
    assert lease.locked_until is not None
    assert orig_locked_until is not None
    assert lease.locked_until > orig_locked_until

    complete_job_execution(
        db, lease.id, records_checked=0, reminders_sent=0, worker_id="renew-worker"
    )


def test_lease_renewal_rejected_after_ownership_lost(db: Session) -> None:
    """Lease renewal fails if another worker owns the lease or if the lease already expired."""
    job_name = "rejected_renewal_job"
    now = datetime.now(UTC)

    lease = acquire_job_lease(db, job_name, worker_id="owner-worker", lease_duration_seconds=300)
    assert lease is not None

    # 1. Non-owner cannot renew
    renewed_imposter = renew_job_lease(
        db, lease.id, worker_id="imposter-worker", extend_seconds=500
    )
    assert renewed_imposter is False

    # 2. Expired lease cannot be renewed
    lease.locked_until = now - timedelta(seconds=10)
    db.commit()

    renewed_expired = renew_job_lease(db, lease.id, worker_id="owner-worker", extend_seconds=500)
    assert renewed_expired is False


def test_long_running_job_stops_when_lease_lost(
    db: Session, scheduler_setup: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    """If lease renewal fails during execution, candidate processing stops immediately."""
    setup = scheduler_setup
    today = date.today()

    # Create 3 documents that would qualify for reminders
    docs = []
    for i in range(3):
        d = Document(
            owner_user_id=setup["owner"].id,
            uploaded_by_user_id=setup["owner"].id,
            property_id=setup["property"].id,
            title=f"Doc Expiring {i}",
            original_filename=f"doc_{i}.pdf",
            storage_key=f"doc_{i}_{uuid.uuid4().hex}.pdf",
            mime_type="application/pdf",
            file_extension="pdf",
            file_size_bytes=1024,
            category=DocumentCategory.PROPERTY_DOCUMENT,
            visibility=DocumentVisibility.OWNER_MANAGER_ONLY,
            expiry_date=today + timedelta(days=7),
        )
        docs.append(d)
    db.add_all(docs)
    db.commit()

    # Monkeypatch renew_job_lease to fail (simulating loss of lease)
    monkeypatch.setattr(
        "app.services.scheduler_service.renew_job_lease",
        lambda *args, **kwargs: False,
    )

    # Run with lease_duration_seconds=30 (triggers renewal check because < 60s remaining)
    res = run_document_expiry_reminders(
        db, worker_id="stopping-worker", reference_date=today, lease_duration_seconds=30
    )
    # The job safely aborted without processing all candidates
    assert res.records_checked < 3


def test_overdue_rent_first_reminder_after_grace_period(
    db: Session, scheduler_setup: dict
) -> None:
    """Reminders are suppressed during grace period and trigger on the 1st day past grace."""
    setup = scheduler_setup
    today = date.today()

    charge = RentCharge(
        tenancy_id=setup["tenancy"].id,
        tenant_id=setup["tenant"].id,
        property_id=setup["property"].id,
        billing_period_start=today - timedelta(days=40),
        billing_period_end=today - timedelta(days=10),
        due_date=today - timedelta(days=4),
        amount=Decimal("15000.00"),
        paid_amount=Decimal("0.00"),
        status=RentChargeStatus.PENDING,
    )
    db.add(charge)
    db.commit()

    # Grace period = 4 days: charge was due 4 days ago, so today is exactly the grace boundary
    res_within_grace = run_overdue_rent_reminders(db, reference_date=today, grace_period_days=4)
    assert res_within_grace.reminders_sent == 0

    # Tomorrow (day 5, which is 1 day past grace period): first reminder is dispatched for Cycle 0
    res_past_grace = run_overdue_rent_reminders(
        db, reference_date=today + timedelta(days=1), grace_period_days=4, cooldown_days=7
    )
    assert res_past_grace.reminders_sent > 0


def test_overdue_rent_no_consecutive_day_reminder_on_boundary(
    db: Session, scheduler_setup: dict
) -> None:
    """A reminder sent on day 6 past due does not re-fire on day 7 when cooldown is 7 days."""
    setup = scheduler_setup
    today = date.today()

    # Charge due 6 days ago, grace period = 5 days, cooldown = 7 days
    charge = RentCharge(
        tenancy_id=setup["tenancy"].id,
        tenant_id=setup["tenant"].id,
        property_id=setup["property"].id,
        billing_period_start=today - timedelta(days=45),
        billing_period_end=today - timedelta(days=15),
        due_date=today - timedelta(days=6),
        amount=Decimal("22000.00"),
        paid_amount=Decimal("0.00"),
        status=RentChargeStatus.PENDING,
    )
    db.add(charge)
    db.commit()

    # Day 6 past due: 1st eligible day (1 day past 5-day grace period). Sends Cycle 0.
    res_day6 = run_overdue_rent_reminders(
        db, reference_date=today, grace_period_days=5, cooldown_days=7
    )
    assert res_day6.reminders_sent > 0

    # Day 7 past due (next calendar day!): MUST NOT send another reminder
    res_day7 = run_overdue_rent_reminders(
        db, reference_date=today + timedelta(days=1), grace_period_days=5, cooldown_days=7
    )
    assert res_day7.reminders_sent == 0


def test_overdue_rent_eligibility_exactly_at_cooldown_boundary(
    db: Session, scheduler_setup: dict
) -> None:
    """Cycle 1 reminder triggers exactly 7 days after the first reminder, not before."""
    setup = scheduler_setup
    today = date.today()

    charge = RentCharge(
        tenancy_id=setup["tenancy"].id,
        tenant_id=setup["tenant"].id,
        property_id=setup["property"].id,
        billing_period_start=today - timedelta(days=50),
        billing_period_end=today - timedelta(days=20),
        due_date=today - timedelta(days=6),
        amount=Decimal("20000.00"),
        paid_amount=Decimal("0.00"),
        status=RentChargeStatus.PENDING,
    )
    db.add(charge)
    db.commit()

    # Day 0 of eligibility (1 day past 5-day grace period): Cycle 0 sent
    res_start = run_overdue_rent_reminders(
        db, reference_date=today, grace_period_days=5, cooldown_days=7
    )
    initial_sent = res_start.reminders_sent
    assert initial_sent > 0

    # Day 6 of cooldown (6 days after initial): still suppressed
    res_day6 = run_overdue_rent_reminders(
        db, reference_date=today + timedelta(days=6), grace_period_days=5, cooldown_days=7
    )
    assert res_day6.reminders_sent == 0

    # Day 7 of cooldown (exactly 7 days after initial): Cycle 1 triggers
    res_day7 = run_overdue_rent_reminders(
        db, reference_date=today + timedelta(days=7), grace_period_days=5, cooldown_days=7
    )
    assert res_day7.reminders_sent == initial_sent


def test_database_failure_rollback_and_failure_recording(
    db: Session, scheduler_setup: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    """DB exception triggers rollback and records FAILED status without crashing."""
    setup = scheduler_setup
    today = date.today()

    doc = Document(
        owner_user_id=setup["owner"].id,
        uploaded_by_user_id=setup["owner"].id,
        property_id=setup["property"].id,
        title="Failing Document",
        original_filename="fail.pdf",
        storage_key=f"fail_{uuid.uuid4().hex}.pdf",
        mime_type="application/pdf",
        file_extension="pdf",
        file_size_bytes=1024,
        category=DocumentCategory.PROPERTY_DOCUMENT,
        visibility=DocumentVisibility.OWNER_MANAGER_ONLY,
        expiry_date=today + timedelta(days=7),
    )
    db.add(doc)
    db.commit()

    # Monkeypatch db.scalars on documents query to raise a simulated DB error
    orig_scalars = db.scalars

    def mock_fail_scalars(stmt: Any, *args: Any, **kwargs: Any) -> Any:
        if "documents" in str(stmt):
            raise OperationalError("SELECT 1", {}, Exception("Simulated DB connection dropped"))
        return orig_scalars(stmt, *args, **kwargs)

    monkeypatch.setattr(db, "scalars", mock_fail_scalars)

    res = run_document_expiry_reminders(db, reference_date=today)
    assert res.status == "FAILED"
    assert "Simulated DB connection dropped" in (res.error_message or "")

    # Verify session is clean and functional (no PendingRollbackError)
    exec_record = db.get(ScheduledJobExecution, res.execution_id)
    assert exec_record is not None
    assert exec_record.status == "FAILED"
    assert "Simulated DB connection dropped" in (exec_record.error_message or "")


def test_duplicate_reminder_log_conflict_handled_cleanly(
    db: Session, scheduler_setup: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Duplicate key conflict in reminder log rolls back cleanly without aborting job."""
    setup = scheduler_setup
    today = date.today()

    doc = Document(
        owner_user_id=setup["owner"].id,
        uploaded_by_user_id=setup["owner"].id,
        property_id=setup["property"].id,
        title="Conflict Test Doc",
        original_filename="conf.pdf",
        storage_key=f"conf_{uuid.uuid4().hex}.pdf",
        mime_type="application/pdf",
        file_extension="pdf",
        file_size_bytes=1024,
        category=DocumentCategory.PROPERTY_DOCUMENT,
        visibility=DocumentVisibility.OWNER_MANAGER_ONLY,
        expiry_date=today + timedelta(days=7),
    )
    db.add(doc)
    db.commit()

    # First run succeeds
    res1 = run_document_expiry_reminders(db, reference_date=today)
    assert res1.status == "COMPLETED"
    assert res1.reminders_sent > 0

    # Bypass dedup pre-check to simulate race condition where both processes check simultaneously
    orig_scalar = db.scalar

    def mock_scalar(stmt: Any, *args: Any, **kwargs: Any) -> Any:
        # If querying ScheduledReminderLog.id, pretend nothing was found
        if "scheduled_reminder_logs" in str(stmt) and "deduplication_key" in str(stmt):
            return None
        return orig_scalar(stmt, *args, **kwargs)

    monkeypatch.setattr(db, "scalar", mock_scalar)

    # Second run hits unique constraint conflict on ScheduledReminderLog.deduplication_key
    # The IntegrityError should be caught, session rolled back, and job completed cleanly
    res2 = run_document_expiry_reminders(db, reference_date=today)
    assert res2.status == "COMPLETED"
    assert res2.reminders_sent == 0

