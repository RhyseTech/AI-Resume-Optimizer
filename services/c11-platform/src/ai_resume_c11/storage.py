"""
Storage boundary: local-disk (dev) and S3 (prod) adapters.

Select via STORAGE_BACKEND env variable:
    local  — writes to STORAGE_LOCAL_PATH directory (default)
    s3     — writes to STORAGE_S3_BUCKET via boto3
    azure  — writes to STORAGE_AZURE_CONTAINER via azure-storage-blob

Magic-byte validation is always applied regardless of backend.
"""
from __future__ import annotations

import os
from pathlib import Path

from .config import settings


# ---------------------------------------------------------------------------
# Magic-byte check
# ---------------------------------------------------------------------------

_MAGIC = {
    b"%PDF": "application/pdf",
    b"PK\x03\x04": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


def magic_byte_check(content: bytes) -> str:
    """
    Return the detected MIME type based on file magic bytes.
    Raises ValueError if the file doesn't match a supported type.
    """
    for magic, mime in _MAGIC.items():
        if content[: len(magic)] == magic:
            return mime
    raise ValueError(
        "file content does not match a supported type (PDF or DOCX); "
        "upload rejected"
    )


# ---------------------------------------------------------------------------
# Upload validation
# ---------------------------------------------------------------------------

def validate_upload(filename: str, content_type: str, size_bytes: int) -> None:
    if size_bytes > settings.max_upload_bytes:
        raise ValueError("uploaded file exceeds the 5 MB limit")
    if content_type not in settings.allowed_upload_types:
        raise ValueError("only PDF and DOCX uploads are supported")
    if Path(filename).suffix.lower() not in {".pdf", ".docx"}:
        raise ValueError("file extension does not match an allowed upload type")


# ---------------------------------------------------------------------------
# Adapters
# ---------------------------------------------------------------------------

class LocalDiskAdapter:
    """Dev-mode storage: writes raw bytes to a local directory."""

    def __init__(self, base_path: str = settings.storage_local_path) -> None:
        self._base = Path(base_path)
        self._base.mkdir(parents=True, exist_ok=True)

    def put(self, key: str, content: bytes, content_type: str) -> str:
        """Write content and return the storage key."""
        validate_upload(key, content_type, len(content))
        magic_byte_check(content)
        dest = self._base / key
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(content)
        return str(dest)

    def get(self, key: str) -> bytes:
        return (self._base / key).read_bytes()

    def delete(self, key: str) -> None:
        p = self._base / key
        if p.exists():
            p.unlink()


class S3Adapter:
    """Production storage: AWS S3 (server-side encryption enabled)."""

    def __init__(self, bucket: str = settings.storage_s3_bucket) -> None:
        import boto3  # type: ignore[import]
        self._bucket = bucket
        self._s3 = boto3.client("s3")

    def put(self, key: str, content: bytes, content_type: str) -> str:
        validate_upload(key, content_type, len(content))
        magic_byte_check(content)
        self._s3.put_object(
            Bucket=self._bucket,
            Key=key,
            Body=content,
            ContentType=content_type,
            ServerSideEncryption="AES256",
        )
        return f"s3://{self._bucket}/{key}"

    def get(self, key: str) -> bytes:
        obj = self._s3.get_object(Bucket=self._bucket, Key=key)
        return obj["Body"].read()

    def delete(self, key: str) -> None:
        self._s3.delete_object(Bucket=self._bucket, Key=key)


class ObjectStorage:
    """
    Public facade that delegates to the configured backend.

    Switch via STORAGE_BACKEND environment variable.
    """

    def __init__(self) -> None:
        backend = settings.storage_backend.lower()
        if backend == "s3":
            self._adapter = S3Adapter()
        elif backend == "azure":
            raise NotImplementedError(
                "Azure Blob adapter is not yet implemented. "
                "Set STORAGE_BACKEND=local or STORAGE_BACKEND=s3."
            )
        else:
            self._adapter = LocalDiskAdapter()

    def put(self, key: str, content: bytes, content_type: str) -> str:
        return self._adapter.put(key, content, content_type)

    def get(self, key: str) -> bytes:
        return self._adapter.get(key)

    def delete(self, key: str) -> None:
        return self._adapter.delete(key)


# Module-level singleton
object_storage = ObjectStorage()
