import asyncio
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

_TMP = tempfile.TemporaryDirectory(prefix="muse2api-key-validation-")
os.environ.setdefault("MUSE2API_HOME", _TMP.name)
os.environ.setdefault("MUSE2API_PROFILE_ROOT", _TMP.name)
os.environ.setdefault("MUSE2API_KEY", "m2a_9b4e2f7a1c8d3065e9b4a1f7c2d83065")
os.environ.setdefault("MUSE2API_AUTO_UPDATE", "0")

from config import validate_api_key  # noqa: E402


class ApiKeyValidationTests(unittest.TestCase):
    def test_rejects_empty_and_whitespace(self):
        for bad in ("", "   ", None, "m2a_abc def 1234567890"):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    validate_api_key(bad)

    def test_rejects_placeholders_and_weak_keys(self):
        for bad in (
            "m2a_your_secret_admin_key_here",
            "your_secret_admin_key_here",
            "changeme",
            "m2a_changeme_1234567890abcdef",
            "admin",
            "password",
            "123456",
            "test-only",
        ):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    validate_api_key(bad)

    def test_rejects_short_or_low_entropy_or_sequential_keys(self):
        for bad in (
            "short_key_123",
            "m2a_1234567890abcde",  # 15 chars after prefix
            "aaaaaaaaaaaaaaaaaaaa",
            "m2a_abababababababababab",
            "m2a_112233112233112233",
            "0123456789abcdef",
            "abcdefghijklmnop",
            "m2a_9876543210987654",
        ):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    validate_api_key(bad)

    def test_accepts_strong_keys(self):
        for good in (
            "m2a_7f3c9a1e5b2d8406f1a9c3e7b5d28406",
            "sk-K9pQ2mX7vL4nR8wT1zY6bF3hJ",
            "9f8e7d6c5b4a39281726354453627180",
        ):
            with self.subTest(good=good):
                self.assertEqual(validate_api_key(good), good)

    def test_startup_blocks_on_empty_or_weak_key(self):
        import app

        for bad in ("", "123456", "m2a_your_secret_admin_key_here"):
            with self.subTest(bad=bad):
                with patch.object(app.CFG, "api_key", bad):
                    with self.assertRaises(RuntimeError):
                        asyncio.run(app._startup())

    def test_auth_rejects_when_key_empty(self):
        import app
        from fastapi import HTTPException

        with patch.object(app.CFG, "api_key", ""):
            with self.assertRaises(HTTPException) as ctx:
                app.auth(authorization="Bearer anything", x_api_key=None)
            self.assertEqual(ctx.exception.status_code, 503)


if __name__ == "__main__":
    unittest.main()
