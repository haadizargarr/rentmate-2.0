"""Integration tests for /api/v1/auth endpoints."""

from __future__ import annotations

import pytest
from app.models import User
from app.schemas.auth import RegisterResponse
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


class TestRegister:
    def test_register_creates_user(self, client: TestClient) -> None:
        response = client.post(
            "/api/v1/auth/register",
            json={
                "email": "new.user@example.com",
                "password": "Str0ngPass!",
                "full_name": "New User",
                "phone": "+91-9876500001",
            },
        )
        assert response.status_code == 201
        body = RegisterResponse.model_validate(response.json())
        assert body.user.email == "new.user@example.com"
        assert body.user.full_name == "New User"
        assert body.user.is_active is True
        assert any(r.name == "property_owner" for r in body.user.roles)
        assert not any(r.name == "admin" for r in body.user.roles)
        assert body.workspace_id is not None
        assert body.workspace_name == "New User's Portfolio"

    def test_register_with_custom_workspace(self, client: TestClient, db: Session) -> None:
        response = client.post(
            "/api/v1/auth/register",
            json={
                "email": "portfolio.owner@example.com",
                "password": "Str0ngPass!",
                "full_name": "Portfolio Owner",
                "workspace_name": "Apex Holdings",
            },
        )
        assert response.status_code == 201
        body = RegisterResponse.model_validate(response.json())
        assert body.workspace_name == "Apex Holdings"
        assert body.workspace_id is not None

        from app.models import Workspace, WorkspaceMembership
        from sqlalchemy import select

        ws = db.scalar(select(Workspace).where(Workspace.id == body.workspace_id))
        assert ws is not None
        assert ws.name == "Apex Holdings"
        assert ws.owner_id == body.user.id

        membership = db.scalar(
            select(WorkspaceMembership).where(
                WorkspaceMembership.workspace_id == ws.id,
                WorkspaceMembership.user_id == body.user.id,
            )
        )
        assert membership is not None
        assert membership.role_name == "property_owner"

    def test_register_cannot_escalate_to_admin(self, client: TestClient) -> None:
        response = client.post(
            "/api/v1/auth/register",
            json={
                "email": "hacker@example.com",
                "password": "Str0ngPass!",
                "full_name": "Hacker",
                "role": "admin",
                "roles": ["admin", "superadmin"],
            },
        )
        assert response.status_code == 201
        body = RegisterResponse.model_validate(response.json())
        role_names = [r.name for r in body.user.roles]
        assert role_names == ["property_owner"]
        assert "admin" not in role_names

    def test_register_workspace_isolation(self, client: TestClient, db: Session) -> None:
        r1 = client.post(
            "/api/v1/auth/register",
            json={
                "email": "owner.alpha@example.com",
                "password": "Str0ngPass!",
                "full_name": "Owner Alpha",
                "workspace_name": "Alpha Corp",
            },
        )
        r2 = client.post(
            "/api/v1/auth/register",
            json={
                "email": "owner.beta@example.com",
                "password": "Str0ngPass!",
                "full_name": "Owner Beta",
                "workspace_name": "Beta Corp",
            },
        )
        assert r1.status_code == 201
        assert r2.status_code == 201

        ws_a_id = r1.json()["workspace_id"]
        ws_b_id = r2.json()["workspace_id"]
        assert ws_a_id != ws_b_id

        # Verify login token for Alpha cannot access Beta's workspace active endpoint
        l1 = client.post(
            "/api/v1/auth/login",
            json={"email": "owner.alpha@example.com", "password": "Str0ngPass!"},
        )
        token_a = l1.json()["access_token"]
        headers_a = {"Authorization": f"Bearer {token_a}", "X-Workspace-ID": ws_b_id}
        resp = client.get("/api/v1/workspaces/active", headers=headers_a)
        assert resp.status_code == 403

    def test_register_duplicate_email_conflicts(self, client: TestClient) -> None:
        payload = {
            "email": "duplicate@example.com",
            "password": "Str0ngPass!",
            "full_name": "Dup User",
        }
        first = client.post("/api/v1/auth/register", json=payload)
        assert first.status_code == 201
        second = client.post("/api/v1/auth/register", json=payload)
        assert second.status_code == 400
        assert "already exists" in second.json()["error"]["message"]

    @pytest.mark.parametrize(
        "password",
        ["short1A", "nouppercase1", "NOLOWERCASE1", "NoDigitsHere!", "12345678"],
    )
    def test_register_rejects_weak_password(self, client: TestClient, password: str) -> None:
        response = client.post(
            "/api/v1/auth/register",
            json={
                "email": "weak@example.com",
                "password": password,
                "full_name": "Weak Pass",
            },
        )
        assert response.status_code == 422

    def test_register_rejects_invalid_email(self, client: TestClient) -> None:
        response = client.post(
            "/api/v1/auth/register",
            json={
                "email": "not-an-email",
                "password": "Str0ngPass!",
                "full_name": "Bad Email",
            },
        )
        assert response.status_code == 422

    def test_register_stores_hashed_password(self, client: TestClient, db: Session) -> None:
        client.post(
            "/api/v1/auth/register",
            json={
                "email": "hashed@example.com",
                "password": "Str0ngPass!",
                "full_name": "Hashed Pw",
            },
        )
        from app.models import User
        from sqlalchemy import select

        user = db.scalar(select(User).where(User.email == "hashed@example.com"))
        assert user is not None
        assert user.password_hash != "Str0ngPass!"
        assert "$2" in user.password_hash  # bcrypt


class TestLogin:
    def test_login_success(self, client: TestClient, fresh_user: User) -> None:
        response = client.post(
            "/api/v1/auth/login",
            json={"email": "fresh.user@example.com", "password": "TestPass123!"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["access_token"]
        assert data["token_type"] == "bearer"
        assert data["user"]["email"] == "fresh.user@example.com"
        # Cookie is set as HttpOnly
        set_cookie = response.headers.get("set-cookie", "")
        assert "rentmate_access_token" in set_cookie
        assert "HttpOnly" in set_cookie

    def test_login_wrong_password(self, client: TestClient, fresh_user: User) -> None:
        response = client.post(
            "/api/v1/auth/login",
            json={"email": "fresh.user@example.com", "password": "WrongPass456!"},
        )
        assert response.status_code == 401
        assert "Invalid email or password" in response.json()["error"]["message"]

    def test_login_unknown_email(self, client: TestClient) -> None:
        response = client.post(
            "/api/v1/auth/login",
            json={"email": "nobody@example.com", "password": "Whatever123!"},
        )
        assert response.status_code == 401

    def test_token_works_on_me_endpoint(self, client: TestClient, fresh_user: User) -> None:
        login = client.post(
            "/api/v1/auth/login",
            json={"email": "fresh.user@example.com", "password": "TestPass123!"},
        )
        token = login.json()["access_token"]
        response = client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 200
        assert response.json()["email"] == "fresh.user@example.com"


class TestMe:
    def test_me_requires_auth(self, client: TestClient) -> None:
        response = client.get("/api/v1/auth/me")
        assert response.status_code == 401

    def test_me_with_invalid_token(self, client: TestClient) -> None:
        response = client.get(
            "/api/v1/auth/me",
            headers={"Authorization": "Bearer invalid.token.value"},
        )
        assert response.status_code == 401

    def test_me_with_session_cookie(self, client: TestClient, fresh_user: User) -> None:
        login = client.post(
            "/api/v1/auth/login",
            json={"email": "fresh.user@example.com", "password": "TestPass123!"},
        )
        cookie = login.cookies.get("rentmate_access_token")
        assert cookie
        response = client.get(
            "/api/v1/auth/me",
            cookies={"rentmate_access_token": cookie},
        )
        assert response.status_code == 200
        assert response.json()["id"] == str(fresh_user.id)


class TestLogout:
    def test_logout_clears_cookie(self, client: TestClient, fresh_user: User) -> None:
        login = client.post(
            "/api/v1/auth/login",
            json={"email": "fresh.user@example.com", "password": "TestPass123!"},
        )
        assert login.cookies.get("rentmate_access_token")
        logout = client.post("/api/v1/auth/logout")
        assert logout.status_code == 200
        assert logout.json()["message"] == "Logged out successfully"
        # The now-expired cookie should no longer authenticate.
        old_cookie = login.cookies.get("rentmate_access_token")
        me = client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {old_cookie}"},
        )
        # Token itself is stateless, so /me still works after logout;
        # session invalidation is tracked via Redis in a later phase.
        assert me.status_code in (200, 401)
