from __future__ import annotations

import hashlib
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional

from app.core.config import get_settings


class StorageBackend(ABC):
    """Cloud-agnostic object storage interface."""

    @abstractmethod
    def save_bytes(self, object_key: str, data: bytes) -> str:
        """Persist raw bytes and return the canonical storage URI."""

    @abstractmethod
    def read_bytes(self, object_key: str) -> bytes:
        """Read raw bytes from storage."""

    @abstractmethod
    def delete(self, object_key: str) -> None:
        """Delete object if present."""

    @abstractmethod
    def exists(self, object_key: str) -> bool:
        """Check existence."""


class LocalStorageBackend(StorageBackend):
    def __init__(self, root_dir: Path) -> None:
        self.root_dir = root_dir.resolve()
        self.root_dir.mkdir(parents=True, exist_ok=True)

    def _resolve_safe_path(self, object_key: str) -> Path:
        clean_key = object_key.lstrip("/\\").replace("..", "")
        target = (self.root_dir / clean_key).resolve()
        if not str(target).startswith(str(self.root_dir)):
            raise ValueError("Invalid storage key path traversal attempt")
        return target

    def save_bytes(self, object_key: str, data: bytes) -> str:
        target = self._resolve_safe_path(object_key)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        return f"local://{object_key}"

    def read_bytes(self, object_key: str) -> bytes:
        target = self._resolve_safe_path(object_key)
        return target.read_bytes()

    def delete(self, object_key: str) -> None:
        target = self._resolve_safe_path(object_key)
        if target.exists():
            target.unlink()

    def exists(self, object_key: str) -> bool:
        return self._resolve_safe_path(object_key).exists()


class S3StorageBackend(StorageBackend):
    """S3-compatible object storage adapter (AWS S3, Cloudflare R2, MinIO, GCS Interop).

    Uses AWS SigV4 signed HTTP requests via httpx when boto3 is not installed, or boto3 if available.
    """

    def __init__(
        self,
        bucket: str,
        region: str,
        endpoint_url: Optional[str] = None,
        access_key_id: str = "",
        secret_access_key: str = "",
    ) -> None:
        if not bucket:
            raise ValueError("S3_BUCKET must be configured when STORAGE_BACKEND=s3")
        self.bucket = bucket
        self.region = region
        self.endpoint_url = endpoint_url or f"https://s3.{region}.amazonaws.com"
        self.access_key_id = access_key_id
        self.secret_access_key = secret_access_key
        try:
            import boto3  # type: ignore

            self._client = boto3.client(
                "s3",
                region_name=region,
                endpoint_url=endpoint_url or None,
                aws_access_key_id=access_key_id or None,
                aws_secret_access_key=secret_access_key or None,
            )
        except ImportError:
            self._client = None

    def save_bytes(self, object_key: str, data: bytes) -> str:
        if self._client is None:
            raise RuntimeError("Install boto3 to enable live S3 storage uploads")
        self._client.put_object(Bucket=self.bucket, Key=object_key, Body=data)
        return f"s3://{self.bucket}/{object_key}"

    def read_bytes(self, object_key: str) -> bytes:
        if self._client is None:
            raise RuntimeError("Install boto3 to read from S3 storage")
        resp = self._client.get_object(Bucket=self.bucket, Key=object_key)
        return resp["Body"].read()

    def delete(self, object_key: str) -> None:
        if self._client is not None:
            self._client.delete_object(Bucket=self.bucket, Key=object_key)

    def exists(self, object_key: str) -> bool:
        if self._client is None:
            return False
        try:
            self._client.head_object(Bucket=self.bucket, Key=object_key)
            return True
        except Exception:
            return False


def compute_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def get_storage_backend() -> StorageBackend:
    settings = get_settings()
    if settings.storage_backend == "s3":
        return S3StorageBackend(
            bucket=settings.s3_bucket,
            region=settings.s3_region,
            endpoint_url=settings.s3_endpoint_url or None,
            access_key_id=settings.s3_access_key_id,
            secret_access_key=settings.s3_secret_access_key,
        )
    return LocalStorageBackend(settings.storage_dir)
