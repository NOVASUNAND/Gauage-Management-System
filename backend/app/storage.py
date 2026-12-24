from __future__ import annotations
import os
import sys
import socket
from typing import Optional
from minio import Minio
from fastapi import HTTPException


def get_persistent_storage_dir() -> str:
    """Return a persistent local directory for storing reports when MinIO is offline or local mode is enabled."""
    env_dir = (os.getenv("REPORT_STORAGE_DIR") or "").strip()
    if env_dir:
        return os.path.abspath(env_dir)
    if getattr(sys, "frozen", False):
        base_dir = os.path.dirname(sys.executable)
    else:
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    storage_dir = os.path.join(base_dir, "storage")
    try:
        os.makedirs(storage_dir, exist_ok=True)
        return storage_dir
    except Exception:
        local_appdata = os.getenv("LOCALAPPDATA") or os.path.expanduser("~")
        fallback_dir = os.path.join(local_appdata, "Guage management software", "storage")
        os.makedirs(fallback_dir, exist_ok=True)
        return fallback_dir


def is_minio_available() -> bool:
    """Fast TCP socket check to see if MinIO server is reachable before attempting urllib3 retries."""
    mode = (os.getenv("REPORT_STORAGE") or os.getenv("STORAGE_MODE") or "").strip().lower()
    if mode == "local":
        return False
    endpoint = os.getenv("MINIO_ENDPOINT", "127.0.0.1:9000").replace("http://", "").replace("https://", "").strip()
    host = endpoint.split("/")[0]
    port = 9000
    if ":" in host:
        parts = host.rsplit(":", 1)
        host = parts[0]
        try:
            port = int(parts[1])
        except Exception:
            port = 9000
    try:
        with socket.create_connection((host, port), timeout=0.4):
            return True
    except Exception:
        return False


class MinioStorage:
    """Wrapper around MinIO with automatic local filesystem fallback when MinIO is not running.

    - Bucket defaults to 'reports' (override with MINIO_BUCKET)
    - Automatically falls back to persistent local disk storage if MinIO server is unreachable
    - Object keys are kept as simple filenames like 'IDFN.ext' or relative paths
    """

    def __init__(self) -> None:
        endpoint = os.getenv("MINIO_ENDPOINT", "127.0.0.1:9000").replace("http://", "").replace("https://", "")
        access_key = os.getenv("MINIO_ACCESS_KEY", "minioadmin")
        secret_key = os.getenv("MINIO_SECRET_KEY", "minioadmin")
        secure = (os.getenv("MINIO_SECURE", "false").lower() == "true")
        self.bucket = os.getenv("MINIO_BUCKET", "reports")
        self.use_minio = is_minio_available()
        self.local_root = os.path.join(get_persistent_storage_dir(), self.bucket)
        try:
            os.makedirs(self.local_root, exist_ok=True)
        except Exception:
            pass
        self.client = Minio(endpoint, access_key=access_key, secret_key=secret_key, secure=secure) if self.use_minio else None

    def _use_local(self) -> bool:
        """Return True when MinIO is unavailable or local storage fallback is active."""
        return not bool(self.use_minio and self.client)

    def _local_path(self, key: str) -> str:
        clean_key = key.replace("\\", "/").lstrip("/")
        if clean_key.startswith("local/"):
            clean_key = clean_key[len("local/"):]
        if clean_key.startswith(f"{self.bucket}/"):
            clean_key = clean_key[len(f"{self.bucket}/"):]
        return os.path.join(self.local_root, *clean_key.split("/"))

    def ensure_bucket(self) -> None:
        if not self.use_minio or not self.client:
            os.makedirs(self.local_root, exist_ok=True)
            return
        try:
            if not self.client.bucket_exists(self.bucket):
                self.client.make_bucket(self.bucket)
        except Exception:
            self.use_minio = False
            os.makedirs(self.local_root, exist_ok=True)

    def put_report(self, idfn: str, data: bytes, content_type: Optional[str] = None) -> str:
        if not idfn:
            raise HTTPException(status_code=400, detail="Missing IDFN for report upload")
        self.ensure_bucket()
        key = idfn
        if self.use_minio and self.client:
            try:
                import io as _io
                stream = _io.BytesIO(data)
                self.client.put_object(
                    self.bucket,
                    key,
                    data=stream,
                    length=len(data),
                    content_type=content_type or "application/octet-stream",
                )
                return key
            except Exception:
                self.use_minio = False

        # Fallback: save to local filesystem
        try:
            fpath = self._local_path(key)
            os.makedirs(os.path.dirname(fpath), exist_ok=True)
            with open(fpath, "wb") as f:
                f.write(data)
            return key
        except Exception as e:
            raise HTTPException(status_code=502, detail=f"Failed to store report in storage: {str(e)}")

    def stat(self, key: str):
        if self.use_minio and self.client and not key.startswith("local/"):
            try:
                return self.client.stat_object(self.bucket, key)
            except Exception:
                pass
        fpath = self._local_path(key)
        if os.path.isfile(fpath):
            st = os.stat(fpath)
            return type("LocalStat", (), {"size": st.st_size, "length": st.st_size})()
        raise HTTPException(status_code=404, detail=f"Report file not found: {key}")

    def get_bytes(self, key: str) -> bytes:
        if self.use_minio and self.client and not key.startswith("local/"):
            try:
                obj = self.client.get_object(self.bucket, key)
                try:
                    return obj.read()
                finally:
                    try:
                        obj.close()
                    except Exception:
                        pass
            except Exception:
                pass
        fpath = self._local_path(key)
        if os.path.isfile(fpath):
            try:
                with open(fpath, "rb") as f:
                    return f.read()
            except Exception as e:
                raise HTTPException(status_code=502, detail=f"Failed to read local report: {str(e)}")
        raise HTTPException(status_code=404, detail=f"Report file not found: {key}")

    def remove(self, key: str) -> None:
        if self.use_minio and self.client and not key.startswith("local/"):
            try:
                self.client.remove_object(self.bucket, key)
            except Exception:
                pass
        fpath = self._local_path(key)
        if os.path.isfile(fpath):
            try:
                os.remove(fpath)
            except Exception:
                pass
