"""Token management using signed URLs (itsdangerous).

Tokens are HMAC-signed with the app secret key. They contain only a user id and
an expiry timestamp — never passwords or sensitive data.
"""

from __future__ import annotations

import time
from datetime import timedelta
from typing import Any

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from app.core.config import settings

_serializer = URLSafeTimedSerializer(
    secret_key=settings.SECRET_KEY,
    salt="rentmate-access-token",
)


def create_access_token(
    user_id: str,
    expires_delta: timedelta | None = None,
) -> str:
    """Create a signed, time-limited access token for a user id.

    The expiry is embedded in the payload as a Unix timestamp (``exp``) so the
    token is self-describing and verifiable without a server-side store.
    """
    expires_delta = expires_delta or timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "type": "access",
        "exp": int(time.time() + expires_delta.total_seconds()),
    }
    return _serializer.dumps(payload, salt="rentmate-access-token")


def decode_access_token(token: str) -> dict[str, Any] | None:
    """Decode and verify a token.

    Returns the payload dict on success, or ``None`` if the token is invalid,
    expired, tampered or malformed.
    """
    try:
        payload = _serializer.loads(
            token,
            salt="rentmate-access-token",
            max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        )
    except (BadSignature, SignatureExpired, TypeError, ValueError):
        return None

    if payload.get("type") != "access":
        return None

    # Explicit embedded expiry check (defence in depth alongside max_age).
    exp = payload.get("exp")
    if isinstance(exp, (int, float)) and time.time() > float(exp):
        return None

    payload_dict = dict(payload)
    return payload_dict
