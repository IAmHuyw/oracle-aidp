"""MinIO S3 object storage client with automatic local filesystem fallback."""

from __future__ import annotations

import io
from typing import Tuple

from minio import Minio

from app.settings import get_settings


class KBMStorage:
    def __init__(self) -> None:
        self._client: Minio | None = None
        self._minio_ok: bool = False
        self._settings = get_settings()
        self._settings.local_fallback_dir.mkdir(parents=True, exist_ok=True)
        self._init_minio()

    def _init_minio(self) -> None:
        s = self._settings
        try:
            client = Minio(
                s.minio_endpoint,
                access_key=s.minio_access_key,
                secret_key=s.minio_secret_key,
                secure=s.minio_secure,
            )
            if not client.bucket_exists(s.minio_bucket):
                client.make_bucket(s.minio_bucket)
            self._client = client
            self._minio_ok = True
        except Exception:
            self._client = None
            self._minio_ok = False

    @property
    def is_minio_ready(self) -> bool:
        if not self._minio_ok:
            self._init_minio()
        return self._minio_ok

    @property
    def backend_name(self) -> str:
        s = self._settings
        return f"MinIO ({s.minio_endpoint}/{s.minio_bucket})" if self._minio_ok else "Local Fallback"

    def upload_bytes(self, object_key: str, data: bytes, content_type: str = "application/octet-stream") -> str:
        s = self._settings
        if not self._minio_ok:
            self._init_minio()
        if self._minio_ok and self._client is not None:
            try:
                self._client.put_object(
                    s.minio_bucket,
                    object_key,
                    io.BytesIO(data),
                    length=len(data),
                    content_type=content_type,
                )
                return f"minio://{s.minio_bucket}/{object_key}"
            except Exception:
                self._minio_ok = False
        local_path = s.local_fallback_dir / object_key
        local_path.parent.mkdir(parents=True, exist_ok=True)
        local_path.write_bytes(data)
        return f"local://{object_key}"

    def download_bytes(self, object_key: str) -> Tuple[bytes, str]:
        s = self._settings
        clean_key = object_key
        if clean_key.startswith(f"minio://{s.minio_bucket}/"):
            clean_key = clean_key[len(f"minio://{s.minio_bucket}/") :]
        elif clean_key.startswith("local://"):
            clean_key = clean_key[len("local://") :]

        if not self._minio_ok:
            self._init_minio()
        if self._minio_ok and self._client is not None:
            try:
                resp = self._client.get_object(s.minio_bucket, clean_key)
                try:
                    return resp.read(), "minio"
                finally:
                    resp.close()
                    resp.release_conn()
            except Exception:
                pass
        local_path = s.local_fallback_dir / clean_key
        if local_path.exists():
            return local_path.read_bytes(), "local"
        raise FileNotFoundError(f"Object not found in MinIO or local fallback: {clean_key}")

    def delete_object(self, object_key: str) -> None:
        s = self._settings
        clean_key = object_key
        if clean_key.startswith(f"minio://{s.minio_bucket}/"):
            clean_key = clean_key[len(f"minio://{s.minio_bucket}/") :]
        elif clean_key.startswith("local://"):
            clean_key = clean_key[len("local://") :]

        if self._minio_ok and self._client is not None:
            try:
                self._client.remove_object(s.minio_bucket, clean_key)
            except Exception:
                pass
        local_path = s.local_fallback_dir / clean_key
        if local_path.exists():
            local_path.unlink(missing_ok=True)


_storage_singleton: KBMStorage | None = None


def get_storage() -> KBMStorage:
    global _storage_singleton
    if _storage_singleton is None:
        _storage_singleton = KBMStorage()
    return _storage_singleton
