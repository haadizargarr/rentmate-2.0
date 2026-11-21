"""AI Rental & Expense Assistant Service.

Authoritatively queries existing database records for rent charges, payments,
security deposits, shared expenses, splits, and settlements. Performs decimal-safe
calculations and uses the AI provider to generate natural-language explanations
and budgeting insights.
"""

from __future__ import annotations

import json
import logging
from collections import defaultdict
from datetime import date
from decimal import Decimal
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.enums import (
    DepositTransactionType,
    ExpenseStatus,
    HouseholdMembershipStatus,
    RentChargeStatus,
    SettlementStatus,
)
from app.models.expense import ExpenseParticipant, Settlement, SharedExpense
from app.models.finance import DepositTransaction, RentCharge
from app.models.household import HouseholdMembership
from app.models.property import Property, PropertyManager
from app.models.tenant import Tenancy, Tenant
from app.models.user import User
from app.schemas.ai import (
    CategoryBreakdown,
    FinanceQuestionResponse,
    FinancialFigures,
)
from app.services.ai_listing import _get_provider
from app.services.ai_provider import AIProviderError

logger = logging.getLogger(__name__)


def _format_curr(val: Decimal) -> str:
    """Format decimal amount with currency symbol for LLM prompt."""
    return f"${val:,.2f}"


def collect_user_financial_context(
    db: Session, user: User
) -> dict[str, Any]:
    """Retrieve and calculate authoritative financial records for the authenticated user.

    Uses decimal-safe arithmetic. Strictly scopes records to the user's authorized identity.
    """
    today = date.today()
    record_categories: list[str] = []
    limitations: list[str] = []

    # 1. Identify Tenant profile
    tenant = db.scalar(select(Tenant).where(Tenant.email == user.email))

    # Initialize Figures
    total_rent_charged = Decimal("0.00")
    total_rent_paid = Decimal("0.00")
    total_rent_outstanding = Decimal("0.00")
    total_rent_overdue = Decimal("0.00")
    next_payment_amount: Decimal | None = None
    next_payment_due_date: str | None = None

    security_deposit_agreed = Decimal("0.00")
    security_deposit_held = Decimal("0.00")

    total_expenses_paid = Decimal("0.00")
    total_expense_share = Decimal("0.00")
    net_household_balance = Decimal("0.00")
    settlements_completed_amount = Decimal("0.00")
    settlements_pending_amount = Decimal("0.00")

    category_totals: dict[str, Decimal] = defaultdict(lambda: Decimal("0.00"))
    category_counts: dict[str, int] = defaultdict(int)

    recent_rent_items: list[dict[str, Any]] = []
    recent_shared_items: list[dict[str, Any]] = []
    recent_settlement_items: list[dict[str, Any]] = []

    if tenant is not None:
        # A. Rent Charges & Payments
        charges = list(
            db.scalars(
                select(RentCharge)
                .where(RentCharge.tenant_id == tenant.id)
                .order_by(RentCharge.due_date.asc())
            ).all()
        )
        if charges:
            record_categories.append("rent_charges")
            for c in charges:
                if c.status == RentChargeStatus.CANCELLED:
                    continue
                total_rent_charged += c.amount
                total_rent_paid += c.paid_amount
                rem = c.outstanding_amount
                total_rent_outstanding += rem

                is_overdue = (
                    c.status == RentChargeStatus.OVERDUE
                    or (c.due_date < today and rem > Decimal("0.00"))
                )
                if is_overdue:
                    total_rent_overdue += rem

                # Check for next upcoming payment
                if rem > Decimal("0.00") and next_payment_amount is None:
                    next_payment_amount = rem
                    next_payment_due_date = c.due_date.isoformat()

                recent_rent_items.append(
                    {
                        "due_date": c.due_date.isoformat(),
                        "amount": _format_curr(c.amount),
                        "paid": _format_curr(c.paid_amount),
                        "outstanding": _format_curr(rem),
                        "status": "OVERDUE" if is_overdue else str(c.status),
                    }
                )

        # B. Security Deposits (Distinct from ordinary rent)
        dep_txs = list(
            db.scalars(
                select(DepositTransaction).where(DepositTransaction.tenant_id == tenant.id)
            ).all()
        )
        if dep_txs:
            record_categories.append("deposit_transactions")
            dep_received = Decimal("0.00")
            dep_refunded = Decimal("0.00")
            dep_retained = Decimal("0.00")
            for dt in dep_txs:
                if dt.transaction_type == DepositTransactionType.PAYMENT:
                    dep_received += dt.amount
                elif dt.transaction_type == DepositTransactionType.REFUND:
                    dep_refunded += dt.amount
                elif dt.transaction_type == DepositTransactionType.RETENTION:
                    dep_retained += dt.amount
            security_deposit_held = max(
                Decimal("0.00"), dep_received - dep_refunded - dep_retained
            )

        # Agreed deposit across active tenancies
        agreed_sum = db.scalar(
            select(func.sum(Tenancy.security_deposit)).where(Tenancy.tenant_id == tenant.id)
        )
        if agreed_sum is not None:
            security_deposit_agreed = agreed_sum

        # C. Shared Household Expenses & Balances
        memberships = list(
            db.scalars(
                select(HouseholdMembership).where(
                    HouseholdMembership.tenant_id == tenant.id,
                    HouseholdMembership.status == HouseholdMembershipStatus.ACTIVE,
                )
            ).all()
        )

        household_ids = [m.household_id for m in memberships]
        if household_ids:
            record_categories.append("shared_expenses")
            # 1. Expenses where user is payer
            paid_expenses = list(
                db.scalars(
                    select(SharedExpense).where(
                        SharedExpense.household_id.in_(household_ids),
                        SharedExpense.payer_tenant_id == tenant.id,
                        SharedExpense.status == ExpenseStatus.ACTIVE,
                    )
                ).all()
            )
            for pe in paid_expenses:
                total_expenses_paid += pe.total_amount
                category_totals[str(pe.category)] += pe.total_amount
                category_counts[str(pe.category)] += 1
                recent_shared_items.append(
                    {
                        "title": pe.title,
                        "category": str(pe.category),
                        "total_amount": _format_curr(pe.total_amount),
                        "expense_date": pe.expense_date.isoformat(),
                        "role": "payer",
                    }
                )

            # 2. Participant split obligations
            split_shares = list(
                db.scalars(
                    select(ExpenseParticipant)
                    .join(SharedExpense, SharedExpense.id == ExpenseParticipant.expense_id)
                    .where(
                        ExpenseParticipant.tenant_id == tenant.id,
                        SharedExpense.status == ExpenseStatus.ACTIVE,
                    )
                ).all()
            )
            for sp in split_shares:
                total_expense_share += sp.share_amount
                # If tenant wasn't payer, record their share in category breakdown
                if sp.expense and sp.expense.payer_tenant_id != tenant.id:
                    category_totals[str(sp.expense.category)] += sp.share_amount
                    category_counts[str(sp.expense.category)] += 1

            # 3. Debt settlements involving user
            settlements = list(
                db.scalars(
                    select(Settlement).where(
                        (Settlement.from_tenant_id == tenant.id)
                        | (Settlement.to_tenant_id == tenant.id)
                    )
                ).all()
            )
            settled_paid = Decimal("0.00")
            settled_received = Decimal("0.00")

            if settlements:
                record_categories.append("settlements")
                for s in settlements:
                    if s.status == SettlementStatus.COMPLETED:
                        settlements_completed_amount += s.amount
                        if s.from_tenant_id == tenant.id:
                            settled_paid += s.amount
                        elif s.to_tenant_id == tenant.id:
                            settled_received += s.amount
                    elif s.status == SettlementStatus.PENDING:
                        settlements_pending_amount += s.amount

                    recent_settlement_items.append(
                        {
                            "amount": _format_curr(s.amount),
                            "status": str(s.status),
                            "direction": "paying" if s.from_tenant_id == tenant.id else "receiving",
                            "date": s.settlement_date.isoformat() if s.settlement_date else None,
                        }
                    )

            # Net Balance = (Paid Upfront - Share Owed) + (Settlements Paid - Settlements Received)
            net_household_balance = (total_expenses_paid - total_expense_share) + (
                settled_paid - settled_received
            )
    else:
        # User is not a registered tenant; check if property owner / manager
        owned_props = list(
            db.scalars(select(Property).where(Property.owner_id == user.id)).all()
        )
        pm_props = list(
            db.scalars(
                select(PropertyManager).where(PropertyManager.user_id == user.id)
            ).all()
        )
        managed_prop_ids = {p.id for p in owned_props} | {pm.property_id for pm in pm_props}

        if managed_prop_ids:
            record_categories.append("property_portfolio")
            prop_charges = list(
                db.scalars(
                    select(RentCharge).where(RentCharge.property_id.in_(managed_prop_ids))
                ).all()
            )
            for pc in prop_charges:
                if pc.status != RentChargeStatus.CANCELLED:
                    total_rent_charged += pc.amount
                    total_rent_paid += pc.paid_amount
                    rem = pc.outstanding_amount
                    total_rent_outstanding += rem
                    if pc.status == RentChargeStatus.OVERDUE or (
                        pc.due_date < today and rem > Decimal("0.00")
                    ):
                        total_rent_overdue += rem
        else:
            limitations.append(
                "No tenant profile, lease tenancies, or property ownership records found "
                "for this account."
            )

    breakdown_list = [
        CategoryBreakdown(category=cat, total_amount=amt, count=category_counts[cat])
        for cat, amt in sorted(category_totals.items())
    ]

    figures = FinancialFigures(
        total_rent_charged=total_rent_charged,
        total_rent_paid=total_rent_paid,
        total_rent_outstanding=total_rent_outstanding,
        total_rent_overdue=total_rent_overdue,
        next_payment_amount=next_payment_amount,
        next_payment_due_date=next_payment_due_date,
        security_deposit_agreed=security_deposit_agreed,
        security_deposit_held=security_deposit_held,
        total_expenses_paid_by_user=total_expenses_paid,
        total_expense_share_owed_by_user=total_expense_share,
        net_household_balance=net_household_balance,
        settlements_completed_amount=settlements_completed_amount,
        settlements_pending_amount=settlements_pending_amount,
    )

    limitations_text = "; ".join(limitations) if limitations else None

    return {
        "figures": figures,
        "category_breakdowns": breakdown_list,
        "record_categories_used": record_categories,
        "limitations_or_missing_info": limitations_text,
        "context_summary": {
            "total_rent_paid": _format_curr(total_rent_paid),
            "total_rent_outstanding": _format_curr(total_rent_outstanding),
            "total_rent_overdue": _format_curr(total_rent_overdue),
            "next_payment": (
                f"{_format_curr(next_payment_amount)} due {next_payment_due_date}"
                if next_payment_amount and next_payment_due_date
                else "None scheduled"
            ),
            "security_deposit_held": _format_curr(security_deposit_held),
            "security_deposit_agreed": _format_curr(security_deposit_agreed),
            "shared_expenses_paid_by_user": _format_curr(total_expenses_paid),
            "user_expense_share_obligation": _format_curr(total_expense_share),
            "net_household_balance": (
                f"+{_format_curr(net_household_balance)} (Roommates owe you)"
                if net_household_balance > Decimal("0.00")
                else (
                    f"-{_format_curr(abs(net_household_balance))} (You owe roommates)"
                    if net_household_balance < Decimal("0.00")
                    else "$0.00 (Settled up)"
                )
            ),
            "completed_settlements": _format_curr(settlements_completed_amount),
            "pending_settlements": _format_curr(settlements_pending_amount),
            "recent_rent_records": recent_rent_items[:5],
            "recent_shared_expenses": recent_shared_items[:5],
            "recent_settlements": recent_settlement_items[:5],
        },
    }


async def answer_financial_question(
    db: Session, user: User, question: str
) -> FinanceQuestionResponse:
    """Analyze user financial context and generate an AI-powered conversational answer."""
    # 1. Authoritative financial calculation (decimal-safe)
    data = collect_user_financial_context(db, user)
    figures: FinancialFigures = data["figures"]
    breakdowns: list[CategoryBreakdown] = data["category_breakdowns"]
    record_categories: list[str] = data["record_categories_used"]
    limitations: str | None = data["limitations_or_missing_info"]
    context_summary = data["context_summary"]

    # 2. Check AI provider readiness
    try:
        provider = _get_provider()
    except AIProviderError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    # 3. Construct prompt with strict financial integrity and anti-hallucination rules
    system_prompt = (
        "You are the RentMate AI Rental & Expense Assistant. Your role is to provide clear, "
        "accurate, and helpful conversational answers about the user's rental and household "
        "finances.\n\n"
        "STRICT FINANCIAL INTEGRITY RULES:\n"
        "1. Base your answer EXCLUSIVELY on the authoritative financial figures provided below. "
        "Do NOT invent, recalculate, or guess different amounts.\n"
        "2. Clearly distinguish between Rent Charges (monthly housing costs), Rent Payments made, "
        "Overdue Rent, and Security Deposits. NEVER treat security deposits as ordinary rent.\n"
        "3. In shared household balances: clearly explain whether the user is owed money by "
        "roommates (positive balance) or owes money to roommates (negative balance).\n"
        "4. If the question asks for information not present in the records, state clearly that "
        "it is unavailable.\n"
        "5. Provide practical, objective budgeting observations where relevant without predicting "
        "future outcomes or making speculative investment claims.\n"
        "6. Do not provide certified legal, banking, or tax advice."
    )

    user_message = (
        f"User Question: {question.strip()}\n\n"
        f"Authoritative Financial Records:\n"
        f"{json.dumps(context_summary, indent=2)}\n\n"
        "Please provide a thorough, polite, and direct conversational answer to the question."
    )

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_message},
    ]

    try:
        explanation = await provider.chat(messages)
        explanation = explanation.strip()
    except AIProviderError as exc:
        logger.error("AI provider error during financial Q&A: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"AI service error: {exc}",
        ) from exc
    except Exception as exc:
        logger.error("Unexpected error during AI financial Q&A: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"AI provider request failed: {exc}",
        ) from exc

    return FinanceQuestionResponse(
        question=question.strip(),
        explanation=explanation,
        financial_figures=figures,
        category_breakdowns=breakdowns,
        record_categories_used=record_categories,
        limitations_or_missing_info=limitations,
    )
