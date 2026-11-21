"""Tests for RBAC enforcement via the require_roles dependency."""

from __future__ import annotations

from app.core.database import get_db
from app.core.dependencies import require_roles
from app.core.tokens import create_access_token
from app.main import app
from app.models import Role, RoleName, User
from fastapi import APIRouter, Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

_probe_router = APIRouter()


@_probe_router.get("/probe/admin")
def probe_admin(
    user: User = Depends(require_roles(RoleName.ADMIN.value)),
) -> dict:
    return {"ok": str(user.id)}


@_probe_router.get("/probe/owner-or-admin")
def probe_owner_or_admin(
    user: User = Depends(require_roles(RoleName.PROPERTY_OWNER.value, RoleName.ADMIN.value)),
) -> dict:
    return {"ok": str(user.id)}


class TestRequireRoles:
    def _make_probe_client(self) -> TestClient:
        """A client for an app with RBAC-gated routes on the test database."""
        from app.core.errors import register_exception_handlers

        probe = FastAPI()
        probe.dependency_overrides[get_db] = app.dependency_overrides[get_db]
        register_exception_handlers(probe)
        probe.include_router(_probe_router)
        return TestClient(probe)

    def test_admin_can_access_admin_route(self, db: Session, fresh_user: User) -> None:
        user = db.scalar(select(User).where(User.id == fresh_user.id))
        assert user is not None
        role = db.scalar(select(Role).where(Role.name == RoleName.ADMIN.value))
        assert role is not None
        user.roles.append(role)
        db.commit()

        token = create_access_token(str(user.id))
        with self._make_probe_client() as probe_client:
            response = probe_client.get(
                "/probe/admin",
                headers={"Authorization": f"Bearer {token}"},
            )
        assert response.status_code == 200
        assert response.json()["ok"] == str(user.id)

    def test_tenant_is_forbidden_from_admin_route(self, fresh_user: User) -> None:
        token = create_access_token(str(fresh_user.id))
        with self._make_probe_client() as probe_client:
            response = probe_client.get(
                "/probe/admin",
                headers={"Authorization": f"Bearer {token}"},
            )
        assert response.status_code == 403
        assert "Insufficient permissions" in response.json()["error"]["message"]

    def test_unauth_request_is_rejected(self) -> None:
        with self._make_probe_client() as probe_client:
            response = probe_client.get("/probe/admin")
        assert response.status_code == 401

    def test_owner_passes_owner_or_admin_route(self, db: Session, fresh_user: User) -> None:
        user = db.get(User, fresh_user.id)
        assert user is not None
        role = db.scalar(select(Role).where(Role.name == RoleName.PROPERTY_OWNER.value))
        assert role is not None
        user.roles.append(role)
        db.commit()

        token = create_access_token(str(user.id))
        with self._make_probe_client() as probe_client:
            response = probe_client.get(
                "/probe/owner-or-admin",
                headers={"Authorization": f"Bearer {token}"},
            )
        assert response.status_code == 200

    def test_roommate_is_forbidden_from_owner_route(self, fresh_user: User) -> None:
        token = create_access_token(str(fresh_user.id))
        with self._make_probe_client() as probe_client:
            response = probe_client.get(
                "/probe/owner-or-admin",
                headers={"Authorization": f"Bearer {token}"},
            )
        assert response.status_code == 403
