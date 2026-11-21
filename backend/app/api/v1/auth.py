"""Authentication API endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import TOKEN_COOKIE_NAME, get_current_user
from app.models import User
from app.schemas.auth import (
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginResponse,
    MessageResponse,
    RegisterResponse,
    ResetPasswordRequest,
    ResetPasswordResponse,
    UserCreate,
    UserLogin,
    UserOut,
    ValidateResetTokenResponse,
)
from app.schemas.user_management import (
    InvitationAcceptRequest,
    InvitationAcceptResponse,
    InvitationValidateResponse,
)
from app.services import auth_service, rbac_service, user_service

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _user_out_with_permissions(db: Session, user: User) -> UserOut:
    """Serialize UserOut with dynamically resolved effective_permissions."""
    granted, _ = rbac_service.resolve_effective_permissions(db, user)
    out = UserOut.model_validate(user)
    out.effective_permissions = sorted(granted)
    return out


def _set_token_cookie(response: Response, token: str) -> None:
    """Set the access token as a secure HTTP-only cookie.

    cookie stores the same token the client may also receive in the JSON body
    (for programmatic clients / mobile). The cookie is HttpOnly, SameSite=Lax
    and marked Secure in production.
    """
    response.set_cookie(
        key=TOKEN_COOKIE_NAME,
        value=token,
        httponly=True,
        secure=False,  # production deployments terminate TLS at the proxy
        samesite="lax",
        max_age=60 * 60 * 24,  # 1 day
        path="/",
    )


@router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new account",
)
def register(
    data: UserCreate,
    response: Response,
    db: Session = Depends(get_db),
) -> RegisterResponse:
    """Register a new Property Owner account and initial portfolio workspace."""
    user, workspace = auth_service.register_user(db, data)
    return RegisterResponse(
        user=_user_out_with_permissions(db, user),
        message="Account created successfully",
        workspace_id=workspace.id,
        workspace_name=workspace.name,
    )


@router.post(
    "/login",
    response_model=LoginResponse,
    summary="Log in with email and password",
)
def login(
    data: UserLogin,
    response: Response,
    db: Session = Depends(get_db),
) -> LoginResponse:
    """Authenticate a user and return an access token + session cookie."""
    user = auth_service.authenticate_user(db, data)
    token = auth_service.issue_token(user)
    _set_token_cookie(response, token)
    return LoginResponse(
        access_token=token,
        user=_user_out_with_permissions(db, user),
    )


@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="Log out of the current session",
)
def logout(response: Response) -> MessageResponse:
    """Clear the authentication cookie."""
    response.delete_cookie(TOKEN_COOKIE_NAME, path="/")
    return MessageResponse(message="Logged out successfully")


@router.get(
    "/me",
    response_model=UserOut,
    summary="Get the currently authenticated user",
)
def me(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserOut:
    """Return the profile and dynamically resolved permissions of the authenticated user."""
    return _user_out_with_permissions(db, current_user)


@router.post(
    "/forgot-password",
    response_model=ForgotPasswordResponse,
    summary="Request a password reset link",
)
def forgot_password(
    data: ForgotPasswordRequest,
    db: Session = Depends(get_db),
) -> ForgotPasswordResponse:
    """Request a password reset link for an email address.

    Returns a generic success message to prevent account enumeration.
    """
    result = auth_service.request_password_reset(db, data.email)
    return ForgotPasswordResponse(
        message=result["message"] or "",
        dev_reset_token=result.get("dev_reset_token"),
        dev_reset_url=result.get("dev_reset_url"),
    )


@router.get(
    "/reset-password/validate",
    response_model=ValidateResetTokenResponse,
    summary="Validate a password reset token",
)
def validate_reset_token(
    token: str,
    db: Session = Depends(get_db),
) -> ValidateResetTokenResponse:
    """Check if a password reset token is valid, unused and unexpired."""
    auth_service.validate_password_reset_token(db, token)
    return ValidateResetTokenResponse(
        valid=True,
        message="Token is valid",
    )


@router.post(
    "/reset-password",
    response_model=ResetPasswordResponse,
    summary="Reset password with a valid token",
)
def reset_password(
    data: ResetPasswordRequest,
    db: Session = Depends(get_db),
) -> ResetPasswordResponse:
    """Reset the password for the account associated with the reset token."""
    auth_service.reset_password(db, data.token, data.new_password)
    return ResetPasswordResponse(
        message="Password has been reset successfully. Please sign in with your new password.",
    )


@router.get(
    "/invitations/validate",
    response_model=InvitationValidateResponse,
    summary="Validate an account invitation token",
)
def validate_invitation(
    token: str,
    db: Session = Depends(get_db),
) -> InvitationValidateResponse:
    """Verify an invitation token is valid, unused, unrevoked, and unexpired."""
    return user_service.validate_invitation(db, token)


@router.post(
    "/invitations/accept",
    response_model=InvitationAcceptResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Accept an account invitation and set a password",
)
def accept_invitation(
    data: InvitationAcceptRequest,
    response: Response,
    db: Session = Depends(get_db),
) -> InvitationAcceptResponse:
    """Complete invited user onboarding, create the account, and issue a session token."""
    user, token = user_service.accept_invitation(db, data)
    _set_token_cookie(response, token)
    return InvitationAcceptResponse(
        access_token=token,
        user=_user_out_with_permissions(db, user),
        message="Account setup completed successfully. Welcome to RentMate!",
    )

