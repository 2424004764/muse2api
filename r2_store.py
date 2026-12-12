"""Optional direct-to-R2/S3 uploader for muse2api."""
from __future__ import annotations

import logging
import mimetypes
import os
import time
from pathlib import Path

log = logging.getLogger("muse2api.r2")

try:
    import boto3
    from botocore.config import Config
except ImportError:  # pragma: no cover
    boto3 = None
    Config = None


class R2Store:
    def __init__(self) -> None:
        self.endpoint = os.environ.get("R2_ENDPOINT", "").strip().rstrip("/")
        self.access_key = os.environ.get("R2_ACCESS_KEY_ID", "").strip()
        self.secret_key = os.environ.get("R2_SECRET_ACCESS_KEY", "").strip()
        self.bucket = os.environ.get("R2_BUCKET", "").strip()
        self.public_base = os.environ.get("R2_PUBLIC_BASE", "").strip().rstrip("/")
        self.prefix = os.environ.get("R2_PREFIX", "media").strip().strip("/") or "media"
        self.delete_local = os.environ.get("R2_DELETE_LOCAL", "1").strip().lower() not in ("0", "false", "no")
        self._client = None

    @property
    def enabled(self) -> bool:
        return bool(
            boto3 is not None
            and self.endpoint
            and self.access_key
            and self.secret_key
            and self.bucket
            and self.public_base
        )

    def _get_client(self):
        if self._client is None:
            self._client = boto3.client(
                "s3",
                endpoint_url=self.endpoint,
                aws_access_key_id=self.access_key,
                aws_secret_access_key=self.secret_key,
                region_name="auto",
                config=Config(signature_version="s3v4", retries={"max_attempts": 3}),
            )
        return self._client

    def upload_media(self, local_path: Path, name: str) -> str | None:
        if not self.enabled or not local_path.is_file():
            return None
        key = f"{self.prefix}/{name}" if self.prefix else name
        ctype, _ = mimetypes.guess_type(name)
        extra = {"ContentType": ctype} if ctype else {}
        t0 = time.perf_counter()
        size = local_path.stat().st_size
        try:
            self._get_client().upload_file(str(local_path), self.bucket, key, ExtraArgs=extra or None)
            elapsed = time.perf_counter() - t0
            log.info("R2 direct upload ok: %s (%d bytes) in %.2fs", name, size, elapsed)
            if self.delete_local:
                try:
                    local_path.unlink(missing_ok=True)
                except Exception:
                    pass
            return f"{self.public_base}/{key}"
        except Exception as exc:
            elapsed = time.perf_counter() - t0
            log.warning("R2 direct upload failed for %s after %.2fs: %s", name, elapsed, exc)
            return None


r2_store = R2Store()
