"""Phase 7 Shared Expenses and Settlements domain service layer.

Handles expense creation, split calculations (equal, custom, percentage),
rounding remainder distribution, household net balance engine, settlement
suggestions, settlement lifecycle, and RBAC / IDOR authorization checks.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import UTC, date, datetime
from decimal import ROUND_DOWN, Decimal

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.models import (
    ExpenseParticipant,
    Household,
    HouseholdMembership,
    Settlement,
    SharedExpense,
    Tenant,
    User,
)
from app.models.enums import (
    ExpenseCategory,
    ExpenseSplitType,
    ExpenseStatus,
    HouseholdMembershipStatus,
    SettlementStatus,
)
from app.schemas.common import validate_page
from app.schemas.expense import (
    ExpenseCreate,
    ExpenseListResponse,
    ExpenseParticipantResponse,
    ExpenseResponse,
    ExpenseUpdate,
    HouseholdBalanceResponse,
    ParticipantSplitInput,
    SettlementCreate,
    SettlementListResponse,
    SettlementResponse,
    SettlementSuggestionResponse,
    TenantBalanceItem,
)
from app.services.access import AccessError, is_admin, require_property_access
from app.services.errors import ConflictError, NotFoundError, ValidationError


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _today() -> date:
    return date.today()


# ============================================================================
# Authorization Helpers
# ============================================================================

def require_household_expense_access(
    db: Session, user: User, household_id: uuid.UUID
) -> Household:
    """Return household if user manages its property OR is a member of the household.

    Raises AccessError (404) for unauthorized lookups to prevent IDOR / enumeration.
    """
    household = db.get(Household, household_id)
    if household is None:
        raise AccessError("Household not found.")

    if is_admin(user):
        return household

    # Check property owner / manager access
    try:
        require_property_access(household.property_id, user, db)
        return household
    except AccessError:
        pass

    # Check if user is a tenant member of this household
    tenant = db.scalar(select(Tenant).where(Tenant.email == user.email))
    if tenant is not None:
        membership = db.scalar(
            select(HouseholdMembership).where(
                HouseholdMembership.household_id == household_id,
                HouseholdMembership.tenant_id == tenant.id,
            )
        )
        if membership is not None:
            return household

    raise AccessError("Household not found.")


def _get_tenant_for_user(db: Session, user: User) -> Tenant | None:
    """Find tenant record matching current user email."""
    return db.scalar(select(Tenant).where(Tenant.email == user.email))


def _validate_household_tenant(
    db: Session, household_id: uuid.UUID, tenant_id: uuid.UUID
) -> Tenant:
    """Verify tenant exists and is a valid member of the specified household."""
    tenant = db.get(Tenant, tenant_id)
    if tenant is None:
        raise NotFoundError("Tenant not found.")

    membership = db.scalar(
        select(HouseholdMembership).where(
            HouseholdMembership.household_id == household_id,
            HouseholdMembership.tenant_id == tenant_id,
        )
    )
    if membership is None:
        raise ValidationError(f"Tenant '{tenant.full_name}' is not a member of this household.")

    return tenant


# ============================================================================
# Split Math & Rounding Strategy
# ============================================================================

def calculate_splits(
    total_amount: Decimal,
    split_type: ExpenseSplitType,
    participants: Sequence[ParticipantSplitInput],
) -> list[tuple[uuid.UUID, Decimal, Decimal | None]]:
    """Calculate participant share amounts and percentages deterministically.

    Returns list of tuples: (tenant_id, share_amount, share_percentage)
    Guarantees sum(share_amounts) == total_amount with zero loss/gain of pennies.
    """
    if not participants:
        raise ValidationError("Expense must have at least one participant.")

    # Check participant uniqueness
    tenant_ids = [p.tenant_id for p in participants]
    if len(tenant_ids) != len(set(tenant_ids)):
        raise ValidationError("Duplicate participants are not allowed in an expense.")

    num_participants = len(participants)

    if split_type == ExpenseSplitType.EQUAL:
        base_share = (total_amount / Decimal(num_participants)).quantize(
            Decimal("0.01"), rounding=ROUND_DOWN
        )
        allocated_sum = base_share * Decimal(num_participants)
        remainder_cents = int((total_amount - allocated_sum) * Decimal(100))

        results: list[tuple[uuid.UUID, Decimal, Decimal | None]] = []
        for idx, p in enumerate(participants):
            extra = Decimal("0.01") if idx < remainder_cents else Decimal("0.00")
            share = base_share + extra
            percentage = (
                (share / total_amount * Decimal(100)).quantize(Decimal("0.01"))
                if total_amount > 0
                else Decimal("0.00")
            )
            results.append((p.tenant_id, share, percentage))

        return results

    elif split_type == ExpenseSplitType.CUSTOM_AMOUNT:
        results = []
        total_custom = Decimal("0.00")
        for p in participants:
            if p.custom_amount is None or p.custom_amount < Decimal("0.00"):
                msg = f"Custom amount for tenant {p.tenant_id} must be non-negative."
                raise ValidationError(msg)
            custom_amt = p.custom_amount.quantize(Decimal("0.01"))
            total_custom += custom_amt
            percentage = (
                (custom_amt / total_amount * Decimal(100)).quantize(Decimal("0.01"))
                if total_amount > 0
                else Decimal("0.00")
            )
            results.append((p.tenant_id, custom_amt, percentage))

        if total_custom != total_amount.quantize(Decimal("0.01")):
            msg = (
                f"Sum of custom participant shares (₹{total_custom}) "
                f"does not equal expense total (₹{total_amount})."
            )
            raise ValidationError(msg)

        return results

    elif split_type == ExpenseSplitType.PERCENTAGE:
        total_pct = Decimal("0.00")
        for p in participants:
            if (
                p.percentage is None
                or p.percentage < Decimal("0.00")
                or p.percentage > Decimal("100.00")
            ):
                msg = f"Percentage for tenant {p.tenant_id} must be between 0 and 100."
                raise ValidationError(msg)
            total_pct += p.percentage

        if total_pct.quantize(Decimal("0.01")) != Decimal("100.00"):
            msg = f"Sum of participant percentages ({total_pct}%) must equal exactly 100.00%."
            raise ValidationError(msg)

        raw_shares: list[Decimal] = []
        for p in participants:
            pct = p.percentage if p.percentage is not None else Decimal("0.00")
            raw_share = (total_amount * pct / Decimal(100)).quantize(
                Decimal("0.01"), rounding=ROUND_DOWN
            )
            raw_shares.append(raw_share)

        sum_raw = sum(raw_shares)
        remainder_cents = int((total_amount - sum_raw) * Decimal(100))

        results = []
        for idx, p in enumerate(participants):
            pct = p.percentage if p.percentage is not None else Decimal("0.00")
            extra = Decimal("0.01") if idx < remainder_cents else Decimal("0.00")
            share = raw_shares[idx] + extra
            results.append((p.tenant_id, share, pct.quantize(Decimal("0.01"))))

        return results

    else:
        raise ValidationError(f"Unsupported split type: {split_type}")


# ============================================================================
# Response Building Helpers
# ============================================================================

def _build_participant_response(
    p: ExpenseParticipant, tenant_name: str | None = None
) -> ExpenseParticipantResponse:
    name = tenant_name or (p.tenant.full_name if p.tenant else None)
    return ExpenseParticipantResponse(
        id=p.id,
        expense_id=p.expense_id,
        tenant_id=p.tenant_id,
        tenant_name=name,
        split_type=p.split_type,
        share_amount=p.share_amount,
        share_percentage=p.share_percentage,
        created_at=p.created_at,
        updated_at=p.updated_at,
    )


def _build_expense_response(
    expense: SharedExpense, db: Session
) -> ExpenseResponse:
    payer_name = expense.payer.full_name if expense.payer else None

    participants_resp: list[ExpenseParticipantResponse] = []
    for p in expense.participants:
        participants_resp.append(_build_participant_response(p))

    return ExpenseResponse(
        id=expense.id,
        household_id=expense.household_id,
        payer_tenant_id=expense.payer_tenant_id,
        payer_name=payer_name,
        title=expense.title,
        description=expense.description,
        category=expense.category,
        total_amount=expense.total_amount,
        expense_date=expense.expense_date,
        status=expense.status,
        created_by_user_id=expense.created_by_user_id,
        created_at=expense.created_at,
        updated_at=expense.updated_at,
        participants=participants_resp,
    )


def _build_settlement_response(
    settlement: Settlement, db: Session
) -> SettlementResponse:
    from_name = settlement.from_tenant.full_name if settlement.from_tenant else None
    to_name = settlement.to_tenant.full_name if settlement.to_tenant else None

    return SettlementResponse(
        id=settlement.id,
        household_id=settlement.household_id,
        from_tenant_id=settlement.from_tenant_id,
        from_tenant_name=from_name,
        to_tenant_id=settlement.to_tenant_id,
        to_tenant_name=to_name,
        amount=settlement.amount,
        status=settlement.status,
        settlement_date=settlement.settlement_date,
        notes=settlement.notes,
        created_by_user_id=settlement.created_by_user_id,
        created_at=settlement.created_at,
        updated_at=settlement.updated_at,
    )


# ============================================================================
# Shared Expense CRUD & Workflow
# ============================================================================

def create_expense(
    db: Session, user: User, payload: ExpenseCreate
) -> ExpenseResponse:
    """Create a new shared expense for a household in a single atomic transaction."""
    household = require_household_expense_access(db, user, payload.household_id)

    _validate_household_tenant(db, household.id, payload.payer_tenant_id)

    for p_input in payload.participants:
        _validate_household_tenant(db, household.id, p_input.tenant_id)

    calculated_splits = calculate_splits(
        payload.total_amount, payload.split_type, payload.participants
    )

    expense = SharedExpense(
        household_id=household.id,
        payer_tenant_id=payload.payer_tenant_id,
        title=payload.title,
        description=payload.description,
        category=payload.category,
        total_amount=payload.total_amount.quantize(Decimal("0.01")),
        expense_date=payload.expense_date,
        status=ExpenseStatus.ACTIVE,
        created_by_user_id=user.id,
    )
    db.add(expense)
    db.flush()

    for tenant_id, share_amt, share_pct in calculated_splits:
        participant = ExpenseParticipant(
            expense_id=expense.id,
            tenant_id=tenant_id,
            split_type=payload.split_type,
            share_amount=share_amt,
            share_percentage=share_pct,
        )
        db.add(participant)

    db.commit()
    db.refresh(expense)

    return _build_expense_response(expense, db)


def get_expense_detail(
    db: Session, user: User, expense_id: uuid.UUID
) -> ExpenseResponse:
    """Get single shared expense details with participants."""
    expense = db.get(SharedExpense, expense_id)
    if expense is None:
        raise AccessError("Expense not found.")

    require_household_expense_access(db, user, expense.household_id)
    return _build_expense_response(expense, db)


def list_expenses(
    db: Session,
    user: User,
    household_id: uuid.UUID | None = None,
    category: ExpenseCategory | None = None,
    status: ExpenseStatus | None = None,
    payer_tenant_id: uuid.UUID | None = None,
    participant_tenant_id: uuid.UUID | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    search: str | None = None,
    page: int = 1,
    limit: int = 10,
) -> ExpenseListResponse:
    """List shared expenses with filters and pagination."""
    page, limit = validate_page(page, limit)

    query = select(SharedExpense)

    if household_id is not None:
        require_household_expense_access(db, user, household_id)
        query = query.where(SharedExpense.household_id == household_id)
    else:
        if not is_admin(user):
            if user.has_role("tenant"):
                tenant = _get_tenant_for_user(db, user)
                if tenant is None:
                    return ExpenseListResponse(items=[], total=0, page=page, limit=limit, pages=0)
                subq = select(HouseholdMembership.household_id).where(
                    HouseholdMembership.tenant_id == tenant.id
                )
                query = query.where(SharedExpense.household_id.in_(subq))
            else:
                accessible_households = db.scalars(
                    select(Household.id).where(
                        Household.owner_id == user.id
                    )
                ).all()
                if not accessible_households:
                    return ExpenseListResponse(items=[], total=0, page=page, limit=limit, pages=0)
                query = query.where(SharedExpense.household_id.in_(accessible_households))

    if category is not None:
        query = query.where(SharedExpense.category == category)

    if status is not None:
        query = query.where(SharedExpense.status == status)

    if payer_tenant_id is not None:
        query = query.where(SharedExpense.payer_tenant_id == payer_tenant_id)

    if participant_tenant_id is not None:
        subq = select(ExpenseParticipant.expense_id).where(
            ExpenseParticipant.tenant_id == participant_tenant_id
        )
        query = query.where(SharedExpense.id.in_(subq))

    if date_from is not None:
        query = query.where(SharedExpense.expense_date >= date_from)

    if date_to is not None:
        query = query.where(SharedExpense.expense_date <= date_to)

    if search:
        term = f"%{search.strip()}%"
        query = query.where(
            or_(
                SharedExpense.title.ilike(term),
                SharedExpense.description.ilike(term),
            )
        )

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    pages = (total + limit - 1) // limit if limit > 0 else 0

    expenses = db.scalars(
        query.order_by(SharedExpense.expense_date.desc(), SharedExpense.created_at.desc())
        .offset((page - 1) * limit)
        .limit(limit)
    ).all()

    items = [_build_expense_response(e, db) for e in expenses]

    return ExpenseListResponse(
        items=items, total=total, page=page, limit=limit, pages=pages
    )


def update_expense(
    db: Session, user: User, expense_id: uuid.UUID, payload: ExpenseUpdate
) -> ExpenseResponse:
    """Update active shared expense details and recalculate participant split shares."""
    expense = db.get(SharedExpense, expense_id)
    if expense is None:
        raise AccessError("Expense not found.")

    require_household_expense_access(db, user, expense.household_id)

    if expense.status == ExpenseStatus.SETTLED:
        raise ConflictError("Cannot modify a settled expense.")

    if expense.status == ExpenseStatus.CANCELLED:
        raise ConflictError("Cannot modify a cancelled expense.")

    if payload.title is not None:
        expense.title = payload.title
    if payload.description is not None:
        expense.description = payload.description
    if payload.category is not None:
        expense.category = payload.category
    if payload.expense_date is not None:
        expense.expense_date = payload.expense_date

    recalculate = False
    new_total = payload.total_amount if payload.total_amount is not None else expense.total_amount
    new_split_type = (
        payload.split_type
        if payload.split_type is not None
        else (
            expense.participants[0].split_type
            if expense.participants
            else ExpenseSplitType.EQUAL
        )
    )

    if (
        payload.total_amount is not None
        or payload.split_type is not None
        or payload.participants is not None
    ):
        recalculate = True

    if recalculate:
        participants_input = payload.participants
        if participants_input is None:
            participants_input = [
                ParticipantSplitInput(
                    tenant_id=p.tenant_id,
                    custom_amount=(
                        p.share_amount
                        if new_split_type == ExpenseSplitType.CUSTOM_AMOUNT
                        else None
                    ),
                    percentage=(
                        p.share_percentage
                        if new_split_type == ExpenseSplitType.PERCENTAGE
                        else None
                    ),
                )
                for p in expense.participants
            ]

        for p_in in participants_input:
            _validate_household_tenant(db, expense.household_id, p_in.tenant_id)

        calculated = calculate_splits(new_total, new_split_type, participants_input)

        expense.total_amount = new_total.quantize(Decimal("0.01"))

        for old_p in list(expense.participants):
            db.delete(old_p)
        db.flush()

        for tenant_id, share_amt, share_pct in calculated:
            new_p = ExpenseParticipant(
                expense_id=expense.id,
                tenant_id=tenant_id,
                split_type=new_split_type,
                share_amount=share_amt,
                share_percentage=share_pct,
            )
            db.add(new_p)

    db.commit()
    db.refresh(expense)

    return _build_expense_response(expense, db)


def cancel_expense(
    db: Session, user: User, expense_id: uuid.UUID
) -> ExpenseResponse:
    """Cancel an active shared expense.

    Preserves historical record while removing from active balances.
    """
    expense = db.get(SharedExpense, expense_id)
    if expense is None:
        raise AccessError("Expense not found.")

    require_household_expense_access(db, user, expense.household_id)

    if expense.status == ExpenseStatus.SETTLED:
        raise ConflictError("Cannot cancel a settled expense.")

    if expense.status == ExpenseStatus.CANCELLED:
        return _build_expense_response(expense, db)

    expense.status = ExpenseStatus.CANCELLED
    db.commit()
    db.refresh(expense)

    return _build_expense_response(expense, db)


# ============================================================================
# Balance Engine & Settlement Suggestions
# ============================================================================

def calculate_household_balances(
    db: Session, user: User, household_id: uuid.UUID
) -> HouseholdBalanceResponse:
    """Calculate combined net balances for all active household members.

    Zero-sum invariant: sum(net_balances) == Decimal('0.00').
    """
    household = require_household_expense_access(db, user, household_id)

    active_memberships = db.scalars(
        select(HouseholdMembership).where(
            HouseholdMembership.household_id == household_id,
            HouseholdMembership.status == HouseholdMembershipStatus.ACTIVE,
        )
    ).all()

    member_tenants: dict[uuid.UUID, Tenant] = {}
    for m in active_memberships:
        if m.tenant:
            member_tenants[m.tenant_id] = m.tenant

    paid_map: dict[uuid.UUID, Decimal] = {}
    share_map: dict[uuid.UUID, Decimal] = {}
    settled_paid_map: dict[uuid.UUID, Decimal] = {}
    settled_recv_map: dict[uuid.UUID, Decimal] = {}

    def ensure_tenant(tid: uuid.UUID) -> None:
        if tid not in paid_map:
            paid_map[tid] = Decimal("0.00")
            share_map[tid] = Decimal("0.00")
            settled_paid_map[tid] = Decimal("0.00")
            settled_recv_map[tid] = Decimal("0.00")
            if tid not in member_tenants:
                t_obj = db.get(Tenant, tid)
                if t_obj:
                    member_tenants[tid] = t_obj

    for tid in member_tenants:
        ensure_tenant(tid)

    active_expenses = db.scalars(
        select(SharedExpense).where(
            SharedExpense.household_id == household_id,
            SharedExpense.status == ExpenseStatus.ACTIVE,
        )
    ).all()

    total_household_expenses = Decimal("0.00")

    for expense in active_expenses:
        total_household_expenses += expense.total_amount
        ensure_tenant(expense.payer_tenant_id)
        paid_map[expense.payer_tenant_id] += expense.total_amount

        for p in expense.participants:
            ensure_tenant(p.tenant_id)
            share_map[p.tenant_id] += p.share_amount

    completed_settlements = db.scalars(
        select(Settlement).where(
            Settlement.household_id == household_id,
            Settlement.status == SettlementStatus.COMPLETED,
        )
    ).all()

    for s in completed_settlements:
        ensure_tenant(s.from_tenant_id)
        ensure_tenant(s.to_tenant_id)
        settled_paid_map[s.from_tenant_id] += s.amount
        settled_recv_map[s.to_tenant_id] += s.amount

    balance_items: list[TenantBalanceItem] = []
    net_sum = Decimal("0.00")

    sorted_tenant_ids = sorted(
        member_tenants.keys(),
        key=lambda tid: (
            member_tenants[tid].full_name.lower()
            if tid in member_tenants
            else str(tid)
        ),
    )

    for tid in sorted_tenant_ids:
        tenant_obj = member_tenants.get(tid)
        t_name = tenant_obj.full_name if tenant_obj else "Unknown"

        t_paid = paid_map.get(tid, Decimal("0.00"))
        t_share = share_map.get(tid, Decimal("0.00"))
        s_paid = settled_paid_map.get(tid, Decimal("0.00"))
        s_recv = settled_recv_map.get(tid, Decimal("0.00"))

        net_bal = (t_paid + s_paid) - (t_share + s_recv)
        net_bal = net_bal.quantize(Decimal("0.01"))
        net_sum += net_bal

        if net_bal > Decimal("0.00"):
            lbl = f"You are owed ₹{net_bal:,.2f}"
        elif net_bal < Decimal("0.00"):
            abs_bal = abs(net_bal)
            lbl = f"You owe ₹{abs_bal:,.2f}"
        else:
            lbl = "Settled"

        balance_items.append(
            TenantBalanceItem(
                tenant_id=tid,
                tenant_name=t_name,
                total_paid=t_paid,
                total_share=t_share,
                net_balance=net_bal,
                status_label=lbl,
            )
        )

    return HouseholdBalanceResponse(
        household_id=household_id,
        household_name=household.name,
        total_expenses=total_household_expenses,
        balances=balance_items,
        net_sum=net_sum.quantize(Decimal("0.01")),
    )


def get_settlement_suggestions(
    db: Session, user: User, household_id: uuid.UUID
) -> list[SettlementSuggestionResponse]:
    """Generate optimal settlement suggestions matching debtors to creditors."""
    balance_resp = calculate_household_balances(db, user, household_id)

    debtors: list[tuple[uuid.UUID, str, Decimal]] = []
    creditors: list[tuple[uuid.UUID, str, Decimal]] = []

    for b in balance_resp.balances:
        if b.net_balance < Decimal("0.00"):
            debtors.append((b.tenant_id, b.tenant_name, abs(b.net_balance)))
        elif b.net_balance > Decimal("0.00"):
            creditors.append((b.tenant_id, b.tenant_name, b.net_balance))

    debtors.sort(key=lambda x: x[2], reverse=True)
    creditors.sort(key=lambda x: x[2], reverse=True)

    suggestions: list[SettlementSuggestionResponse] = []

    d_idx = 0
    c_idx = 0

    debtor_amounts = [d[2] for d in debtors]
    creditor_amounts = [c[2] for c in creditors]

    while d_idx < len(debtors) and c_idx < len(creditors):
        d_id, d_name, _ = debtors[d_idx]
        c_id, c_name, _ = creditors[c_idx]

        d_rem = debtor_amounts[d_idx]
        c_rem = creditor_amounts[c_idx]

        settle_amt = min(d_rem, c_rem).quantize(Decimal("0.01"))

        if settle_amt > Decimal("0.00"):
            suggestions.append(
                SettlementSuggestionResponse(
                    household_id=household_id,
                    from_tenant_id=d_id,
                    from_tenant_name=d_name,
                    to_tenant_id=c_id,
                    to_tenant_name=c_name,
                    amount=settle_amt,
                )
            )

        debtor_amounts[d_idx] -= settle_amt
        creditor_amounts[c_idx] -= settle_amt

        if debtor_amounts[d_idx] <= Decimal("0.00"):
            d_idx += 1
        if creditor_amounts[c_idx] <= Decimal("0.00"):
            c_idx += 1

    return suggestions


# ============================================================================
# Settlement CRUD & Lifecycle
# ============================================================================

def create_settlement(
    db: Session, user: User, payload: SettlementCreate
) -> SettlementResponse:
    """Create a new debt settlement between two household members."""
    household = require_household_expense_access(db, user, payload.household_id)

    if payload.from_tenant_id == payload.to_tenant_id:
        raise ValidationError("From tenant and to tenant must be different.")

    _validate_household_tenant(db, household.id, payload.from_tenant_id)
    _validate_household_tenant(db, household.id, payload.to_tenant_id)

    settlement = Settlement(
        household_id=household.id,
        from_tenant_id=payload.from_tenant_id,
        to_tenant_id=payload.to_tenant_id,
        amount=payload.amount.quantize(Decimal("0.01")),
        status=SettlementStatus.PENDING,
        settlement_date=payload.settlement_date or _today(),
        notes=payload.notes,
        created_by_user_id=user.id,
    )
    db.add(settlement)
    db.commit()
    db.refresh(settlement)

    return _build_settlement_response(settlement, db)


def complete_settlement(
    db: Session, user: User, settlement_id: uuid.UUID
) -> SettlementResponse:
    """Mark a pending settlement as COMPLETED.

    Idempotent / protects against duplicate application.
    """
    settlement = db.get(Settlement, settlement_id)
    if settlement is None:
        raise AccessError("Settlement not found.")

    require_household_expense_access(db, user, settlement.household_id)

    if settlement.status == SettlementStatus.COMPLETED:
        return _build_settlement_response(settlement, db)

    if settlement.status == SettlementStatus.CANCELLED:
        raise ConflictError("Cannot complete a cancelled settlement.")

    settlement.status = SettlementStatus.COMPLETED
    if settlement.settlement_date is None:
        settlement.settlement_date = _today()

    db.commit()
    db.refresh(settlement)

    return _build_settlement_response(settlement, db)


def cancel_settlement(
    db: Session, user: User, settlement_id: uuid.UUID
) -> SettlementResponse:
    """Cancel a pending settlement. Completed settlements cannot be cancelled."""
    settlement = db.get(Settlement, settlement_id)
    if settlement is None:
        raise AccessError("Settlement not found.")

    require_household_expense_access(db, user, settlement.household_id)

    if settlement.status == SettlementStatus.COMPLETED:
        msg = "Completed settlements cannot be cancelled to preserve financial history."
        raise ConflictError(msg)

    if settlement.status == SettlementStatus.CANCELLED:
        return _build_settlement_response(settlement, db)

    settlement.status = SettlementStatus.CANCELLED
    db.commit()
    db.refresh(settlement)

    return _build_settlement_response(settlement, db)


def get_settlement_detail(
    db: Session, user: User, settlement_id: uuid.UUID
) -> SettlementResponse:
    """Get details of a single settlement record."""
    settlement = db.get(Settlement, settlement_id)
    if settlement is None:
        raise AccessError("Settlement not found.")

    require_household_expense_access(db, user, settlement.household_id)
    return _build_settlement_response(settlement, db)


def list_settlements(
    db: Session,
    user: User,
    household_id: uuid.UUID | None = None,
    from_tenant_id: uuid.UUID | None = None,
    to_tenant_id: uuid.UUID | None = None,
    status: SettlementStatus | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    page: int = 1,
    limit: int = 10,
) -> SettlementListResponse:
    """List settlements with filtering and pagination."""
    page, limit = validate_page(page, limit)

    query = select(Settlement)

    if household_id is not None:
        require_household_expense_access(db, user, household_id)
        query = query.where(Settlement.household_id == household_id)
    else:
        if not is_admin(user):
            if user.has_role("tenant"):
                tenant = _get_tenant_for_user(db, user)
                if tenant is None:
                    return SettlementListResponse(
                        items=[], total=0, page=page, limit=limit, pages=0
                    )
                subq = select(HouseholdMembership.household_id).where(
                    HouseholdMembership.tenant_id == tenant.id
                )
                query = query.where(Settlement.household_id.in_(subq))
            else:
                accessible_households = db.scalars(
                    select(Household.id).where(
                        Household.owner_id == user.id
                    )
                ).all()
                if not accessible_households:
                    return SettlementListResponse(
                        items=[], total=0, page=page, limit=limit, pages=0
                    )
                query = query.where(Settlement.household_id.in_(accessible_households))

    if from_tenant_id is not None:
        query = query.where(Settlement.from_tenant_id == from_tenant_id)

    if to_tenant_id is not None:
        query = query.where(Settlement.to_tenant_id == to_tenant_id)

    if status is not None:
        query = query.where(Settlement.status == status)

    if date_from is not None:
        query = query.where(Settlement.settlement_date >= date_from)

    if date_to is not None:
        query = query.where(Settlement.settlement_date <= date_to)

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    pages = (total + limit - 1) // limit if limit > 0 else 0

    settlements = db.scalars(
        query.order_by(Settlement.created_at.desc())
        .offset((page - 1) * limit)
        .limit(limit)
    ).all()

    items = [_build_settlement_response(s, db) for s in settlements]

    return SettlementListResponse(
        items=items, total=total, page=page, limit=limit, pages=pages
    )


def get_my_expenses(
    db: Session, user: User, page: int = 1, limit: int = 10
) -> ExpenseListResponse:
    """Get expenses involving currently logged in tenant as payer or participant."""
    tenant = _get_tenant_for_user(db, user)
    if tenant is None:
        return ExpenseListResponse(items=[], total=0, page=page, limit=10, pages=0)

    return list_expenses(
        db, user, participant_tenant_id=tenant.id, page=page, limit=limit
    )


def get_my_balances(
    db: Session, user: User
) -> HouseholdBalanceResponse | None:
    """Get active household balance summary for currently logged in tenant."""
    tenant = _get_tenant_for_user(db, user)
    if tenant is None:
        return None

    active_membership = db.scalar(
        select(HouseholdMembership).where(
            HouseholdMembership.tenant_id == tenant.id,
            HouseholdMembership.status == HouseholdMembershipStatus.ACTIVE,
        )
    )
    if active_membership is None:
        return None

    return calculate_household_balances(db, user, active_membership.household_id)
