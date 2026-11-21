"""Finance service layer: Rent charges, Payments, Security deposits & Financial summaries."""

from __future__ import annotations

import calendar
import random
import string
import threading
import uuid
from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.enums import (
    DepositStatus,
    DepositTransactionType,
    PaymentStatus,
    RentChargeStatus,
    RoleCategory,
    RoleName,
)
from app.models.finance import DepositTransaction, Payment, RentCharge
from app.models.property import Property, PropertyManager
from app.models.tenant import Tenancy, Tenant
from app.models.user import User
from app.schemas.finance import (
    DepositSummaryOut,
    DepositTransactionCreate,
    DepositTransactionOut,
    FinancialSummaryOut,
    PaymentCreate,
    ReceiptOut,
    RentChargeCreate,
    RentChargeGenerate,
    RentChargeUpdate,
)
from app.services import notification_service
from app.services.access import require_property_access
from app.services.errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
)
from app.services.errors import (
    DomainError as ValidationError,
)

# -----------------------------------------------------------------------------
# Prorated Rent Helper
# -----------------------------------------------------------------------------

def calculate_prorated_rent(
    monthly_rent: Decimal,
    start_date: date,
    end_date: date,
) -> Decimal:
    """Calculate exact prorated rent for a date range using Decimal arithmetic."""
    if end_date < start_date:
        raise ValueError("end_date cannot be earlier than start_date")

    if monthly_rent <= 0:
        return Decimal("0.00")

    days_in_month = calendar.monthrange(start_date.year, start_date.month)[1]
    days_stayed = (end_date - start_date).days + 1

    if days_stayed >= days_in_month:
        return monthly_rent.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    raw_prorated = monthly_rent * (Decimal(days_stayed) / Decimal(days_in_month))
    return raw_prorated.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


# -----------------------------------------------------------------------------
# Access Control Helpers
# -----------------------------------------------------------------------------

def _is_tenant_only_user(user: User) -> bool:
    """Return True if user acts in a tenant capacity (not staff/owner/custom management)."""
    has_tenant = any(r.is_active and r.category == RoleCategory.TENANT for r in user.roles)
    has_non_tenant = any(
        r.is_active and r.category != RoleCategory.TENANT for r in user.roles
    )
    return has_tenant and not has_non_tenant


def _get_accessible_property_ids(db: Session, user: User) -> list[uuid.UUID]:
    """Return all property IDs owned or managed by ``user``."""
    owned = list(db.scalars(select(Property.id).where(Property.owner_id == user.id)).all())
    managed = list(
        db.scalars(
            select(PropertyManager.property_id).where(PropertyManager.user_id == user.id)
        ).all()
    )
    return list(dict.fromkeys([*owned, *managed]))


def require_financial_access(
    db: Session,
    current_user: User,
    property_id: uuid.UUID | None = None,
    tenancy_id: uuid.UUID | None = None,
    tenant_id: uuid.UUID | None = None,
    write: bool = False,
) -> None:
    """Enforce RBAC & IDOR protections for financial records."""
    if current_user.has_role(RoleName.ADMIN):
        return

    # Tenant role checks
    if _is_tenant_only_user(current_user):
        if write:
            raise ForbiddenError(
                "Tenants are not authorized to create or modify financial records."
            )

        # Resolve user's tenant profile
        tenant = db.scalar(select(Tenant).where(Tenant.email == current_user.email))
        if not tenant:
            raise ForbiddenError("No tenant profile associated with your user account.")

        if tenant_id and tenant_id != tenant.id:
            raise ForbiddenError(
                "You are not authorized to access financial records of another tenant."
            )

        if tenancy_id:
            tenancy = db.get(Tenancy, tenancy_id)
            if not tenancy or tenancy.tenant_id != tenant.id:
                raise ForbiddenError(
                    "You are not authorized to access this tenancy's financial records."
                )
        return

    # Owner / Manager / Custom staff role checks
    target_property_id = property_id

    if not target_property_id and tenancy_id:
        tenancy = db.get(Tenancy, tenancy_id)
        if tenancy:
            target_property_id = tenancy.property_id

    if not target_property_id and tenant_id:
        tenant = db.get(Tenant, tenant_id)
        if tenant:
            if tenant.owner_id == current_user.id:
                return
            target_property_id = db.scalar(
                select(Tenancy.property_id).where(Tenancy.tenant_id == tenant.id).limit(1)
            )

    if target_property_id:
        require_property_access(target_property_id, current_user, db)
    else:
        # Fallback to general user check
        has_staff_role = any(
            r.is_active
            and r.category in (RoleCategory.SYSTEM, RoleCategory.MANAGEMENT, RoleCategory.CUSTOM)
            for r in current_user.roles
        )
        if write and not has_staff_role:
            raise ForbiddenError("You are not authorized to perform financial write operations.")


# -----------------------------------------------------------------------------
# Status Recalculation Helper
# -----------------------------------------------------------------------------

def _sync_rent_charge_status(charge: RentCharge) -> None:
    """Sync status of a rent charge based on due date and paid amount."""
    if charge.status == RentChargeStatus.CANCELLED:
        return

    today = date.today()

    if charge.paid_amount >= charge.amount:
        charge.status = RentChargeStatus.PAID
    elif charge.paid_amount > 0:
        if charge.due_date < today:
            charge.status = RentChargeStatus.OVERDUE
        else:
            charge.status = RentChargeStatus.PARTIALLY_PAID
    else:
        if charge.due_date < today:
            charge.status = RentChargeStatus.OVERDUE
        else:
            charge.status = RentChargeStatus.PENDING


# -----------------------------------------------------------------------------
# Rent Charges
# -----------------------------------------------------------------------------

def create_rent_charge(
    db: Session,
    current_user: User,
    payload: RentChargeCreate,
) -> RentCharge:
    """Create a new rent charge for a tenancy."""
    tenancy = db.scalar(
        select(Tenancy).where(Tenancy.id == payload.tenancy_id).with_for_update()
    )
    if not tenancy:
        raise NotFoundError(f"Tenancy with ID {payload.tenancy_id} not found.")

    require_financial_access(db, current_user, tenancy_id=tenancy.id, write=True)

    # Prevent duplicate charge for exact same billing period
    existing = db.scalar(
        select(RentCharge).where(
            RentCharge.tenancy_id == payload.tenancy_id,
            RentCharge.billing_period_start == payload.billing_period_start,
            RentCharge.billing_period_end == payload.billing_period_end,
            RentCharge.status != RentChargeStatus.CANCELLED,
        )
    )
    if existing:
        raise ConflictError(
            "A rent charge already exists for this tenancy and billing period "
            f"({payload.billing_period_start} to {payload.billing_period_end})."
        )

    charge = RentCharge(
        tenancy_id=tenancy.id,
        tenant_id=tenancy.tenant_id,
        property_id=tenancy.property_id,
        billing_period_start=payload.billing_period_start,
        billing_period_end=payload.billing_period_end,
        due_date=payload.due_date,
        amount=payload.amount,
        paid_amount=Decimal("0.00"),
        status=RentChargeStatus.PENDING,
        description=(
            payload.description
            or f"Rent charge for {payload.billing_period_start.strftime('%B %Y')}"
        ),
        notes=payload.notes,
    )

    _sync_rent_charge_status(charge)
    db.add(charge)
    db.flush()
    notification_service.notify_rent_charge_created(
        db,
        charge.id,
        charge.tenant_id,
        str(charge.amount),
        charge.due_date.isoformat(),
    )
    db.commit()
    db.refresh(charge)
    return charge


def generate_rent_charge_for_month(
    db: Session,
    current_user: User,
    payload: RentChargeGenerate,
) -> RentCharge:
    """Generate predictable monthly rent charge for a tenancy."""
    tenancy = db.scalar(
        select(Tenancy).where(Tenancy.id == payload.tenancy_id).with_for_update()
    )
    if not tenancy:
        raise NotFoundError(f"Tenancy with ID {payload.tenancy_id} not found.")

    require_financial_access(db, current_user, tenancy_id=tenancy.id, write=True)

    days_in_month = calendar.monthrange(payload.year, payload.month)[1]
    period_start = date(payload.year, payload.month, 1)
    period_end = date(payload.year, payload.month, days_in_month)
    due_date = payload.due_date or date(payload.year, payload.month, 5)

    amount = tenancy.monthly_rent

    if payload.prorate:
        effective_start = max(period_start, tenancy.start_date)
        effective_end = period_end
        if tenancy.end_date:
            effective_end = min(period_end, tenancy.end_date)

        if effective_start > period_end or effective_end < period_start:
            raise ValidationError("Tenancy was not active during the requested billing month.")

        amount = calculate_prorated_rent(tenancy.monthly_rent, effective_start, effective_end)

    charge_create = RentChargeCreate(
        tenancy_id=tenancy.id,
        billing_period_start=period_start,
        billing_period_end=period_end,
        due_date=due_date,
        amount=amount,
        description=f"Monthly Rent - {period_start.strftime('%B %Y')}",
        notes="Generated monthly rent charge",
    )

    return create_rent_charge(db, current_user, charge_create)


def get_rent_charge(
    db: Session,
    current_user: User,
    charge_id: uuid.UUID,
) -> RentCharge:
    """Get a rent charge by ID."""
    charge = db.get(RentCharge, charge_id)
    if not charge:
        raise NotFoundError(f"Rent charge with ID {charge_id} not found.")

    require_financial_access(db, current_user, tenancy_id=charge.tenancy_id, write=False)
    _sync_rent_charge_status(charge)
    return charge


def list_rent_charges(
    db: Session,
    current_user: User,
    property_id: uuid.UUID | None = None,
    tenancy_id: uuid.UUID | None = None,
    tenant_id: uuid.UUID | None = None,
    status: RentChargeStatus | None = None,
    overdue_only: bool = False,
    page: int = 1,
    limit: int = 50,
) -> tuple[list[RentCharge], int]:
    """List rent charges with filtering, RBAC scoping & pagination."""
    query = select(RentCharge)

    # Scoping by role
    if _is_tenant_only_user(current_user):
        tenant = db.scalar(select(Tenant).where(Tenant.email == current_user.email))
        if not tenant:
            return [], 0
        query = query.where(RentCharge.tenant_id == tenant.id)
    elif not current_user.has_role(RoleName.ADMIN):
        # Owner / Manager / Custom role scoping (owned + managed properties)
        accessible_props = _get_accessible_property_ids(db, current_user)
        if not accessible_props:
            return [], 0
        query = query.where(RentCharge.property_id.in_(accessible_props))

    if property_id:
        query = query.where(RentCharge.property_id == property_id)
    if tenancy_id:
        query = query.where(RentCharge.tenancy_id == tenancy_id)
    if tenant_id:
        query = query.where(RentCharge.tenant_id == tenant_id)

    today = date.today()
    if overdue_only:
        query = query.where(
            RentCharge.status != RentChargeStatus.PAID,
            RentCharge.status != RentChargeStatus.CANCELLED,
            RentCharge.due_date < today,
        )
    elif status:
        query = query.where(RentCharge.status == status)

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    query = query.order_by(RentCharge.due_date.desc(), RentCharge.created_at.desc())
    query = query.offset((page - 1) * limit).limit(limit)

    charges = list(db.scalars(query).all())
    for c in charges:
        _sync_rent_charge_status(c)
    return charges, total


def update_rent_charge(
    db: Session,
    current_user: User,
    charge_id: uuid.UUID,
    payload: RentChargeUpdate,
) -> RentCharge:
    """Update allowed rent charge fields."""
    charge = get_rent_charge(db, current_user, charge_id)
    require_financial_access(db, current_user, tenancy_id=charge.tenancy_id, write=True)

    if payload.due_date is not None:
        charge.due_date = payload.due_date
    if payload.description is not None:
        charge.description = payload.description
    if payload.notes is not None:
        charge.notes = payload.notes

    _sync_rent_charge_status(charge)
    db.commit()
    db.refresh(charge)
    return charge


def cancel_rent_charge(
    db: Session,
    current_user: User,
    charge_id: uuid.UUID,
) -> RentCharge:
    """Cancel a rent charge if no active payments exist."""
    charge = get_rent_charge(db, current_user, charge_id)
    require_financial_access(db, current_user, tenancy_id=charge.tenancy_id, write=True)

    if charge.paid_amount > 0:
        raise ValidationError(
            "Cannot cancel a rent charge that has existing payments recorded. "
            "Reverse payments first."
        )

    charge.status = RentChargeStatus.CANCELLED
    db.commit()
    db.refresh(charge)
    return charge


# -----------------------------------------------------------------------------
# Payments & Receipts
# -----------------------------------------------------------------------------

def _generate_receipt_number() -> str:
    """Generate unique receipt number REC-YYYYMMDD-XXXX."""
    date_str = datetime.now(UTC).strftime("%Y%m%d")
    rand_str = "".join(random.choices(string.ascii_uppercase + string.digits, k=6))
    return f"REC-{date_str}-{rand_str}"


_payment_lock = threading.Lock()
_deposit_lock = threading.Lock()


def record_payment(
    db: Session,
    current_user: User,
    payload: PaymentCreate,
) -> Payment:
    """Record a payment transaction and update associated rent charge balance atomically."""
    with _payment_lock:
        tenancy = db.scalar(
            select(Tenancy).where(Tenancy.id == payload.tenancy_id).with_for_update()
        )
        if not tenancy:
            raise NotFoundError(f"Tenancy with ID {payload.tenancy_id} not found.")

        require_financial_access(db, current_user, tenancy_id=tenancy.id, write=True)

        charge: RentCharge | None = None
        if payload.rent_charge_id:
            charge = db.scalar(
                select(RentCharge).where(RentCharge.id == payload.rent_charge_id).with_for_update()
            )
            if not charge:
                raise NotFoundError(f"Rent charge with ID {payload.rent_charge_id} not found.")

            if charge.status == RentChargeStatus.CANCELLED:
                raise ValidationError("Cannot record payment against a cancelled rent charge.")

            # Prevent overpayment corruption
            if payload.amount > charge.outstanding_amount:
                raise ValidationError(
                    f"Payment amount ₹{payload.amount} exceeds remaining outstanding balance "
                    f"₹{charge.outstanding_amount} for this rent charge."
                )

            charge.paid_amount += payload.amount
            _sync_rent_charge_status(charge)

        receipt_no = _generate_receipt_number()

        payment = Payment(
            rent_charge_id=charge.id if charge else None,
            tenancy_id=tenancy.id,
            tenant_id=tenancy.tenant_id,
            amount=payload.amount,
            payment_date=payload.payment_date,
            payment_method=payload.payment_method,
            reference_number=payload.reference_number,
            receipt_number=receipt_no,
            status=PaymentStatus.COMPLETED,
            notes=payload.notes,
        )

        db.add(payment)
        db.flush()
        notification_service.notify_payment_recorded(
            db,
            payment.id,
            tenancy.property_id,
            tenancy.tenant_id,
            str(payment.amount),
            payment.receipt_number,
        )
        db.commit()
        db.refresh(payment)
        return payment


def get_payment(
    db: Session,
    current_user: User,
    payment_id: uuid.UUID,
) -> Payment:
    """Get a payment by ID."""
    payment = db.get(Payment, payment_id)
    if not payment:
        raise NotFoundError(f"Payment with ID {payment_id} not found.")

    require_financial_access(db, current_user, tenancy_id=payment.tenancy_id, write=False)
    return payment


def list_payments(
    db: Session,
    current_user: User,
    property_id: uuid.UUID | None = None,
    tenancy_id: uuid.UUID | None = None,
    tenant_id: uuid.UUID | None = None,
    page: int = 1,
    limit: int = 50,
) -> tuple[list[Payment], int]:
    """List payment records with RBAC scoping & pagination."""
    query = select(Payment)
    has_joined_tenancy = False

    if _is_tenant_only_user(current_user):
        tenant = db.scalar(select(Tenant).where(Tenant.email == current_user.email))
        if not tenant:
            return [], 0
        query = query.where(Payment.tenant_id == tenant.id)
    elif not current_user.has_role(RoleName.ADMIN):
        accessible_props = _get_accessible_property_ids(db, current_user)
        if not accessible_props:
            return [], 0
        query = query.join(Tenancy, Payment.tenancy_id == Tenancy.id).where(
            Tenancy.property_id.in_(accessible_props)
        )
        has_joined_tenancy = True

    if property_id:
        if not has_joined_tenancy:
            query = query.join(Tenancy, Payment.tenancy_id == Tenancy.id)
            has_joined_tenancy = True
        query = query.where(Tenancy.property_id == property_id)

    if tenancy_id:
        query = query.where(Payment.tenancy_id == tenancy_id)
    if tenant_id:
        query = query.where(Payment.tenant_id == tenant_id)

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    query = query.order_by(Payment.payment_date.desc(), Payment.created_at.desc())
    query = query.offset((page - 1) * limit).limit(limit)

    payments = list(db.scalars(query).all())
    return payments, total


def get_payment_receipt(
    db: Session,
    current_user: User,
    payment_id: uuid.UUID,
) -> ReceiptOut:
    """Generate receipt details for a completed payment."""
    payment = get_payment(db, current_user, payment_id)
    tenancy = db.get(Tenancy, payment.tenancy_id)
    tenant = db.get(Tenant, payment.tenant_id)
    property_id = tenancy.property_id if tenancy else payment.tenancy_id
    prop = db.get(Property, property_id) if tenancy else None

    charge_desc = payment.rent_charge.description if payment.rent_charge else None
    period_summary = None
    rem_balance = Decimal("0.00")
    if payment.rent_charge:
        period_summary = (
            f"{payment.rent_charge.billing_period_start} to "
            f"{payment.rent_charge.billing_period_end}"
        )
        rem_balance = payment.rent_charge.outstanding_amount

    return ReceiptOut(
        receipt_number=payment.receipt_number,
        payment_id=payment.id,
        payment_date=payment.payment_date,
        amount=payment.amount,
        payment_method=payment.payment_method,
        reference_number=payment.reference_number,
        status=payment.status,
        tenant_id=tenant.id if tenant else payment.tenant_id,
        tenant_name=tenant.full_name if tenant else "Tenant",
        tenant_email=tenant.email if tenant else "",
        property_id=prop.id if prop else property_id,
        property_name=prop.name if prop else "Property",
        location_summary=f"Tenancy {payment.tenancy_id}",
        rent_charge_id=payment.rent_charge_id,
        rent_charge_description=charge_desc,
        billing_period_summary=period_summary,
        remaining_charge_balance=rem_balance,
        notes=payment.notes,
    )


# -----------------------------------------------------------------------------
# Security Deposits
# -----------------------------------------------------------------------------

def record_deposit_transaction(
    db: Session,
    current_user: User,
    payload: DepositTransactionCreate,
) -> DepositTransaction:
    """Record a security deposit payment, refund, or retention."""
    with _deposit_lock:
        tenancy = db.scalar(
            select(Tenancy).where(Tenancy.id == payload.tenancy_id).with_for_update()
        )
        if not tenancy:
            raise NotFoundError(f"Tenancy with ID {payload.tenancy_id} not found.")

        require_financial_access(db, current_user, tenancy_id=tenancy.id, write=True)

        if payload.transaction_type in (
            DepositTransactionType.REFUND,
            DepositTransactionType.RETENTION,
        ):
            summary = get_deposit_summary(db, current_user, tenancy.id)
            if payload.amount > summary.current_held:
                is_refund = payload.transaction_type == DepositTransactionType.REFUND
                action_name = "refund" if is_refund else "retain"
                raise ValidationError(
                    f"Cannot {action_name} ₹{payload.amount:,.2f}. The currently held security "
                    f"deposit is only ₹{summary.current_held:,.2f}."
                )

        tx = DepositTransaction(
            tenancy_id=tenancy.id,
            tenant_id=tenancy.tenant_id,
            transaction_type=payload.transaction_type,
            amount=payload.amount,
            transaction_date=payload.transaction_date,
            payment_method=payload.payment_method,
            reference_number=payload.reference_number,
            notes=payload.notes,
        )

        db.add(tx)
        db.commit()
        db.refresh(tx)
        return tx


def get_deposit_summary(
    db: Session,
    current_user: User,
    tenancy_id: uuid.UUID,
) -> DepositSummaryOut:
    """Calculate and return deposit breakdown for a tenancy."""
    tenancy = db.get(Tenancy, tenancy_id)
    if not tenancy:
        raise NotFoundError(f"Tenancy with ID {tenancy_id} not found.")

    require_financial_access(db, current_user, tenancy_id=tenancy.id, write=False)

    tenant = db.get(Tenant, tenancy.tenant_id)
    prop = db.get(Property, tenancy.property_id)

    txs = list(
        db.scalars(
            select(DepositTransaction)
            .where(DepositTransaction.tenancy_id == tenancy_id)
            .order_by(DepositTransaction.transaction_date.asc())
        ).all()
    )

    total_received = Decimal("0.00")
    total_refunded = Decimal("0.00")
    total_retained = Decimal("0.00")

    tx_outs = []
    for tx in txs:
        if tx.transaction_type == DepositTransactionType.PAYMENT:
            total_received += tx.amount
        elif tx.transaction_type == DepositTransactionType.REFUND:
            total_refunded += tx.amount
        elif tx.transaction_type == DepositTransactionType.RETENTION:
            total_retained += tx.amount

        tx_outs.append(DepositTransactionOut.model_validate(tx))

    current_held = max(Decimal("0.00"), total_received - total_refunded - total_retained)
    agreed = tenancy.security_deposit
    outstanding = max(Decimal("0.00"), agreed - total_received)

    # Derive status
    if agreed <= 0:
        status = DepositStatus.NOT_DUE
    elif total_received <= 0:
        status = DepositStatus.DUE
    elif total_received < agreed:
        status = DepositStatus.PARTIALLY_PAID
    elif total_refunded > 0 and current_held > 0:
        status = DepositStatus.PARTIALLY_REFUNDED
    elif current_held == 0 and total_refunded > 0 and total_retained == 0:
        status = DepositStatus.REFUNDED
    elif total_retained > 0 and current_held == 0:
        status = DepositStatus.RETAINED
    else:
        status = DepositStatus.HELD

    return DepositSummaryOut(
        tenancy_id=tenancy.id,
        tenant_id=tenancy.tenant_id,
        tenant_name=tenant.full_name if tenant else "Tenant",
        property_name=prop.name if prop else "Property",
        agreed_deposit=agreed,
        total_received=total_received,
        total_refunded=total_refunded,
        total_retained=total_retained,
        current_held=current_held,
        outstanding_balance=outstanding,
        status=status,
        transactions=tx_outs,
    )


# -----------------------------------------------------------------------------
# Financial Summary Aggregations
# -----------------------------------------------------------------------------

def get_financial_summary(
    db: Session,
    current_user: User,
    property_id: uuid.UUID | None = None,
    tenancy_id: uuid.UUID | None = None,
    tenant_id: uuid.UUID | None = None,
) -> FinancialSummaryOut:
    """Calculate aggregated financial summary for an owner, tenant, or property."""
    require_financial_access(
        db,
        current_user,
        property_id=property_id,
        tenancy_id=tenancy_id,
        tenant_id=tenant_id,
        write=False,
    )

    charges_query = select(RentCharge)
    deposits_query = select(DepositTransaction)

    if _is_tenant_only_user(current_user):
        tenant = db.scalar(select(Tenant).where(Tenant.email == current_user.email))
        target_t_id = tenant.id if tenant else uuid.uuid4()
        charges_query = charges_query.where(RentCharge.tenant_id == target_t_id)
        deposits_query = deposits_query.where(DepositTransaction.tenant_id == target_t_id)
    elif not current_user.has_role(RoleName.ADMIN):
        accessible_props = _get_accessible_property_ids(db, current_user)
        charges_query = charges_query.where(RentCharge.property_id.in_(accessible_props))
        deposits_query = deposits_query.join(
            Tenancy, DepositTransaction.tenancy_id == Tenancy.id
        ).where(Tenancy.property_id.in_(accessible_props))

    if property_id:
        charges_query = charges_query.where(RentCharge.property_id == property_id)
    if tenancy_id:
        charges_query = charges_query.where(RentCharge.tenancy_id == tenancy_id)
        deposits_query = deposits_query.where(DepositTransaction.tenancy_id == tenancy_id)
    if tenant_id:
        charges_query = charges_query.where(RentCharge.tenant_id == tenant_id)
        deposits_query = deposits_query.where(DepositTransaction.tenant_id == tenant_id)

    charges = list(db.scalars(charges_query).all())
    deposit_txs = list(db.scalars(deposits_query).all())

    today = date.today()

    total_charged = Decimal("0.00")
    total_paid = Decimal("0.00")
    total_outstanding = Decimal("0.00")
    total_overdue = Decimal("0.00")

    pending_count = 0
    overdue_count = 0

    for c in charges:
        if c.status == RentChargeStatus.CANCELLED:
            continue
        _sync_rent_charge_status(c)
        total_charged += c.amount
        total_paid += c.paid_amount
        rem = c.outstanding_amount
        total_outstanding += rem

        if c.status == RentChargeStatus.OVERDUE or (c.due_date < today and rem > 0):
            total_overdue += rem
            overdue_count += 1
        elif c.status == RentChargeStatus.PENDING:
            pending_count += 1

    deposit_rec = Decimal("0.00")
    deposit_ref = Decimal("0.00")
    deposit_ret = Decimal("0.00")

    for dt in deposit_txs:
        if dt.transaction_type == DepositTransactionType.PAYMENT:
            deposit_rec += dt.amount
        elif dt.transaction_type == DepositTransactionType.REFUND:
            deposit_ref += dt.amount
        elif dt.transaction_type == DepositTransactionType.RETENTION:
            deposit_ret += dt.amount

    deposit_held = max(Decimal("0.00"), deposit_rec - deposit_ref - deposit_ret)

    # Agreed deposit sum
    agreed_deposit_query = select(func.sum(Tenancy.security_deposit))
    if property_id:
        agreed_deposit_query = agreed_deposit_query.where(Tenancy.property_id == property_id)
    if tenancy_id:
        agreed_deposit_query = agreed_deposit_query.where(Tenancy.id == tenancy_id)
    if tenant_id:
        agreed_deposit_query = agreed_deposit_query.where(Tenancy.tenant_id == tenant_id)

    agreed_sum = db.scalar(agreed_deposit_query) or Decimal("0.00")
    deposit_outstanding = max(Decimal("0.00"), agreed_sum - deposit_rec)

    return FinancialSummaryOut(
        total_rent_charged=total_charged,
        total_rent_paid=total_paid,
        total_outstanding=total_outstanding,
        total_overdue=total_overdue,
        deposit_agreed=agreed_sum,
        deposit_held=deposit_held,
        deposit_outstanding=deposit_outstanding,
        pending_charges_count=pending_count,
        overdue_charges_count=overdue_count,
    )
