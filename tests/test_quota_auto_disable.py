"""Quota limit errors auto-disable the account for 7 days and auto-unban after expiry."""
import importlib.util
import os
from pathlib import Path
import sys
import tempfile
import time
import types
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
if "websocket" not in sys.modules:
    sys.modules["websocket"] = types.ModuleType("websocket")

with tempfile.TemporaryDirectory() as home:
    os.environ.update(MUSE2API_HOME=home, MUSE2API_PROFILE_ROOT=home,
                      MUSE2API_KEY="test-only")
    spec = importlib.util.spec_from_file_location("quota_ban_candidate", ROOT / "app.py")
    app = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = app
    spec.loader.exec_module(app)

    sample_msg = (
        "这次没能生成成片，也没有可播放的草稿：我已按你的 brief 直接发起生成，"
        "但近 7 天的视频生成额度已达上限，前两段都被系统拒绝"
    )
    assert app.is_quota_exceeded_text(sample_msg) is True
    assert app.quota_exceeded_reason(sample_msg, "video") == "近 7 天视频生成额度已达上限"
    assert app.is_quota_exceeded_text("账号额度不足") is True
    assert app.is_quota_exceeded_text("You have reached your weekly video limit") is True
    assert app.is_quota_exceeded_text("地区不可用") is False
    assert app.is_quota_exceeded_text("视频服务暂时过载 503") is False

    first = app.store.add_account({"hatch_sess": "one", "hatch_vml": "one",
                                   "hatch_native_auth_device": "one"}, "acc-one")
    second = app.store.add_account({"hatch_sess": "two", "hatch_vml": "two",
                                    "hatch_native_auth_device": "two"}, "acc-two")
    calls = []

    def fake_generate(cookies, prompt, **kwargs):
        calls.append(cookies["hatch_sess"])
        if cookies["hatch_sess"] == "one":
            raise app.MuseQuotaExceededError(
                f"模型未生成媒体，仅返回文本: {sample_msg}",
                reason=app.quota_exceeded_reason(sample_msg, "video"),
            )
        return {"filename": "ok.mp4", "size": 123, "kind": "video"}

    before = int(time.time())
    with patch.object(app, "_renew_and_persist", side_effect=lambda ident, **_: app.store.get_account(ident)), \
         patch.object(app.engine, "start"), patch.object(app.engine, "generate", side_effect=fake_generate), \
         patch.object(app.engine, "reset_thread"), patch.object(app.engine, "close_current_page"), \
         patch.object(app, "_sync_cookies"):
        res, winner = app._run_generation_locked(
            "video prompt", "video", 30, account_id=first["id"],
            deadline=app.time.monotonic() + 30)

    # Rotated from quota-exhausted acc-one to acc-two and succeeded
    assert calls == ["one", "two"], calls
    assert winner == second["id"], winner
    assert res["filename"] == "ok.mp4"

    # acc-one is disabled for ~7 days with ban reason exposed in list_accounts()
    listed = {a["id"]: a for a in app.store.list_accounts()}
    banned = listed[first["id"]]
    assert banned["enabled"] is False, banned
    assert banned["disabled_reason"] == "近 7 天视频生成额度已达上限", banned
    assert banned["disabled_until"] is not None
    assert before + 7 * 86400 - 5 <= banned["disabled_until"] <= int(time.time()) + 7 * 86400 + 5, banned

    # Before 7 days elapse, acc-one stays disabled
    assert app.store.release_expired_disabled_accounts(banned["disabled_until"] - 1) == []
    assert app.store.get_account(first["id"])["enabled"] is False

    # After 7 days elapse, acc-one is automatically re-enabled and ban metadata cleared
    released = app.store.release_expired_disabled_accounts(banned["disabled_until"] + 1)
    assert len(released) == 1 and released[0]["id"] == first["id"], released
    restored = app.store.get_account(first["id"])
    assert restored["enabled"] is True, restored
    assert restored["disabled_until"] is None, restored
    assert restored["disabled_reason"] == "", restored

    # Manual re-enable also clears ban metadata
    app.store.disable_account_temporarily(second["id"], 7 * 86400, "账号额度已达上限")
    app.store.update_account(second["id"], enabled=True)
    manual = app.store.get_account(second["id"])
    assert manual["enabled"] is True and manual["disabled_until"] is None and manual["disabled_reason"] == ""

print("PASS: quota limit auto-disables account for 7 days, rotates, and auto-unbans on expiry")
