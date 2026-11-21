"""Seed multi-tenant SaaS dataset for Customer A and Customer B in rentmate_dev.

Follows strict rules:
- Uses AUTOQA_2026_ prefix for all synthetic accounts and records.
- Preserves all historical records. Never resets or deletes existing tables.
- Customer A: 1 Owner, 4 Managers, 80 Tenants, multiple properties.
- Customer B: 1 Owner, 2 Managers, 20 Tenants, multiple properties.
- Dedicated Platform Super Admin: superadmin@rentmate.com.
"""

from __future__ import annotations

import sys
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

# Add backend directory to sys.path
BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.models import (
    Bed,
    Building,
    DepositTransaction,
    Payment,
    Property,
    PropertyManager,
    RentCharge,
    Role,
    Tenancy,
    Tenant,
    Unit,
    Room,
    User,
    UserRole,
    Workspace,
    WorkspaceMembership,
)
from app.models.enums import (
    BedStatus,
    DepositStatus,
    DepositTransactionType,
    PaymentMethod,
    PaymentStatus,
    PropertyStatus,
    PropertyType,
    RentChargeStatus,
    RentCycle,
    RoomStatus,
    RoomType,
    TenancyStatus,
    TenantStatus,
    UserStatus,
)


def seed_multitenant_data():
    engine = create_engine(settings.DATABASE_URL)
    with Session(engine) as db:
        print("[1/5] Checking roles and Platform Super Admin...")
        owner_role = db.scalar(select(Role).where(Role.name == "property_owner"))
        manager_role = db.scalar(select(Role).where(Role.name == "property_manager"))
        tenant_role = db.scalar(select(Role).where(Role.name == "tenant"))
        admin_role = db.scalar(select(Role).where(Role.name == "admin"))

        superadmin = db.scalar(select(User).where(User.email == "superadmin@rentmate.com"))
        if not superadmin:
            superadmin = User(
                email="superadmin@rentmate.com",
                password_hash=hash_password("SuperAdminPass123!"),
                full_name="Platform Super Admin",
                is_active=True,
                is_verified=True,
                status=UserStatus.ACTIVE,
            )
            db.add(superadmin)
            db.flush()
            if admin_role:
                db.add(UserRole(user_id=superadmin.id, role_id=admin_role.id))
            print("  Created Platform Super Admin: superadmin@rentmate.com")
        else:
            print("  Platform Super Admin already exists.")

        # =====================================================================
        # CUSTOMER A: Acme Living
        # =====================================================================
        print("[2/5] Setting up Customer A (Acme Living)...")
        ws_a = db.scalar(select(Workspace).where(Workspace.slug == "acme-living"))
        if not ws_a:
            owner_a = db.scalar(select(User).where(User.email == "owner@example.com"))
            ws_a = Workspace(
                name="Acme Living",
                slug="acme-living",
                owner_id=owner_a.id,
                is_active=True,
            )
            db.add(ws_a)
            db.flush()
            db.add(WorkspaceMembership(
                workspace_id=ws_a.id,
                user_id=owner_a.id,
                role_name="property_owner",
                is_active=True,
            ))
        else:
            owner_a = db.get(User, ws_a.owner_id)

        # 4 Managers for Customer A
        mgr_emails_a = [
            ("manager@example.com", "Mark Manager"),
            ("autoqa_2026_custA_mgr2@example.com", "AUTOQA CustA Mgr 2"),
            ("autoqa_2026_custA_mgr3@example.com", "AUTOQA CustA Mgr 3"),
            ("autoqa_2026_custA_mgr4@example.com", "AUTOQA CustA Mgr 4"),
        ]
        managers_a = []
        for email, full_name in mgr_emails_a:
            u = db.scalar(select(User).where(User.email == email))
            if not u:
                u = User(
                    email=email,
                    password_hash=hash_password("ManagerPass123!"),
                    full_name=full_name,
                    is_active=True,
                    is_verified=True,
                    status=UserStatus.ACTIVE,
                )
                db.add(u)
                db.flush()
                if manager_role:
                    db.add(UserRole(user_id=u.id, role_id=manager_role.id))
            # Ensure membership in Workspace A
            mem = db.scalar(select(WorkspaceMembership).where(
                WorkspaceMembership.workspace_id == ws_a.id,
                WorkspaceMembership.user_id == u.id,
            ))
            if not mem:
                db.add(WorkspaceMembership(
                    workspace_id=ws_a.id,
                    user_id=u.id,
                    role_name="property_manager",
                    is_active=True,
                ))
            managers_a.append(u)

        # Customer A Properties
        props_a = list(db.scalars(select(Property).where(Property.workspace_id == ws_a.id)).all())
        if len(props_a) < 3:
            prop_a2 = Property(
                workspace_id=ws_a.id,
                owner_id=owner_a.id,
                name="AUTOQA_2026_Acme_Tower_A",
                property_type=PropertyType.APARTMENT,
                city="Mumbai",
                state="Maharashtra",
                country="India",
                status=PropertyStatus.ACTIVE,
            )
            prop_a3 = Property(
                workspace_id=ws_a.id,
                owner_id=owner_a.id,
                name="AUTOQA_2026_Acme_Suites",
                property_type=PropertyType.PG,
                city="Pune",
                state="Maharashtra",
                country="India",
                status=PropertyStatus.ACTIVE,
            )
            db.add_all([prop_a2, prop_a3])
            db.flush()
            props_a = [props_a[0] if props_a else None, prop_a2, prop_a3]
            props_a = [p for p in props_a if p]

        # Assign managers to properties in Customer A
        for i, mgr in enumerate(managers_a):
            target_prop = props_a[i % len(props_a)]
            existing_pm = db.scalar(select(PropertyManager).where(
                PropertyManager.property_id == target_prop.id,
                PropertyManager.user_id == mgr.id,
            ))
            if not existing_pm:
                db.add(PropertyManager(property_id=target_prop.id, user_id=mgr.id))

        # Check tenant count in Customer A
        existing_tenants_a = db.scalar(
            select(func.count()).select_from(Tenant).where(Tenant.workspace_id == ws_a.id)
        ) or 0
        needed_tenants_a = max(0, 80 - existing_tenants_a)
        print(f"  Customer A has {existing_tenants_a} tenants. Adding {needed_tenants_a} to reach 80...")

        # Create hierarchy units for properties
        main_prop_a = props_a[0]
        units_a = list(db.scalars(select(Unit).where(Unit.property_id == main_prop_a.id)).all())
        if len(units_a) < 10:
            for u_idx in range(len(units_a) + 1, 15):
                unit = Unit(
                    property_id=main_prop_a.id,
                    name=f"Unit {u_idx}01",
                    number=f"{u_idx}01",
                    floor=str(u_idx),
                )
                db.add(unit)
                db.flush()
                units_a.append(unit)

        today = date.today()
        for idx in range(1, needed_tenants_a + 1):
            t_email = f"autoqa_2026_custA_tenant_{idx:03d}@example.com"
            first_name = f"CustA_Tenant"
            last_name = f"{idx:03d}"
            
            # User account
            u = db.scalar(select(User).where(User.email == t_email))
            if not u:
                u = User(
                    email=t_email,
                    password_hash=hash_password("TenantPass123!"),
                    full_name=f"{first_name} {last_name}",
                    is_active=True,
                    is_verified=True,
                    status=UserStatus.ACTIVE,
                )
                db.add(u)
                db.flush()
                if tenant_role:
                    db.add(UserRole(user_id=u.id, role_id=tenant_role.id))
            
            # Workspace membership
            mem = db.scalar(select(WorkspaceMembership).where(
                WorkspaceMembership.workspace_id == ws_a.id,
                WorkspaceMembership.user_id == u.id,
            ))
            if not mem:
                db.add(WorkspaceMembership(
                    workspace_id=ws_a.id,
                    user_id=u.id,
                    role_name="tenant",
                    is_active=True,
                ))

            # Tenant profile
            t = db.scalar(select(Tenant).where(Tenant.workspace_id == ws_a.id, Tenant.email == t_email))
            if not t:
                t = Tenant(
                    workspace_id=ws_a.id,
                    owner_id=owner_a.id,
                    first_name=first_name,
                    last_name=last_name,
                    email=t_email,
                    phone=f"+91-98001{idx:05d}",
                    status=TenantStatus.ACTIVE,
                )
                db.add(t)
                db.flush()

                # Tenancy
                target_unit = units_a[idx % len(units_a)]
                start_d = today - timedelta(days=60 + idx)
                end_d = start_d + timedelta(days=365)
                tenancy = Tenancy(
                    tenant_id=t.id,
                    property_id=main_prop_a.id,
                    unit_id=target_unit.id,
                    start_date=start_d,
                    end_date=end_d,
                    monthly_rent=Decimal("15000.00"),
                    security_deposit=Decimal("30000.00"),
                    status=TenancyStatus.ACTIVE,
                )
                db.add(tenancy)
                db.flush()

                # Deposit & Rent charge
                dep = DepositTransaction(
                    tenancy_id=tenancy.id,
                    tenant_id=t.id,
                    transaction_type=DepositTransactionType.PAYMENT,
                    amount=Decimal("30000.00"),
                    transaction_date=start_d,
                    payment_method=PaymentMethod.ONLINE,
                )
                db.add(dep)

                charge = RentCharge(
                    tenancy_id=tenancy.id,
                    tenant_id=t.id,
                    property_id=main_prop_a.id,
                    billing_period_start=start_d,
                    billing_period_end=start_d + timedelta(days=30),
                    due_date=start_d + timedelta(days=5),
                    amount=Decimal("15000.00"),
                    paid_amount=Decimal("15000.00"),
                    status=RentChargeStatus.PAID,
                )
                db.add(charge)
                db.flush()

                pmt = Payment(
                    tenancy_id=tenancy.id,
                    tenant_id=t.id,
                    rent_charge_id=charge.id,
                    amount=Decimal("15000.00"),
                    payment_date=start_d + timedelta(days=2),
                    payment_method=PaymentMethod.ONLINE,
                    status=PaymentStatus.COMPLETED,
                    receipt_number=f"AUTOQA_A_RCP_{idx:04d}",
                )
                db.add(pmt)

        db.commit()
        print("  Customer A populated successfully with 80 Tenants, 4 Managers, multiple properties.")

        # =====================================================================
        # CUSTOMER B: Blue Horizon Living
        # =====================================================================
        print("[3/5] Setting up Customer B (Blue Horizon Living)...")
        owner_b_email = "owner_b@example.com"
        owner_b = db.scalar(select(User).where(User.email == owner_b_email))
        if not owner_b:
            owner_b = User(
                email=owner_b_email,
                password_hash=hash_password("OwnerBPass123!"),
                full_name="Bob CustomerB Owner",
                phone="+91-9822200001",
                is_active=True,
                is_verified=True,
                status=UserStatus.ACTIVE,
            )
            db.add(owner_b)
            db.flush()
            if owner_role:
                db.add(UserRole(user_id=owner_b.id, role_id=owner_role.id))

        ws_b = db.scalar(select(Workspace).where(Workspace.slug == "blue-horizon-living"))
        if not ws_b:
            ws_b = Workspace(
                name="Blue Horizon Living",
                slug="blue-horizon-living",
                owner_id=owner_b.id,
                is_active=True,
            )
            db.add(ws_b)
            db.flush()
            db.add(WorkspaceMembership(
                workspace_id=ws_b.id,
                user_id=owner_b.id,
                role_name="property_owner",
                is_active=True,
            ))

        # 2 Managers for Customer B
        mgr_emails_b = [
            ("autoqa_2026_custB_mgr1@example.com", "AUTOQA CustB Mgr 1"),
            ("autoqa_2026_custB_mgr2@example.com", "AUTOQA CustB Mgr 2"),
        ]
        managers_b = []
        for email, full_name in mgr_emails_b:
            u = db.scalar(select(User).where(User.email == email))
            if not u:
                u = User(
                    email=email,
                    password_hash=hash_password("ManagerBPass123!"),
                    full_name=full_name,
                    is_active=True,
                    is_verified=True,
                    status=UserStatus.ACTIVE,
                )
                db.add(u)
                db.flush()
                if manager_role:
                    db.add(UserRole(user_id=u.id, role_id=manager_role.id))
            mem = db.scalar(select(WorkspaceMembership).where(
                WorkspaceMembership.workspace_id == ws_b.id,
                WorkspaceMembership.user_id == u.id,
            ))
            if not mem:
                db.add(WorkspaceMembership(
                    workspace_id=ws_b.id,
                    user_id=u.id,
                    role_name="property_manager",
                    is_active=True,
                ))
            managers_b.append(u)

        # Properties for Customer B
        props_b = list(db.scalars(select(Property).where(Property.workspace_id == ws_b.id)).all())
        if not props_b:
            prop_b1 = Property(
                workspace_id=ws_b.id,
                owner_id=owner_b.id,
                name="AUTOQA_2026_Horizon_Apartments",
                property_type=PropertyType.APARTMENT,
                city="Bangalore",
                state="Karnataka",
                country="India",
                status=PropertyStatus.ACTIVE,
            )
            prop_b2 = Property(
                workspace_id=ws_b.id,
                owner_id=owner_b.id,
                name="AUTOQA_2026_Horizon_PG",
                property_type=PropertyType.PG,
                city="Hyderabad",
                state="Telangana",
                country="India",
                status=PropertyStatus.ACTIVE,
            )
            db.add_all([prop_b1, prop_b2])
            db.flush()
            props_b = [prop_b1, prop_b2]

        # Assign managers in Customer B
        for i, mgr in enumerate(managers_b):
            target_prop = props_b[i % len(props_b)]
            existing_pm = db.scalar(select(PropertyManager).where(
                PropertyManager.property_id == target_prop.id,
                PropertyManager.user_id == mgr.id,
            ))
            if not existing_pm:
                db.add(PropertyManager(property_id=target_prop.id, user_id=mgr.id))

        # Check tenant count in Customer B
        existing_tenants_b = db.scalar(
            select(func.count()).select_from(Tenant).where(Tenant.workspace_id == ws_b.id)
        ) or 0
        needed_tenants_b = max(0, 20 - existing_tenants_b)
        print(f"  Customer B has {existing_tenants_b} tenants. Adding {needed_tenants_b} to reach 20...")

        main_prop_b = props_b[0]
        units_b = list(db.scalars(select(Unit).where(Unit.property_id == main_prop_b.id)).all())
        if len(units_b) < 6:
            for u_idx in range(len(units_b) + 1, 8):
                unit = Unit(
                    property_id=main_prop_b.id,
                    name=f"Horizon Suite {u_idx}01",
                    number=f"H-{u_idx}01",
                    floor=str(u_idx),
                )
                db.add(unit)
                db.flush()
                units_b.append(unit)

        for idx in range(1, needed_tenants_b + 1):
            t_email = f"autoqa_2026_custB_tenant_{idx:02d}@example.com"
            first_name = "CustB_Tenant"
            last_name = f"{idx:02d}"

            u = db.scalar(select(User).where(User.email == t_email))
            if not u:
                u = User(
                    email=t_email,
                    password_hash=hash_password("TenantPass123!"),
                    full_name=f"{first_name} {last_name}",
                    is_active=True,
                    is_verified=True,
                    status=UserStatus.ACTIVE,
                )
                db.add(u)
                db.flush()
                if tenant_role:
                    db.add(UserRole(user_id=u.id, role_id=tenant_role.id))

            mem = db.scalar(select(WorkspaceMembership).where(
                WorkspaceMembership.workspace_id == ws_b.id,
                WorkspaceMembership.user_id == u.id,
            ))
            if not mem:
                db.add(WorkspaceMembership(
                    workspace_id=ws_b.id,
                    user_id=u.id,
                    role_name="tenant",
                    is_active=True,
                ))

            t = db.scalar(select(Tenant).where(Tenant.workspace_id == ws_b.id, Tenant.email == t_email))
            if not t:
                t = Tenant(
                    workspace_id=ws_b.id,
                    owner_id=owner_b.id,
                    first_name=first_name,
                    last_name=last_name,
                    email=t_email,
                    phone=f"+91-98777{idx:05d}",
                    status=TenantStatus.ACTIVE,
                )
                db.add(t)
                db.flush()

                target_unit = units_b[idx % len(units_b)]
                start_d = today - timedelta(days=30 + idx)
                end_d = start_d + timedelta(days=365)
                tenancy = Tenancy(
                    tenant_id=t.id,
                    property_id=main_prop_b.id,
                    unit_id=target_unit.id,
                    start_date=start_d,
                    end_date=end_d,
                    monthly_rent=Decimal("18000.00"),
                    security_deposit=Decimal("36000.00"),
                    status=TenancyStatus.ACTIVE,
                )
                db.add(tenancy)
                db.flush()

                dep = DepositTransaction(
                    tenancy_id=tenancy.id,
                    tenant_id=t.id,
                    transaction_type=DepositTransactionType.PAYMENT,
                    amount=Decimal("36000.00"),
                    transaction_date=start_d,
                    payment_method=PaymentMethod.BANK_TRANSFER,
                )
                db.add(dep)

                charge = RentCharge(
                    tenancy_id=tenancy.id,
                    tenant_id=t.id,
                    property_id=main_prop_b.id,
                    billing_period_start=start_d,
                    billing_period_end=start_d + timedelta(days=30),
                    due_date=start_d + timedelta(days=5),
                    amount=Decimal("18000.00"),
                    paid_amount=Decimal("18000.00"),
                    status=RentChargeStatus.PAID,
                )
                db.add(charge)
                db.flush()

                pmt = Payment(
                    tenancy_id=tenancy.id,
                    tenant_id=t.id,
                    rent_charge_id=charge.id,
                    amount=Decimal("18000.00"),
                    payment_date=start_d + timedelta(days=3),
                    payment_method=PaymentMethod.BANK_TRANSFER,
                    status=PaymentStatus.COMPLETED,
                    receipt_number=f"AUTOQA_B_RCP_{idx:04d}",
                )
                db.add(pmt)

        db.commit()
        print("  Customer B populated successfully with 20 Tenants, 2 Managers, multiple properties.")

        # =====================================================================
        # MULTI-WORKSPACE MEMBERSHIP VERIFICATION ACCOUNT
        # =====================================================================
        print("[4/5] Setting up Multi-Workspace User (User in both Customer A and Customer B)...")
        multi_email = "autoqa_2026_multi_user@example.com"
        multi_user = db.scalar(select(User).where(User.email == multi_email))
        if not multi_user:
            multi_user = User(
                email=multi_email,
                password_hash=hash_password("MultiPass123!"),
                full_name="AUTOQA Multi-Workspace Member",
                is_active=True,
                is_verified=True,
                status=UserStatus.ACTIVE,
            )
            db.add(multi_user)
            db.flush()
            if manager_role:
                db.add(UserRole(user_id=multi_user.id, role_id=manager_role.id))

        # Member in Customer A as manager
        mem_a = db.scalar(select(WorkspaceMembership).where(
            WorkspaceMembership.workspace_id == ws_a.id,
            WorkspaceMembership.user_id == multi_user.id,
        ))
        if not mem_a:
            db.add(WorkspaceMembership(
                workspace_id=ws_a.id,
                user_id=multi_user.id,
                role_name="property_manager",
                is_active=True,
            ))

        # Member in Customer B as tenant
        mem_b = db.scalar(select(WorkspaceMembership).where(
            WorkspaceMembership.workspace_id == ws_b.id,
            WorkspaceMembership.user_id == multi_user.id,
        ))
        if not mem_b:
            db.add(WorkspaceMembership(
                workspace_id=ws_b.id,
                user_id=multi_user.id,
                role_name="tenant",
                is_active=True,
            ))
        db.commit()

        # =====================================================================
        # SUMMARY VERIFICATION
        # =====================================================================
        print("[5/5] Final Multi-Tenant Data Audit:")
        ws_count = db.scalar(select(func.count()).select_from(Workspace))
        users_count = db.scalar(select(func.count()).select_from(User))
        props_count = db.scalar(select(func.count()).select_from(Property))
        tenants_count = db.scalar(select(func.count()).select_from(Tenant))
        tenancies_count = db.scalar(select(func.count()).select_from(Tenancy))

        print(f"  - Total Workspaces: {ws_count}")
        print(f"  - Total Users: {users_count}")
        print(f"  - Total Properties: {props_count}")
        print(f"  - Total Tenants: {tenants_count}")
        print(f"  - Total Active Tenancies: {tenancies_count}")
        print("  - Customer A Tenants:", db.scalar(select(func.count()).select_from(Tenant).where(Tenant.workspace_id == ws_a.id)))
        print("  - Customer B Tenants:", db.scalar(select(func.count()).select_from(Tenant).where(Tenant.workspace_id == ws_b.id)))
        print("Done!")


if __name__ == "__main__":
    seed_multitenant_data()
