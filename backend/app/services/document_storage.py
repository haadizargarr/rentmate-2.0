"""Secure document file-storage abstraction.

Provides local filesystem storage with path-traversal prevention, unpredictable
storage keys, MIME & signature inspection, streaming chunk limits, and cleanup.
Designed for easy future S3/R2 pluggability without changing authorization logic.
"""

from __future__ import annotations

import os
import re
import uuid
from pathlib import Path
from typing import BinaryIO

from app.core.config import settings
from app.services.errors import DomainError

# Allowed extensions and standard MIME types
ALLOWED_EXTENSIONS: set[str] = {".pdf", ".png", ".jpg", ".jpeg", ".txt"}

ALLOWED_MIME_TYPES: set[str] = {
    "application/pdf",
    "image/png",
    "image/jpeg",
    "text/plain",
}

DISALLOWED_EXTENSIONS: set[str] = {
    ".exe",
    ".sh",
    ".bat",
    ".cmd",
    ".html",
    ".htm",
    ".js",
    ".svg",
    ".php",
    ".py",
    ".rb",
    ".pl",
    ".jar",
    ".vbs",
    ".ps1",
    ".msi",
}

# Magic bytes signatures for content validation
SIGNATURES: dict[str, bytes] = {
    ".pdf": b"%PDF-",
    ".png": b"\x89PNG\r\n\x1a\n",
    ".jpg": b"\xff\xd8\xff",
    ".jpeg": b"\xff\xd8\xff",
}




class StorageError(DomainError):
    """Base error for document storage operations."""

    def __init__(self, message: str) -> None:
        super().__init__(
            message,
            error_code="STORAGE_ERROR",
            status_code=500,
        )


class FileValidationError(DomainError):
    """File format, size, or extension validation error."""

    def __init__(self, message: str) -> None:
        super().__init__(
            message,
            error_code="FILE_VALIDATION_ERROR",
            status_code=400,
        )


def sanitize_filename(filename: str) -> str:
    """Sanitize original client filename for safe storage and display."""
    base = os.path.basename(filename)
    # Remove null bytes and control chars
    base = re.sub(r"[\x00-\x1f\x7f-\x9f]", "", base)
    # Strip dangerous path traversal characters
    base = base.replace("..", "").replace("/", "").replace("\\", "").strip()
    if not base:
        base = "document"
    return base[:255]


def validate_file_metadata(
    filename: str,
    mime_type: str | None = None,
    declared_size: int | None = None,
) -> tuple[str, str, str]:
    """Validate filename extension and MIME type against the allowlist."""
    clean_name = sanitize_filename(filename)
    ext = Path(clean_name).suffix.lower()

    if not ext:
        msg = "File must have a valid extension."
        raise FileValidationError(msg)

    if ext in DISALLOWED_EXTENSIONS:
        msg = f"Files with extension '{ext}' are not permitted."
        raise FileValidationError(msg)

    if ext not in ALLOWED_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_EXTENSIONS))
        msg = f"Unsupported file extension '{ext}'. Allowed: {allowed}."
        raise FileValidationError(msg)

    ext_to_mime = {
        ".pdf": "application/pdf",
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".txt": "text/plain",
    }
    expected_mime = ext_to_mime[ext]

    if mime_type:
        clean_mime = mime_type.strip().lower()
        if clean_mime not in ALLOWED_MIME_TYPES:
            msg = f"Unsupported MIME type '{mime_type}'."
            raise FileValidationError(msg)

        # Extension to MIME consistency
        if ext == ".pdf" and clean_mime != "application/pdf":
            msg = "File extension (.pdf) does not match MIME type."
            raise FileValidationError(msg)
        if ext == ".png" and clean_mime != "image/png":
            msg = "File extension (.png) does not match MIME type."
            raise FileValidationError(msg)
        if ext in {".jpg", ".jpeg"} and clean_mime != "image/jpeg":
            msg = "File extension (.jpg/.jpeg) does not match MIME type."
            raise FileValidationError(msg)
        if ext == ".txt" and clean_mime != "text/plain":
            msg = "File extension (.txt) does not match MIME type."
            raise FileValidationError(msg)
        resolved_mime = clean_mime
    else:
        resolved_mime = expected_mime

    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if declared_size is not None and declared_size > max_bytes:
        msg = f"File size exceeds maximum allowed limit of {settings.MAX_UPLOAD_SIZE_MB} MiB."
        raise FileValidationError(msg)

    return clean_name, ext, resolved_mime


def inspect_file_header(header: bytes, ext: str) -> None:
    """Verify magic bytes signature matches the file extension."""
    if not header:
        msg = "File is empty."
        raise FileValidationError(msg)

    if ext in SIGNATURES:
        expected = SIGNATURES[ext]
        if not header.startswith(expected):
            msg = f"File content does not match the expected {ext} signature."
            raise FileValidationError(msg)
    elif ext == ".txt":
        # Ensure plain text without null bytes
        if b"\x00" in header:
            msg = "Binary null bytes detected in plain text file."
            raise FileValidationError(msg)


class LocalStorageService:
    """Manages secure file persistence on the local filesystem."""

    def __init__(self, base_path: str | None = None) -> None:
        self.base_path = Path(base_path or settings.STORAGE_PATH).resolve()
        self.base_path.mkdir(parents=True, exist_ok=True)

    def generate_storage_key(self, ext: str) -> str:
        """Generate an unpredictable random storage key with a sanitized extension."""
        clean_ext = ext.lower().strip()
        if not clean_ext.startswith("."):
            clean_ext = f".{clean_ext}"
        random_name = uuid.uuid4().hex
        return f"{random_name}{clean_ext}"

    def get_absolute_path(self, storage_key: str) -> Path:
        """Resolve storage key to local filesystem path with path-traversal protection."""
        if not storage_key or ".." in storage_key or "/" in storage_key or "\\" in storage_key:
            msg = "Invalid storage key."
            raise StorageError(msg)

        path = (self.base_path / storage_key).resolve()
        if not path.is_relative_to(self.base_path):
            msg = "Path traversal detected."
            raise StorageError(msg)
        return path

    def save_bytes(
        self,
        data: bytes,
        storage_key: str,
        ext: str,
    ) -> int:
        """Save in-memory bytes with header validation and size enforcement."""
        max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
        if len(data) == 0:
            msg = "Uploaded file cannot be empty."
            raise FileValidationError(msg)
        if len(data) > max_bytes:
            msg = f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MiB."
            raise FileValidationError(msg)

        inspect_file_header(data[:32], ext)

        target_path = self.get_absolute_path(storage_key)
        try:
            target_path.write_bytes(data)
            return len(data)
        except Exception as e:
            if target_path.exists():
                target_path.unlink(missing_ok=True)
            msg = f"Failed to write file to storage: {e}"
            raise StorageError(msg) from e

    def save_stream(
        self,
        stream: BinaryIO,
        storage_key: str,
        ext: str,
    ) -> int:
        """Save a binary stream chunk-by-chunk to avoid unbounded memory consumption."""
        max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
        target_path = self.get_absolute_path(storage_key)

        total_bytes = 0
        first_chunk = True

        try:
            with target_path.open("wb") as f:
                while True:
                    chunk = stream.read(64 * 1024)
                    if not chunk:
                        break

                    if first_chunk:
                        inspect_file_header(chunk[:32], ext)
                        first_chunk = False

                    total_bytes += len(chunk)
                    if total_bytes > max_bytes:
                        limit_mb = settings.MAX_UPLOAD_SIZE_MB
                        msg = f"File exceeds maximum allowed size of {limit_mb} MiB."
                        raise FileValidationError(msg)

                    f.write(chunk)

            if total_bytes == 0:
                target_path.unlink(missing_ok=True)
                msg = "Uploaded file cannot be empty."
                raise FileValidationError(msg)

            return total_bytes
        except Exception:
            if target_path.exists():
                target_path.unlink(missing_ok=True)
            raise

    def save_file(
        self,
        file_bytes_or_stream: bytes | BinaryIO,
        original_filename: str,
        client_content_type: str | None = None,
    ) -> tuple[str, str, str, str, int]:
        """Validate metadata, generate unique key, inspect headers, and persist file."""
        clean_name, ext, mime_type = validate_file_metadata(original_filename, client_content_type)
        storage_key = self.generate_storage_key(ext)

        if isinstance(file_bytes_or_stream, bytes):
            total_size = self.save_bytes(file_bytes_or_stream, storage_key, ext)
        else:
            total_size = self.save_stream(file_bytes_or_stream, storage_key, ext)

        return storage_key, clean_name, ext, mime_type, total_size

    def open_file(self, storage_key: str) -> BinaryIO:
        """Open a stored file for reading."""
        path = self.get_absolute_path(storage_key)
        if not path.is_file():
            msg = f"File not found in storage: {storage_key}"
            raise StorageError(msg)
        return path.open("rb")

    def delete_file(self, storage_key: str) -> bool:
        """Safely delete file from storage if present."""
        try:
            path = self.get_absolute_path(storage_key)
            if path.is_file():
                path.unlink()
                return True
            return False
        except Exception:
            return False

    def exists(self, storage_key: str) -> bool:
        """Check whether a storage key exists on the filesystem."""
        try:
            return self.get_absolute_path(storage_key).is_file()
        except StorageError:
            return False

    def get_file_size(self, storage_key: str) -> int:
        """Return the size in bytes of a stored file."""
        path = self.get_absolute_path(storage_key)
        if not path.is_file():
            msg = f"File not found in storage: {storage_key}"
            raise StorageError(msg)
        return path.stat().st_size


# Singleton storage instance
storage = LocalStorageService()
storage_service = storage
