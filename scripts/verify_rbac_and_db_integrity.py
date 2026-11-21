"""Independent read-only PostgreSQL verification of rentmate_dev after RBAC & final QA."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from sqlalchemy import text

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.core.database import SessionLocal  # noqa: E402


def main() -> None:
    with SessionLocal() as db:
        alembic_ver = db.execute(text("SELECT version_num FROM alembic_version")).scalar()
        tables = db.execute(
            text(
                "SELECT table_name FROM information_schema.tables "
                "WHERE table_schema = 'public' AND table_type = 'BASE TABLE' "
                "ORDER BY table_name"
            )
        ).scalars().all()
        counts = {}
        for tbl in tables:
            counts[tbl] = db.execute(text(f'SELECT COUNT(*) FROM "{tbl}"')).scalar()

        historical_abc = db.execute(
            text("SELECT id, name, status FROM properties WHERE name = 'abc'")
        ).mappings().all()

        seeded_users = db.execute(
            text(
                "SELECT email, is_active FROM users WHERE email IN "
                "('owner@example.com', 'manager@example.com', 'tenant1@example.com', 'tenant2@example.com') "
                "ORDER BY email"
            )
        ).mappings().all()

        roles_summary = db.execute(
            text(
                "SELECT r.name, r.display_name, r.category, r.is_system, r.is_protected, r.is_active, "
                "COUNT(DISTINCT rp.permission_id) AS perm_count, "
                "COUNT(DISTINCT ur.user_id) AS user_count "
                "FROM roles r "
                "LEFT JOIN role_permissions rp ON rp.role_id = r.id "
                "LEFT JOIN user_roles ur ON ur.role_id = r.id "
                "GROUP BY r.id ORDER BY r.is_system DESC, r.name ASC"
            )
        ).mappings().all()

        audit_actions = db.execute(
            text(
                "SELECT action, COUNT(*) AS cnt FROM rbac_audit_logs "
                "GROUP BY action ORDER BY cnt DESC"
            )
        ).mappings().all()

        modules_count = db.execute(
            text("SELECT COUNT(DISTINCT module) FROM permissions")
        ).scalar()

        output = {
            "alembic_version": alembic_ver,
            "permission_modules_count": modules_count,
            "table_counts": counts,
            "historical_abc_property": [dict(r) for r in historical_abc],
            "seeded_accounts": [dict(r) for r in seeded_users],
            "roles_summary": [dict(r) for r in roles_summary],
            "audit_actions_breakdown": [dict(r) for r in audit_actions],
        }
        print(json.dumps(output, indent=2, default=str))


if __name__ == "__main__":
    main()
