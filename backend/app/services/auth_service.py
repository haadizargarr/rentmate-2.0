"""Authentication service: registration, login and role seeding."""

from __future__ import annotations

import hashlib
import logging
import secrets
import uuid
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password, verify_password
from app.core.tokens import create_access_token
from app.models import PasswordResetToken, Role, RoleName, User, Workspace, WorkspaceMembership
from app.schemas.auth import UserCreate, UserLogin

logger = logging.getLogger("rentmate.auth")
DEFAULT_REGISTER_ROLE = RoleName.PROPERTY_OWNER
GENERIC_FORGOT_PASSWORD_MSG = (
    "If an account with that email exists, password reset instructions have been sent."
)


class AuthError(HTTPException):
    """Base auth exception mapped to a client-facing 4xx response."""


class CredentialsError(AuthError):
    def __init__(self, message: str = "Invalid email or password") -> None:
        super().__init__(status_code=status.HTTP_401_UNAUTHORIZED, detail=message)


class RegistrationError(AuthError):
    def __init__(self, message: str) -> None:
        super().__init__(status_code=status.HTTP_400_BAD_REQUEST, detail=message)


def ensure_default_roles(db: Session) -> None:
    """Idempotently seed default roles and the central permission catalogue."""
    from app.services.rbac_service import seed_permissions_and_roles

    seed_permissions_and_roles(db)


def get_roles_for_user(db: Session, user: User) -> Sequence[Role]:
    return user.roles


def register_user(db: Session, data: UserCreate) -> tuple[User, Workspace]:
    """Create a new Property Owner account and their primary workspace.

    Public self-registration is strictly for Property Owners.
    Managers, tenants, and roommates enter via authorized invitations.
    The creation of user, role assignment, workspace, and ownership membership
    is fully transactional.
    """
    email_clean = data.email.strip().lower()
    existing = db.scalar(select(User).where(func.lower(User.email) == email_clean))
    if existing is not None:
        raise RegistrationError("An account with this email already exists.")

    owner_role = db.scalar(select(Role).where(Role.name == DEFAULT_REGISTER_ROLE.value))
    if owner_role is None:
        raise RegistrationError("Property owner role not configured. Run startup seeding.")

    from app.services.workspace_service import _slugify

    try:
        user = User(
            email=email_clean,
            password_hash=hash_password(data.password),
            full_name=data.full_name.strip(),
            phone=data.phone,
            is_active=True,
            is_verified=True,
            status="ACTIVE",
        )
        user.roles.append(owner_role)
        db.add(user)
        db.flush()

        ws_name = (data.workspace_name or f"{user.full_name}'s Portfolio").strip()
        if not ws_name:
            ws_name = f"{user.full_name}'s Portfolio"

        base_slug = _slugify(ws_name) or "portfolio"
        slug = f"{base_slug}-{user.id.hex[:6]}"
        counter = 1
        while db.scalar(select(Workspace).where(Workspace.slug == slug)):
            slug = f"{base_slug}-{user.id.hex[:4]}-{counter}"
            counter += 1

        workspace = Workspace(
            name=ws_name,
            slug=slug,
            owner_id=user.id,
            is_active=True,
        )
        db.add(workspace)
        db.flush()

        membership = WorkspaceMembership(
            workspace_id=workspace.id,
            user_id=user.id,
            role_name="property_owner",
            is_active=True,
        )
        db.add(membership)

        db.commit()
    except Exception:
        db.rollback()
        raise registration_db_error() from None

    db.refresh(user)
    db.refresh(workspace)
    return user, workspace


def authenticate_user(db: Session, data: UserLogin) -> User:
    """Validate credentials and return the user, or raise 401."""
    email_clean = data.email.strip().lower()
    user = db.scalar(select(User).where(func.lower(User.email) == email_clean))
    if user is None or not verify_password(data.password, user.password_hash):
        raise CredentialsError()

    if not user.is_active:
        raise AuthError(status.HTTP_403_FORBIDDEN, "Account is inactive")

    return user


def issue_token(user: User) -> str:
    """Create a signed access token for a user."""
    return create_access_token(str(user.id))


def get_user_by_id(db: Session, user_id: uuid.UUID) -> User | None:
    return db.get(User, user_id)


def registration_db_error() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        detail="Could not create account. Please try again.",
    )


def request_password_reset(db: Session, email: str) -> dict[str, str | None]:
    """Request a password reset link.

    Generates a cryptographically secure, single-use, time-limited token.
    Stores only the SHA-256 hash of the token.
    Always returns a generic message to prevent account enumeration.
    """
    email_clean = email.strip().lower()
    user = db.scalar(select(User).where(func.lower(User.email) == email_clean))

    if user is None or not user.is_active:
        logger.info("Password reset requested for non-existent or inactive email: %s", email_clean)
        return {
            "message": GENERIC_FORGOT_PASSWORD_MSG,
            "dev_reset_token": None,
            "dev_reset_url": None,
        }

    now = datetime.now(UTC)

    # Invalidate any previously issued active tokens for this user
    prior_tokens = db.scalars(
        select(PasswordResetToken).where(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.used_at.is_(None),
        )
    ).all()
    for prior in prior_tokens:
        prior.used_at = now

    # Generate cryptographically secure random token (43 URL-safe characters)
    raw_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
    expires_at = now + timedelta(minutes=15)

    reset_record = PasswordResetToken(
        user_id=user.id,
        token_hash=token_hash,
        expires_at=expires_at,
    )
    db.add(reset_record)
    db.commit()

    dev_token: str | None = None
    dev_url: str | None = None

    # Safe development- and test-mode delivery
    if settings.APP_ENV in ("development", "testing"):
        dev_token = raw_token
        dev_url = f"/#reset-password?token={raw_token}"
        logger.info(
            "Password reset generated for %s (expires in 15m). Dev URL: %s",
            email_clean,
            dev_url,
        )

    return {
        "message": GENERIC_FORGOT_PASSWORD_MSG,
        "dev_reset_token": dev_token,
        "dev_reset_url": dev_url,
    }


def validate_password_reset_token(db: Session, raw_token: str) -> PasswordResetToken:
    """Validate a password reset token and return the record.

    Checks:
    - Token exists
    - Token has not been used (single-use)
    - Token has not expired (short expiry)
    """
    clean_token = raw_token.strip()
    if not clean_token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password reset token is required.",
        )

    token_hash = hashlib.sha256(clean_token.encode("utf-8")).hexdigest()
    token_record = db.scalar(
        select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash)
    )

    if token_record is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or unrecognized password reset token.",
        )

    if token_record.used_at is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This password reset token has already been used.",
        )

    now = datetime.now(UTC)
    expires_at = token_record.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    if expires_at < now:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This password reset token has expired. Please request a new one.",
        )

    return token_record


def reset_password(db: Session, raw_token: str, new_password: str) -> None:
    """Reset the user's password using a valid, unused token.

    Invalidates the token immediately after use and rejects reuse.
    """
    token_record = validate_password_reset_token(db, raw_token)

    user = db.get(User, token_record.user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User account associated with this token is invalid or inactive.",
        )

    now = datetime.now(UTC)
    user.password_hash = hash_password(new_password)
    token_record.used_at = now

    # Invalidate any other outstanding tokens for this user
    other_tokens = db.scalars(
        select(PasswordResetToken).where(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.id != token_record.id,
            PasswordResetToken.used_at.is_(None),
        )
    ).all()
    for other in other_tokens:
        other.used_at = now

    db.commit()
    logger.info("Password successfully reset for user %s", user.email)

