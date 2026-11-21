"""Independent PostgreSQL verification of rentmate_dev after autonomous E2E QA."""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.abspath("backend"))

from sqlalchemy import func, select

from app.core.database import SessionLocal
from app.models import (
    Bed,
    Building,
    DepositTransaction,
    Document,
    Household,
    HouseholdMembership,
    MaintenanceRequest,
    Payment,
    Property,
    PropertyManager,
    RentCharge,
    Room,
    SharedExpense,
    Tenancy,
    Tenant,
    Unit,
    User,
    UserInvitation,
)


def main() -> None:
    db = SessionLocal()
    try:
        # 1. Confirm historical baseline intact
        abc_prop = db.scalar(select(Property).where(Property.name == "abc"))
        assert abc_prop is not None, "Historical property 'abc' MUST exist!"

        seeded_emails = {
            "owner@example.com",
            "manager@example.com",
            "tenant1@example.com",
            "tenant2@example.com",
        }
        present_seeded = set(
            db.scalars(select(User.email).where(User.email.in_(seeded_emails))).all()
        )
        assert present_seeded == seeded_emails, f"Missing seeded accounts: {seeded_emails - present_seeded}"

        # 2. Count total & AUTOQA_2026 records across all domain tables
        autoqa_users = db.scalars(
            select(User).where(User.email.ilike("autoqa_2026_%")).order_by(User.created_at.desc())
        ).all()
        autoqa_invites = db.scalars(
            select(UserInvitation)
            .where(UserInvitation.email.ilike("autoqa_2026_%"))
            .order_by(UserInvitation.created_at.desc())
        ).all()
        autoqa_props = db.scalars(
            select(Property).where(Property.name.ilike("AUTOQA_2026_%"))
        ).all()
        autoqa_bldgs = db.scalars(
            select(Building).where(Building.name.ilike("AUTOQA_2026_%"))
        ).all()
        autoqa_tenants = db.scalars(
            select(Tenant).where(Tenant.email.ilike("autoqa_2026_%"))
        ).all()
        autoqa_households = db.scalars(
            select(Household).where(Household.name.ilike("AUTOQA_2026_%"))
        ).all()
        autoqa_expenses = db.scalars(
            select(SharedExpense).where(SharedExpense.title.ilike("AUTOQA_2026_%"))
        ).all()
        autoqa_maint = db.scalars(
            select(MaintenanceRequest).where(MaintenanceRequest.title.ilike("AUTOQA_2026_%"))
        ).all()
        autoqa_docs = db.scalars(
            select(Document).where(Document.title.ilike("AUTOQA_2026_%"))
        ).all()

        print("=== INDEPENDENT POSTGRESQL VERIFICATION (rentmate_dev) ===")
        print(f"Historical property 'abc' intact: YES (id={abc_prop.id})")
        print(f"Seeded baseline accounts intact:  YES ({len(present_seeded)}/4)")
        print("--- Total Table Counts ---")
        for name, model in [
            ("users", User),
            ("user_invitations", UserInvitation),
            ("property_managers", PropertyManager),
            ("properties", Property),
            ("buildings", Building),
            ("units", Unit),
            ("rooms", Room),
            ("beds", Bed),
            ("tenants", Tenant),
            ("tenancies", Tenancy),
            ("rent_charges", RentCharge),
            ("payments", Payment),
            ("deposit_transactions", DepositTransaction),
            ("households", Household),
            ("household_memberships", HouseholdMembership),
            ("shared_expenses", SharedExpense),
            ("maintenance_requests", MaintenanceRequest),
            ("documents", Document),
        ]:
            cnt = db.scalar(select(func.count()).select_from(model))
            print(f"  {name:<24} {cnt}")

        print("--- AUTOQA_2026 Persisted Records ---")
        print(f"  AUTOQA_2026 Users:               {len(autoqa_users)}")
        for u in autoqa_users[:5]:
            print(f"    - {u.email} | roles={[r.name for r in u.roles]} | active={u.is_active}")
        print(f"  AUTOQA_2026 Invitations:         {len(autoqa_invites)}")
        for inv in autoqa_invites[:5]:
            print(f"    - {inv.email} | role={inv.role_name} | accepted={inv.accepted_at is not None}")
        print(f"  AUTOQA_2026 Properties:          {len(autoqa_props)}")
        print(f"  AUTOQA_2026 Buildings:           {len(autoqa_bldgs)}")
        print(f"  AUTOQA_2026 Tenants:             {len(autoqa_tenants)}")
        print(f"  AUTOQA_2026 Households:          {len(autoqa_households)}")
        print(f"  AUTOQA_2026 Shared Expenses:     {len(autoqa_expenses)}")
        print(f"  AUTOQA_2026 Maintenance Tickets: {len(autoqa_maint)}")
        print(f"  AUTOQA_2026 Documents:           {len(autoqa_docs)}")
        print("==========================================================")
    finally:
        db.close()


if __name__ == "__main__":
    main()
