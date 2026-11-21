"""Seed isolated test accounts for local manual acceptance testing.

Usage:
    PYTHONPATH=backend venv/bin/python scripts/seed_local_test_accounts.py

This script creates or updates local test accounts for manual acceptance testing:
1. Owner / Admin:       owner@example.com   / OwnerPass123!
2. Property Manager:    manager@example.com / ManagerPass123!
3. Tenant 1 (Primary):  tenant1@example.com / TenantPass123!
4. Tenant 2 (Roommate): tenant2@example.com / TenantPass123!

Strictly operates on the configured local database. Never connects to staging or production.
"""

from __future__ import annotations

import sys

from app.core.config import settings
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models import Role, RoleName, User
from app.services.auth_service import ensure_default_roles
from sqlalchemy import select

TEST_ACCOUNTS = [
    {
        "email": "owner@example.com",
        "password": "OwnerPass123!",
        "full_name": "Alice Owner",
        "phone": "+91-9876500001",
        "roles": [RoleName.PROPERTY_OWNER, RoleName.ADMIN],
        "description": "Owner & Platform Administrator (Full property & analytics access)",
    },
    {
        "email": "manager@example.com",
        "password": "ManagerPass123!",
        "full_name": "Mark Manager",
        "phone": "+91-9876500002",
        "roles": [RoleName.PROPERTY_MANAGER],
        "description": "Property Manager (Operational management & maintenance)",
    },
    {
        "email": "tenant1@example.com",
        "password": "TenantPass123!",
        "full_name": "Bob Tenant",
        "phone": "+91-9876500003",
        "roles": [RoleName.TENANT],
        "description": "Primary Tenant (Lease holder, primary household member)",
    },
    {
        "email": "tenant2@example.com",
        "password": "TenantPass123!",
        "full_name": "Charlie Roommate",
        "phone": "+91-9876500004",
        "roles": [RoleName.TENANT, RoleName.ROOMMATE],
        "description": "Roommate Candidate (Consenting roommate & shared expense member)",
    },
]


def seed_test_accounts() -> None:
    db_target = (
        settings.DATABASE_URL.split("@")[-1]
        if "@" in settings.DATABASE_URL
        else settings.DATABASE_URL
    )
    print(f"Connecting to database: {db_target}")
    db = SessionLocal()
    try:
        # 1. Ensure all default roles are present
        ensure_default_roles(db)
        print("✓ Verified default roles (admin, owner, manager, tenant, roommate).")

        # 2. Seed or update each test account
        for acc in TEST_ACCOUNTS:
            user = db.scalar(select(User).where(User.email == acc["email"]))
            if user is None:
                user = User(
                    email=acc["email"],
                    password_hash=hash_password(acc["password"]),
                    full_name=acc["full_name"],
                    phone=acc["phone"],
                    is_verified=True,
                )
                db.add(user)
                action = "Created"
            else:
                user.password_hash = hash_password(acc["password"])
                user.full_name = acc["full_name"]
                user.phone = acc["phone"]
                user.is_verified = True
                action = "Updated"

            # Assign roles
            user.roles.clear()
            for role_name in acc["roles"]:
                role_obj = db.scalar(select(Role).where(Role.name == role_name.value))
                if role_obj and role_obj not in user.roles:
                    user.roles.append(role_obj)

            db.commit()
            db.refresh(user)
            role_names = [r.name for r in user.roles]
            print(
                f"✓ {action} test account: {acc['email']} "
                f"[{', '.join(role_names)}] -> Password: {acc['password']}"
            )

        print("\nAll local manual acceptance test accounts are ready!")
    except Exception as exc:
        db.rollback()
        print(f"✗ Failed to seed test accounts: {exc}", file=sys.stderr)
        sys.exit(1)
    finally:
        db.close()


if __name__ == "__main__":
    seed_test_accounts()
