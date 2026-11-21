"""Tests for password reset functionality."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.core.security import verify_password
from app.models import PasswordResetToken, User
from app.services import auth_service
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session


def test_forgot_password_registered_user(client: TestClient, db: Session, owner_user: User) -> None:
    resp = client.post("/api/v1/auth/forgot-password", json={"email": owner_user.email})
    assert resp.status_code == 200
    data = resp.json()
    assert "If an account with that email exists" in data["message"]
    assert data["dev_reset_token"] is not None
    assert "/#reset-password?token=" in data["dev_reset_url"]

    # Verify token is hashed in DB (not plaintext)
    token_rec = db.scalar(
        select(PasswordResetToken)
        .where(PasswordResetToken.user_id == owner_user.id)
        .order_by(PasswordResetToken.created_at.desc())
    )
    assert token_rec is not None
    assert token_rec.token_hash != data["dev_reset_token"]
    assert len(token_rec.token_hash) == 64  # SHA-256


def test_forgot_password_unknown_email_anti_enumeration(client: TestClient) -> None:
    unknown_email = "nonexistent_person_12345@example.com"
    resp = client.post("/api/v1/auth/forgot-password", json={"email": unknown_email})
    assert resp.status_code == 200
    data = resp.json()
    # Identical generic message prevents account enumeration
    assert "If an account with that email exists" in data["message"]
    assert data["dev_reset_token"] is None
    assert data["dev_reset_url"] is None


def test_validate_reset_token_success(client: TestClient, owner_user: User) -> None:
    req_resp = client.post("/api/v1/auth/forgot-password", json={"email": owner_user.email})
    token = req_resp.json()["dev_reset_token"]
    assert token is not None

    val_resp = client.get(f"/api/v1/auth/reset-password/validate?token={token}")
    assert val_resp.status_code == 200
    assert val_resp.json()["valid"] is True


def test_validate_reset_token_invalid_or_expired(
    client: TestClient, db: Session, owner_user: User
) -> None:
    # Invalid token
    resp = client.get("/api/v1/auth/reset-password/validate?token=bogus_token_12345")
    assert resp.status_code == 400
    assert "Invalid or unrecognized" in resp.json()["error"]["message"]

    # Expired token
    req_resp = client.post("/api/v1/auth/forgot-password", json={"email": owner_user.email})
    token = req_resp.json()["dev_reset_token"]

    token_rec = auth_service.validate_password_reset_token(db, token)
    token_rec.expires_at = datetime.now(UTC) - timedelta(minutes=5)
    db.commit()

    resp_exp = client.get(f"/api/v1/auth/reset-password/validate?token={token}")
    assert resp_exp.status_code == 400
    assert "expired" in resp_exp.json()["error"]["message"].lower()


def test_reset_password_workflow_and_login_verification(
    client: TestClient, db: Session, owner_user: User
) -> None:
    # 1. Request reset
    req_resp = client.post("/api/v1/auth/forgot-password", json={"email": owner_user.email})
    token = req_resp.json()["dev_reset_token"]

    # 2. Reject weak password
    weak_resp = client.post(
        "/api/v1/auth/reset-password",
        json={"token": token, "new_password": "weak"},
    )
    assert weak_resp.status_code == 422

    # 3. Successful reset with strong password
    new_pass = "NewOwnerPass2026!"
    reset_resp = client.post(
        "/api/v1/auth/reset-password",
        json={"token": token, "new_password": new_pass},
    )
    assert reset_resp.status_code == 200
    assert "Password has been reset successfully" in reset_resp.json()["message"]

    # 4. Token cannot be reused (single-use enforcement)
    reuse_resp = client.post(
        "/api/v1/auth/reset-password",
        json={"token": token, "new_password": "AnotherNewPass1!"},
    )
    assert reuse_resp.status_code == 400
    assert "already been used" in reuse_resp.json()["error"]["message"].lower()

    # 5. Old password rejected
    old_login = client.post(
        "/api/v1/auth/login",
        json={"email": owner_user.email, "password": "OwnerPass123!"},
    )
    assert old_login.status_code == 401

    # 6. New password accepted
    new_login = client.post(
        "/api/v1/auth/login",
        json={"email": owner_user.email, "password": new_pass},
    )
    assert new_login.status_code == 200
    assert "access_token" in new_login.json()

    # Verify password hash in db is valid with new pass
    db.refresh(owner_user)
    assert verify_password(new_pass, owner_user.password_hash)
