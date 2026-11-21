"""FastAPI dependencies for authentication and RBAC.

Authorization is enforced on the backend; the frontend only selects which UI
to render. All protected endpoints depend on these.

The access token is accepted from either the ``Authorization: Bearer`` header
(API/mobile clients) or the HTTP-only ``rentmate_access_token`` cookie (browser
sessions). Passwords and tokens are never logged.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable

from fastapi import Cookie, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.tokens import decode_access_token
from app.models import User
from app.models.workspace import Workspace

TOKEN_COOKIE_NAME = "rentmate_access_token"

_bearer_scheme = HTTPBearer(auto_error=False)


def _resolve_token(
    credentials: HTTPAuthorizationCredentials | None,
    cookie_token: str | None,
) -> str | None:
    """Return the bearer token if present, else the session cookie token."""
    if credentials is not None:
        return credentials.credentials
    if cookie_token:
        return cookie_token
    return None


def _extract_user_id(
    credentials: HTTPAuthorizationCredentials | None, cookie_token: str | None
) -> uuid.UUID | None:
    token = _resolve_token(credentials, cookie_token)
    if token is None:
        return None
    payload = decode_access_token(token)
    if payload is None or "sub" not in payload:
        return None
    try:
        return uuid.UUID(payload["sub"])
    except (ValueError, TypeError):
        return None


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    cookie_token: str | None = Cookie(default=None, alias=TOKEN_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> User:
    """Resolve and return the authenticated User.

    Raises 401 for missing/invalid tokens and 403 for inactive users.
    """
    user_id = _extract_user_id(credentials, cookie_token)
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is inactive",
        )

    return user


def require_roles(*roles: str) -> Callable[..., User]:
    """Build a dependency requiring the current user to hold one of ``roles``.

    Usage::

        @router.get("/admin/users", dependencies=[Depends(require_roles("admin"))])
        def list_users(user: User = Depends(get_current_user)): ...
    """

    def role_dependency(
        current_user: User = Depends(get_current_user),
    ) -> User:
        if not current_user.has_any_role(list(roles)):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )
        return current_user

    return role_dependency


def require_permission(*permission_codes: str) -> Callable[..., User]:
    """Dynamically enforce that the current user holds at least one of ``permission_codes``.

    Evaluates effective permissions live from active roles + per-user overrides on every
    request so role permission edits and overrides take immediate effect.
    """

    def permission_dependency(
        current_user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> User:
        from app.services.rbac_service import user_has_any_permission

        if not user_has_any_permission(db, current_user, list(permission_codes)):
            needed = ", ".join(permission_codes)
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission denied. Required permission: {needed}",
            )
        return current_user

    return permission_dependency


def get_workspace_context(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> tuple[Workspace, str, bool]:
    """Resolve active workspace, effective role in workspace, and support session flag."""
    from app.services.errors import DomainError
    from app.services.workspace_service import resolve_workspace

    header_ws = request.headers.get("X-Workspace-ID") or request.query_params.get("workspace_id")
    try:
        ws, role, is_support = resolve_workspace(db, current_user, header_ws)
        if is_support and request.method.upper() in ("POST", "PUT", "PATCH", "DELETE"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    "Support session is in read-only mode. Modifying customer workspace data "
                    "during a support session is strictly forbidden."
                ),
            )
        return ws, role, is_support
    except DomainError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc


def get_current_workspace(
    context: tuple[Workspace, str, bool] = Depends(get_workspace_context),
) -> Workspace:
    """Return the active Workspace object."""
    return context[0]


def require_workspace_role(*roles: str) -> Callable[..., tuple[Workspace, str]]:
    """Enforce that the current user holds one of ``roles`` within the active workspace."""

    def workspace_role_dependency(
        context: tuple[Workspace, str, bool] = Depends(get_workspace_context),
    ) -> tuple[Workspace, str]:
        ws, role, is_support = context
        if is_support:
            return ws, role
        if role not in roles and "admin" not in roles:
            allowed = ", ".join(roles)
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Action requires one of workspace roles: {allowed}. Current role: {role}",
            )
        return ws, role

    return workspace_role_dependency
