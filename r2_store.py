"""Optional direct-to-R2/S3 uploader for muse2api."""
from __future__ import annotations

import mimetypes
import os
import threading
import time
from datetime import datetime
from pathlib import Path

try:
    import boto3
    from botocore.config import Config
except ImportError:  # pragma: no cover
    boto3 = None
    Config = None


class _UploadProgress:
    def __init__(self, name: str, total: int) -> None:
        self.name = name
        self.total = max(1, total)
        self.seen = 0
        self.last_pct = -10
        self._lock = threading.Lock()

    def __call__(self, bytes_amount: int) -> None:
        with self._lock:
            self.seen += bytes_amount
            pct = min(100, int(self.seen * 100 / self.total))
            if pct >= self.last_pct + 10 or pct == 100:
                self.last_pct = pct
                print(
                    f"[R2] 上传进度: {self.name} {pct}% ({self.seen}/{self.total} bytes)",
                    flush=True,
                )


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
        date_prefix = datetime.now().strftime("%Y-%m-%d")
        key = f"{self.prefix}/{date_prefix}/{name}" if self.prefix else f"{date_prefix}/{name}"
        ctype, _ = mimetypes.guess_type(name)
        extra = {"ContentType": ctype} if ctype else {}
        t0 = time.perf_counter()
        size = local_path.stat().st_size
        print(
            f"[R2] 开始直传: {name} ({size / 1024 / 1024:.2f} MB) -> {self.bucket}/{key}",
            flush=True,
        )
        try:
            self._get_client().upload_file(
                str(local_path),
                self.bucket,
                key,
                ExtraArgs=extra or None,
                Callback=_UploadProgress(name, size),
            )
            elapsed = time.perf_counter() - t0
            url = f"{self.public_base}/{key}"
            print(f"[R2] 直传完成: {name} 耗时 {elapsed:.2f}s -> {url}", flush=True)
            if self.delete_local:
                try:
                    local_path.unlink(missing_ok=True)
                    print(f"[R2] 已清理本地临时文件: {name}", flush=True)
                except Exception:
                    pass
            return url
        except Exception as exc:
            elapsed = time.perf_counter() - t0
            print(f"[R2] 直传失败: {name} 耗时 {elapsed:.2f}s 错误: {exc}", flush=True)
            return None


r2_store = R2Store()
