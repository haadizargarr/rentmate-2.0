"""Domain errors carrying machine-readable error codes.

Rendered by the global exception handlers as::

    { "error": { "code": "<CODE>", "message": "..." } }
"""

from __future__ import annotations

from fastapi import HTTPException, status


class DomainError(HTTPException):
    """A business-rule violation with a stable error ``code``.

    ``detail`` is the human-readable message shown to users.
    """

    code = "DOMAIN_ERROR"

    def __init__(
        self,
        message: str,
        error_code: str | None = None,
        status_code: int = status.HTTP_400_BAD_REQUEST,
    ) -> None:
        super().__init__(status_code=status_code, detail=message)
        if error_code:
            self.code = error_code


class NotFoundError(DomainError):
    def __init__(self, message: str = "Resource not found") -> None:
        super().__init__(
            message,
            error_code="NOT_FOUND",
            status_code=status.HTTP_404_NOT_FOUND,
        )


class ConflictError(DomainError):
    def __init__(self, message: str) -> None:
        super().__init__(
            message,
            error_code="CONFLICT",
            status_code=status.HTTP_409_CONFLICT,
        )



class ForbiddenError(DomainError):
    def __init__(self, message: str) -> None:
        super().__init__(
            message,
            error_code="FORBIDDEN",
            status_code=status.HTTP_403_FORBIDDEN,
        )


class ValidationError(DomainError):
    def __init__(self, message: str) -> None:
        super().__init__(
            message,
            error_code="VALIDATION_ERROR",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

