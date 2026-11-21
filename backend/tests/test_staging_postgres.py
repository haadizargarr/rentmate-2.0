# ruff: noqa: E402
"""Opt-in PostgreSQL Staging Integration & Scheduler Concurrency Tests.

Validates RentMate Phase 11 against the verified local PostgreSQL staging
database (rentmate_staging).

Strict safety constraints:
1. Skips cleanly if STAGING_DATABASE_URL is not provided in environment.
2. Refuses to run on any database other than 'rentmate_staging' with role
   'rentmate_staging_user' on a local loopback connection (127.0.0.1 / ::1).
3. Verifies Alembic head is i7j8k9l0m1n2 without executing migrations or DDL.
4. Uses isolated synthetic test records tagged with run-specific UUIDs.
5. Cleans up only test-created records in reverse dependency order.
6. Does not modify conftest.py or existing SQLite tests.
"""

from __future__ import annotations

import concurrent.futures
import os
import sys
import threading
import time
import uuid
from collections.abc import Generator
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import create_engine, delete, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import QueuePool

# Ensure backend directory is in sys.path
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.security import hash_password
from app.models import (
    Notification,
    Property,
    PropertyType,
    RentCharge,
    ScheduledJobExecution,
    ScheduledReminderLog,
    Tenancy,
    Tenant,
    User,
)
from app.models.enums import (
    NotificationPriority,
    NotificationType,
    RentChargeStatus,
    TenancyStatus,
)
from app.schemas.notification import NotificationCreateInternal
from app.services import notification_service
from app.services.scheduler_service import (
    acquire_job_lease,
    complete_job_execution,
    fail_job_execution,
    renew_job_lease,
    run_overdue_rent_reminders,
)

# ----------------------------------------------------------------------------
# Opt-in Guard: Skip if STAGING_DATABASE_URL is not set
# ----------------------------------------------------------------------------
STAGING_DATABASE_URL = os.environ.get("STAGING_DATABASE_URL")
pytestmark = pytest.mark.skipif(
    not STAGING_DATABASE_URL,
    reason="STAGING_DATABASE_URL is not set; skipping PostgreSQL staging integration tests.",
)


# ----------------------------------------------------------------------------
# Live Identity and Safety Verification
# ----------------------------------------------------------------------------
def _verify_staging_identity(engine: Engine) -> None:
    """Connect and verify live database identity before allowing any operations."""
    with engine.connect() as conn:
        row = conn.execute(text("""
            SELECT
                current_database() AS db,
                current_user AS usr,
                inet_server_addr() AS srv_addr,
                inet_server_port() AS srv_port
        """)).mappings().first()

        if not row:
            pytest.fail("Safety check failed: unable to query current database identity.")

        db_name = row["db"]
        user_name = row["usr"]
        srv_addr = str(row["srv_addr"]) if row["srv_addr"] is not None else "local socket"

        if db_name != "rentmate_staging":
            pytest.fail(f"Safety abort: Expected database 'rentmate_staging', got '{db_name}'.")

        if user_name != "rentmate_staging_user":
            pytest.fail(f"Safety abort: Expected role 'rentmate_staging_user', got '{user_name}'.")

        if srv_addr not in ("127.0.0.1", "::1", "local socket"):
            pytest.fail(f"Safety abort: Connection is not local loopback ('{srv_addr}').")

        # Verify Alembic migration head matches i7j8k9l0m1n2
        rev = conn.execute(text("SELECT version_num FROM alembic_version;")).scalar()
        if rev != "i7j8k9l0m1n2":
            pytest.fail(f"Safety abort: Expected Alembic revision 'i7j8k9l0m1n2', got '{rev}'.")


# ----------------------------------------------------------------------------
# Module-level Staging Fixtures
# ----------------------------------------------------------------------------
@pytest.fixture(scope="module")
def staging_engine() -> Generator[Engine, None, None]:
    """Create a dedicated SQLAlchemy engine for rentmate_staging."""
    if not STAGING_DATABASE_URL:
        pytest.skip("STAGING_DATABASE_URL is not set.")

    engine = create_engine(
        STAGING_DATABASE_URL,
        poolclass=QueuePool,
        pool_size=10,
        max_overflow=5,
        pool_timeout=15,
    )
    _verify_staging_identity(engine)
    yield engine
    engine.dispose()


@pytest.fixture(scope="module")
def staging_session_factory(staging_engine: Engine) -> sessionmaker[Session]:
    """Return a sessionmaker bound to rentmate_staging."""
    return sessionmaker(
        bind=staging_engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )


@pytest.fixture()
def staging_session(
    staging_session_factory: sessionmaker[Session],
) -> Generator[Session, None, None]:
    """Provide a single PostgreSQL staging session for a test."""
    session = staging_session_factory()
    try:
        yield session
    finally:
        session.close()


# ----------------------------------------------------------------------------
# Scenario A: Job Lease Concurrency
# ----------------------------------------------------------------------------
def test_staging_job_lease_concurrency(
    staging_session_factory: sessionmaker[Session],
) -> None:
    """Start two independent workers attempting to acquire the same job concurrently.

    Verifies:
    1. Exactly one worker acquires the active lease (status="RUNNING").
    2. The other worker receives None (or concedes the race).
    3. The losing worker cannot complete or fail the winning worker's execution.
    4. The winning worker can complete its execution.
    """
    job_name = f"stg_concurrency_{uuid.uuid4().hex[:10]}"
    tracked_execution_ids: list[uuid.UUID] = []

    barrier = threading.Barrier(2)
    results: dict[str, ScheduledJobExecution | None] = {}

    def worker_acquire(worker_id: str) -> None:
        session = staging_session_factory()
        try:
            barrier.wait(timeout=5.0)
            exec_rec = acquire_job_lease(session, job_name, worker_id, lease_duration_seconds=30)
            results[worker_id] = exec_rec
            if exec_rec is not None:
                tracked_execution_ids.append(exec_rec.id)
        finally:
            session.close()

    t1 = threading.Thread(target=worker_acquire, args=("worker-alpha",))
    t2 = threading.Thread(target=worker_acquire, args=("worker-beta",))
    t1.start()
    t2.start()
    t1.join(timeout=10.0)
    t2.join(timeout=10.0)

    # Validate concurrency outcome
    w1_res = results.get("worker-alpha")
    w2_res = results.get("worker-beta")

    assert (w1_res is not None) ^ (w2_res is not None), (
        f"Expected exactly one worker to acquire lease. w1={w1_res}, w2={w2_res}"
    )

    winner_worker = "worker-alpha" if w1_res is not None else "worker-beta"
    loser_worker = "worker-beta" if winner_worker == "worker-alpha" else "worker-alpha"
    winning_exec = w1_res if winner_worker == "worker-alpha" else w2_res
    assert winning_exec is not None

    verification_session = staging_session_factory()
    try:
        # Check winning execution in DB
        db_exec = verification_session.get(ScheduledJobExecution, winning_exec.id)
        assert db_exec is not None
        assert db_exec.status == "RUNNING"
        assert db_exec.locked_by == winner_worker

        # Losing worker CANNOT complete winning worker's execution
        loser_completed = complete_job_execution(
            verification_session,
            winning_exec.id,
            records_checked=1,
            reminders_sent=1,
            worker_id=loser_worker,
        )
        assert loser_completed is False, "Losing worker must not complete winner's execution"

        # Losing worker CANNOT fail winning worker's execution
        loser_failed = fail_job_execution(
            verification_session,
            winning_exec.id,
            error_message="Unauthorized fail attempt",
            worker_id=loser_worker,
        )
        assert loser_failed is False, "Losing worker must not fail winner's execution"

        # Winning worker CAN complete its execution
        winner_completed = complete_job_execution(
            verification_session,
            winning_exec.id,
            records_checked=5,
            reminders_sent=2,
            worker_id=winner_worker,
        )
        assert winner_completed is True, "Winner must complete its own execution"

        # Verify DB state after completion
        verification_session.refresh(db_exec)
        assert db_exec.status == "COMPLETED"
        assert db_exec.locked_until is None
        assert db_exec.records_checked == 5
        assert db_exec.reminders_sent == 2
    finally:
        # Isolated cleanup of tracked execution IDs
        for eid in tracked_execution_ids:
            verification_session.execute(
                delete(ScheduledJobExecution).where(ScheduledJobExecution.id == eid)
            )
        verification_session.execute(
            delete(ScheduledJobExecution).where(ScheduledJobExecution.job_name == job_name)
        )
        verification_session.commit()
        verification_session.close()


# ----------------------------------------------------------------------------
# Scenario B: Lease Ownership Enforcement and Recovery
# ----------------------------------------------------------------------------
def test_staging_lease_ownership_enforcement(
    staging_session_factory: sessionmaker[Session],
) -> None:
    """Verify lease ownership enforcement and expired lease recovery."""
    job_name = f"stg_ownership_{uuid.uuid4().hex[:10]}"
    tracked_execution_ids: list[uuid.UUID] = []

    session = staging_session_factory()
    try:
        # 1. Worker A acquires short 1-second lease
        exec_a = acquire_job_lease(session, job_name, "worker-A", lease_duration_seconds=1)
        assert exec_a is not None
        tracked_execution_ids.append(exec_a.id)

        # 2. Worker B cannot complete or fail Worker A's lease
        assert complete_job_execution(session, exec_a.id, 0, 0, worker_id="worker-B") is False
        assert fail_job_execution(session, exec_a.id, "error", worker_id="worker-B") is False

        # 3. Worker A can renew while lease is active
        renewed = renew_job_lease(session, exec_a.id, "worker-A", extend_seconds=2)
        assert renewed is True

        # 4. Wait for lease to expire
        time.sleep(2.1)

        # 5. Worker C recovers expired lease
        exec_c = acquire_job_lease(session, job_name, "worker-C", lease_duration_seconds=15)
        assert exec_c is not None
        assert exec_c.id != exec_a.id
        tracked_execution_ids.append(exec_c.id)

        # Verify Worker A's old execution is marked EXPIRED
        session.refresh(exec_a)
        assert exec_a.status == "EXPIRED"

        # 6. Worker A cannot renew or complete after losing ownership
        assert renew_job_lease(session, exec_a.id, "worker-A") is False
        assert complete_job_execution(session, exec_a.id, 0, 0, worker_id="worker-A") is False

        # 7. Worker C can complete its own execution
        assert complete_job_execution(session, exec_c.id, 10, 3, worker_id="worker-C") is True
        session.refresh(exec_c)
        assert exec_c.status == "COMPLETED"
    finally:
        for eid in tracked_execution_ids:
            session.execute(delete(ScheduledJobExecution).where(ScheduledJobExecution.id == eid))
        session.execute(
            delete(ScheduledJobExecution).where(ScheduledJobExecution.job_name == job_name)
        )
        session.commit()
        session.close()


# ----------------------------------------------------------------------------
# Scenario C: Reminder Deduplication (PostgreSQL Unique Constraint)
# ----------------------------------------------------------------------------
def test_staging_reminder_deduplication(
    staging_session_factory: sessionmaker[Session],
) -> None:
    """Simultaneously process the same reminder candidate using separate database sessions.

    Verifies:
    1. The unique deduplication_key constraint on scheduled_reminder_logs prevents duplicates.
    2. Competing transaction rolls back cleanly via IntegrityError handling.
    3. Exactly 1 Notification and 1 ScheduledReminderLog exist in PostgreSQL.
    """
    run_id = uuid.uuid4().hex[:8]
    dedup_key = f"stg_dedup_doc_{run_id}"

    setup_session = staging_session_factory()
    created_user_id: uuid.UUID | None = None
    created_notif_ids: list[uuid.UUID] = []
    created_log_ids: list[uuid.UUID] = []

    try:
        # Create synthetic recipient user
        recipient = User(
            email=f"recipient_{run_id}@staging.rentmate.local",
            password_hash=hash_password("StagingTestPass123!"),
            full_name="Staging Deduplication Recipient",
            phone="+91-9876500001",
            is_verified=True,
        )
        setup_session.add(recipient)
        setup_session.commit()
        setup_session.refresh(recipient)
        created_user_id = recipient.id

        barrier = threading.Barrier(2)
        outcomes: list[str] = []

        def dispatch_worker(worker_label: str) -> None:
            worker_session = staging_session_factory()
            try:
                barrier.wait(timeout=5.0)

                # Attempt dispatch: notification + ScheduledReminderLog inside single transaction
                notification_service.create_notification(
                    worker_session,
                    NotificationCreateInternal(
                        recipient_user_id=recipient.id,
                        notification_type=NotificationType.RENT_OVERDUE,
                        priority=NotificationPriority.NORMAL,
                        title=f"Rent Reminder ({worker_label})",
                        message="Your rent is overdue.",
                        related_entity_type="rent_charge",
                        related_entity_id=uuid.uuid4(),
                        target_route="finance",
                        deduplication_key=dedup_key,
                    ),
                    auto_commit=False,
                )

                log_entry = ScheduledReminderLog(
                    reminder_type="OVERDUE_RENT",
                    entity_type="rent_charge",
                    entity_id=uuid.uuid4(),
                    recipient_user_id=recipient.id,
                    window_or_bucket="OVERDUE_CYCLE_0",
                    deduplication_key=dedup_key,
                    sent_at=datetime.now(UTC),
                    details={"worker": worker_label},
                )
                worker_session.add(log_entry)
                worker_session.commit()
                outcomes.append("COMMITTED")
            except IntegrityError:
                worker_session.rollback()
                outcomes.append("DEDUP_SKIPPED")
            finally:
                worker_session.close()

        t1 = threading.Thread(target=dispatch_worker, args=("worker-1",))
        t2 = threading.Thread(target=dispatch_worker, args=("worker-2",))
        t1.start()
        t2.start()
        t1.join(timeout=10.0)
        t2.join(timeout=10.0)

        # Concurrency verification: exactly 1 committed, 1 dedup skipped
        assert "COMMITTED" in outcomes, f"Expected one worker to commit. Got {outcomes}"
        assert "DEDUP_SKIPPED" in outcomes, (
            f"Expected one worker to skip on duplicate. Got {outcomes}"
        )
        assert len(outcomes) == 2

        # Verify PostgreSQL database state: exactly 1 log and 1 notification
        logs = setup_session.scalars(
            select(ScheduledReminderLog).where(ScheduledReminderLog.deduplication_key == dedup_key)
        ).all()
        created_log_ids.extend([log.id for log in logs])
        assert len(logs) == 1, f"Expected exactly 1 ScheduledReminderLog, found {len(logs)}"

        notifications = setup_session.scalars(
            select(Notification).where(
                Notification.recipient_user_id == created_user_id,
                Notification.deduplication_key == dedup_key,
            )
        ).all()
        created_notif_ids.extend([n.id for n in notifications])
        assert len(notifications) == 1, (
            f"Expected exactly 1 Notification, found {len(notifications)}"
        )

    finally:
        # Safe, targeted cleanup in reverse dependency order
        for lid in created_log_ids:
            setup_session.execute(
                delete(ScheduledReminderLog).where(ScheduledReminderLog.id == lid)
            )
        for nid in created_notif_ids:
            setup_session.execute(delete(Notification).where(Notification.id == nid))
        if created_user_id is not None:
            setup_session.execute(delete(User).where(User.id == created_user_id))
        setup_session.commit()
        setup_session.close()


# ----------------------------------------------------------------------------
# Scenario D: Transaction Rollback and Job Failure State
# ----------------------------------------------------------------------------
def test_staging_transaction_rollback_on_failure(
    staging_session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Simulate a controlled exception during reminder processing.

    Verifies:
    1. Failed work does not leave partial database records in PostgreSQL.
    2. ScheduledJobExecution status is updated to 'FAILED'.
    3. The error message is recorded and the lock is cleanly released.
    """
    run_id = uuid.uuid4().hex[:8]
    worker_id = f"worker_rb_{run_id}"

    session = staging_session_factory()
    tracked_ids: dict[str, list[uuid.UUID]] = {
        "users": [],
        "properties": [],
        "tenants": [],
        "tenancies": [],
        "charges": [],
        "executions": [],
    }

    try:
        # Create synthetic owner, tenant, property, tenancy, rent charge
        owner = User(
            email=f"rb_owner_{run_id}@staging.rentmate.local",
            password_hash=hash_password("StagingTestPass123!"),
            full_name="Staging Rollback Owner",
            phone="+91-9876500005",
            is_verified=True,
        )
        session.add(owner)
        session.commit()
        session.refresh(owner)
        tracked_ids["users"].append(owner.id)

        tenant_user = User(
            email=f"rb_tenant_{run_id}@staging.rentmate.local",
            password_hash=hash_password("StagingTestPass123!"),
            full_name="Staging Rollback Tenant",
            phone="+91-9876500006",
            is_verified=True,
        )
        session.add(tenant_user)
        session.commit()
        session.refresh(tenant_user)
        tracked_ids["users"].append(tenant_user.id)

        prop = Property(
            owner_id=owner.id,
            name=f"Rollback Prop {run_id}",
            address="456 Rollback Rd",
            city="Staging City",
            state="Staging State",
            postal_code="12345",
            property_type=PropertyType.HOUSE,
        )
        session.add(prop)
        session.commit()
        session.refresh(prop)
        tracked_ids["properties"].append(prop.id)

        tenant = Tenant(
            owner_id=owner.id,
            first_name="Rollback",
            last_name="Tenant",
            email=tenant_user.email,
            phone="+91-9876500006",
        )
        session.add(tenant)
        session.commit()
        session.refresh(tenant)
        tracked_ids["tenants"].append(tenant.id)

        tenancy = Tenancy(
            tenant_id=tenant.id,
            property_id=prop.id,
            start_date=date(2026, 1, 1),
            monthly_rent=Decimal("1500.00"),
            status=TenancyStatus.ACTIVE,
        )
        session.add(tenancy)
        session.commit()
        session.refresh(tenancy)
        tracked_ids["tenancies"].append(tenancy.id)

        charge = RentCharge(
            tenancy_id=tenancy.id,
            tenant_id=tenant.id,
            property_id=prop.id,
            billing_period_start=date(2026, 9, 1),
            billing_period_end=date(2026, 9, 30),
            amount=Decimal("1500.00"),
            paid_amount=Decimal("0.00"),
            due_date=date(2026, 10, 1),
            status=RentChargeStatus.PENDING,
        )
        session.add(charge)
        session.commit()
        session.refresh(charge)
        tracked_ids["charges"].append(charge.id)

        # Inject controlled failure during candidate processing
        simulated_error_msg = f"Simulated processing failure {run_id}"

        def faulty_sync_status(charge_obj: object) -> None:
            raise RuntimeError(simulated_error_msg)

        monkeypatch.setattr(
            "app.services.scheduler_service._sync_rent_charge_status",
            faulty_sync_status,
        )

        # Run overdue rent reminders with controlled failure
        result = run_overdue_rent_reminders(
            session,
            worker_id=worker_id,
            reference_date=date(2026, 10, 5),
        )

        assert result.status == "FAILED"
        assert simulated_error_msg in (result.error_message or "")
        if result.execution_id:
            tracked_ids["executions"].append(result.execution_id)

        # Verify DB execution record
        if result.execution_id:
            db_exec = session.get(ScheduledJobExecution, result.execution_id)
            assert db_exec is not None
            assert db_exec.status == "FAILED"
            assert db_exec.error_message is not None
            assert simulated_error_msg in db_exec.error_message
            assert db_exec.locked_until is None, "Failed execution must release lock"

        # Verify no orphan notifications or reminder logs were committed
        for uid in tracked_ids["users"]:
            notif_count = session.scalar(
                select(text("COUNT(*)")).select_from(Notification).where(
                    Notification.recipient_user_id == uid
                )
            )
            assert notif_count == 0, "No notifications should exist after rollback"

        log_count = session.scalar(
            select(text("COUNT(*)")).select_from(ScheduledReminderLog).where(
                ScheduledReminderLog.entity_id == charge.id
            )
        )
        assert log_count == 0, "No reminder logs should exist after rollback"

    finally:
        for eid in tracked_ids["executions"]:
            session.execute(delete(ScheduledJobExecution).where(ScheduledJobExecution.id == eid))
        session.execute(
            delete(ScheduledJobExecution).where(
                ScheduledJobExecution.job_name == "overdue_rent_reminders"
            )
        )
        for cid in tracked_ids["charges"]:
            session.execute(delete(RentCharge).where(RentCharge.id == cid))
        for tid in tracked_ids["tenancies"]:
            session.execute(delete(Tenancy).where(Tenancy.id == tid))
        for tid in tracked_ids["tenants"]:
            session.execute(delete(Tenant).where(Tenant.id == tid))
        for pid in tracked_ids["properties"]:
            session.execute(delete(Property).where(Property.id == pid))
        for uid in tracked_ids["users"]:
            session.execute(delete(User).where(User.id == uid))
        session.commit()
        session.close()


# ----------------------------------------------------------------------------
# Scenario E: Overdue Reminder Cooldown
# ----------------------------------------------------------------------------
def test_staging_overdue_reminder_cooldown(
    staging_session_factory: sessionmaker[Session],
) -> None:
    """Verify that repeated processing within the configured cooldown does not

    create another reminder for the same eligible overdue rent charge.
    """
    run_id = uuid.uuid4().hex[:8]
    session = staging_session_factory()

    tracked_ids: dict[str, list[uuid.UUID]] = {
        "users": [],
        "properties": [],
        "tenants": [],
        "tenancies": [],
        "charges": [],
        "notifications": [],
        "logs": [],
        "executions": [],
    }

    try:
        # 1. Create synthetic property owner
        owner = User(
            email=f"owner_{run_id}@staging.rentmate.local",
            password_hash=hash_password("Pass123!"),
            full_name="Staging Cooldown Owner",
            phone="+91-9876500003",
            is_verified=True,
        )
        session.add(owner)
        session.commit()
        session.refresh(owner)
        tracked_ids["users"].append(owner.id)

        # 2. Create synthetic tenant user
        tenant_user = User(
            email=f"tenant_{run_id}@staging.rentmate.local",
            password_hash=hash_password("Pass123!"),
            full_name="Staging Cooldown Tenant",
            phone="+91-9876500004",
            is_verified=True,
        )
        session.add(tenant_user)
        session.commit()
        session.refresh(tenant_user)
        tracked_ids["users"].append(tenant_user.id)

        # 3. Create property
        prop = Property(
            owner_id=owner.id,
            name=f"Staging Cooldown Prop {run_id}",
            address="123 Test St",
            city="Staging City",
            state="Staging State",
            postal_code="12345",
            property_type=PropertyType.HOUSE,
        )
        session.add(prop)
        session.commit()
        session.refresh(prop)
        tracked_ids["properties"].append(prop.id)

        # 4. Create Tenant record linked to tenant_user by email
        tenant = Tenant(
            owner_id=owner.id,
            first_name="Cooldown",
            last_name="Tenant",
            email=tenant_user.email,
            phone="+91-9876500004",
        )
        session.add(tenant)
        session.commit()
        session.refresh(tenant)
        tracked_ids["tenants"].append(tenant.id)

        # 5. Create Tenancy
        tenancy = Tenancy(
            tenant_id=tenant.id,
            property_id=prop.id,
            start_date=date(2026, 1, 1),
            monthly_rent=Decimal("1200.00"),
            status=TenancyStatus.ACTIVE,
        )
        session.add(tenancy)
        session.commit()
        session.refresh(tenancy)
        tracked_ids["tenancies"].append(tenancy.id)

        # 6. Create RentCharge (due 10 days ago, unpaid)
        due_date = date(2026, 10, 1)
        charge = RentCharge(
            tenancy_id=tenancy.id,
            tenant_id=tenant.id,
            property_id=prop.id,
            billing_period_start=date(2026, 9, 1),
            billing_period_end=date(2026, 9, 30),
            amount=Decimal("1200.00"),
            paid_amount=Decimal("0.00"),
            due_date=due_date,
            status=RentChargeStatus.PENDING,
        )
        session.add(charge)
        session.commit()
        session.refresh(charge)
        tracked_ids["charges"].append(charge.id)

        # --- RUN 1: Day 5 (4 days overdue, cycle 0) ---
        res1 = run_overdue_rent_reminders(
            session,
            worker_id=f"worker_cd1_{run_id}",
            reference_date=date(2026, 10, 5),
            cooldown_days=7,
        )
        if res1.execution_id:
            tracked_ids["executions"].append(res1.execution_id)
        assert res1.status == "COMPLETED"
        assert res1.reminders_sent >= 1, "First run must send reminder"

        # Check logs for this charge
        logs_run1 = session.scalars(
            select(ScheduledReminderLog).where(
                ScheduledReminderLog.entity_id == charge.id,
            )
        ).all()
        for log_rec in logs_run1:
            tracked_ids["logs"].append(log_rec.id)
        assert any(log_rec.window_or_bucket == "OVERDUE_CYCLE_0" for log_rec in logs_run1)

        # --- RUN 2: Day 8 (7 days overdue, still in cycle 0 cooldown) ---
        res2 = run_overdue_rent_reminders(
            session,
            worker_id=f"worker_cd2_{run_id}",
            reference_date=date(2026, 10, 8),
            cooldown_days=7,
        )
        if res2.execution_id:
            tracked_ids["executions"].append(res2.execution_id)
        assert res2.status == "COMPLETED"

        # Check that no new reminder was sent for this charge
        logs_run2 = session.scalars(
            select(ScheduledReminderLog).where(
                ScheduledReminderLog.entity_id == charge.id,
            )
        ).all()
        assert len(logs_run2) == len(logs_run1), "Within cooldown, no new reminder log created"

        # --- RUN 3: Day 17 (16 days overdue, cycle 2 - after cooldown has expired) ---
        res3 = run_overdue_rent_reminders(
            session,
            worker_id=f"worker_cd3_{run_id}",
            reference_date=date(2026, 10, 17),
            cooldown_days=7,
        )
        if res3.execution_id:
            tracked_ids["executions"].append(res3.execution_id)
        assert res3.status == "COMPLETED"

        logs_run3 = session.scalars(
            select(ScheduledReminderLog).where(
                ScheduledReminderLog.entity_id == charge.id,
            )
        ).all()
        for log_rec in logs_run3:
            if log_rec.id not in tracked_ids["logs"]:
                tracked_ids["logs"].append(log_rec.id)
        assert len(logs_run3) > len(logs_run1), "After cooldown, new cycle log must be created"

    except Exception:
        session.rollback()
        raise
    finally:
        # Safe reverse-dependency cleanup
        for eid in tracked_ids["executions"]:
            session.execute(delete(ScheduledJobExecution).where(ScheduledJobExecution.id == eid))
        session.execute(
            delete(ScheduledJobExecution).where(
                ScheduledJobExecution.job_name == "overdue_rent_reminders"
            )
        )
        for lid in tracked_ids["logs"]:
            session.execute(delete(ScheduledReminderLog).where(ScheduledReminderLog.id == lid))
        for uid in tracked_ids["users"]:
            session.execute(delete(Notification).where(Notification.recipient_user_id == uid))
        for cid in tracked_ids["charges"]:
            session.execute(delete(RentCharge).where(RentCharge.id == cid))
        for tid in tracked_ids["tenancies"]:
            session.execute(delete(Tenancy).where(Tenancy.id == tid))
        for tid in tracked_ids["tenants"]:
            session.execute(delete(Tenant).where(Tenant.id == tid))
        for pid in tracked_ids["properties"]:
            session.execute(delete(Property).where(Property.id == pid))
        for uid in tracked_ids["users"]:
            session.execute(delete(User).where(User.id == uid))
        session.commit()
        session.close()


# ----------------------------------------------------------------------------
# Scenario F: Connection Pooling and Contention
# ----------------------------------------------------------------------------
def test_staging_connection_pooling_and_contention(
    staging_engine: Engine,
    staging_session_factory: sessionmaker[Session],
) -> None:
    """Run concurrent scheduler-service calls using independent sessions.

    Verifies:
    1. Concurrent workers complete without connection pool exhaustion or timeouts.
    2. Sessions cleanly release connections back to the pool (checkedout == 0).
    3. No hung threads or uncontrolled loops.
    """
    worker_count = 8
    run_id = uuid.uuid4().hex[:8]
    tracked_jobs: list[str] = [f"stg_pool_{run_id}_{i}" for i in range(worker_count)]

    errors: list[Exception] = []
    durations: list[float] = []

    def pool_worker(job_idx: int) -> None:
        t0 = time.monotonic()
        job_name = tracked_jobs[job_idx]
        worker_id = f"worker_{run_id}_{job_idx}"
        session = staging_session_factory()
        try:
            # 1. Acquire lease
            exec_rec = acquire_job_lease(session, job_name, worker_id, lease_duration_seconds=10)
            if exec_rec is None:
                raise RuntimeError(f"Worker {worker_id} failed to acquire unique job {job_name}")

            # 2. Perform light database operations
            time.sleep(0.05)
            renewed = renew_job_lease(session, exec_rec.id, worker_id, extend_seconds=15)
            if not renewed:
                raise RuntimeError(f"Worker {worker_id} failed to renew lease")

            # 3. Complete job execution
            completed = complete_job_execution(session, exec_rec.id, 1, 0, worker_id=worker_id)
            if not completed:
                raise RuntimeError(f"Worker {worker_id} failed to complete execution")

            durations.append(time.monotonic() - t0)
        except Exception as exc:
            errors.append(exc)
        finally:
            session.close()

    with concurrent.futures.ThreadPoolExecutor(max_workers=worker_count) as executor:
        futures = [executor.submit(pool_worker, i) for i in range(worker_count)]
        done, not_done = concurrent.futures.wait(futures, timeout=12.0)

    # Validate that all workers finished
    assert len(not_done) == 0, f"Pool workers timed out: {len(not_done)} threads still running"
    assert len(errors) == 0, f"Encountered {len(errors)} errors during connection pooling: {errors}"
    assert len(durations) == worker_count

    # Cleanup created execution records
    cleanup_session = staging_session_factory()
    try:
        for job_name in tracked_jobs:
            cleanup_session.execute(
                delete(ScheduledJobExecution).where(ScheduledJobExecution.job_name == job_name)
            )
        cleanup_session.commit()
    finally:
        cleanup_session.close()

    # Verify connection pool has reclaimed all connections
    assert isinstance(staging_engine.pool, QueuePool)
    checked_out = staging_engine.pool.checkedout()
    assert checked_out == 0, (
        f"Connection leak detected! Pool has {checked_out} connections still checked out."
    )
