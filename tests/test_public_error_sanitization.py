"""User-facing endpoints must hide raw model refusal text while admin keeps full details."""
import asyncio
import importlib.util
import os
from pathlib import Path
import sys
import tempfile
import types
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
if "websocket" not in sys.modules:
    sys.modules["websocket"] = types.ModuleType("websocket")

with tempfile.TemporaryDirectory() as home:
    os.environ.update(MUSE2API_HOME=home, MUSE2API_PROFILE_ROOT=home,
                      MUSE2API_KEY="test-only")
    spec = importlib.util.spec_from_file_location("public_err_candidate", ROOT / "app.py")
    app = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = app
    spec.loader.exec_module(app)

    raw_refusal = (
        "模型未生成媒体，仅返回文本: 这次没能生成成片，也没有可播放的草稿："
        "近 7 天的视频生成额度已达上限"
    )

    # 1. Video async task: user sees generic error, admin sees full raw error
    vtask = app.store.create_task("video", "test video prompt")
    app.store.update_task(vtask["id"], status="failed", error=raw_refusal, last_error=raw_refusal)
    public_video = app.get_video(vtask["id"], None)
    assert public_video["error"] == app.PUBLIC_GENERATION_ERROR, public_video
    assert public_video["last_error"] == app.PUBLIC_GENERATION_ERROR, public_video
    assert "额度已达上限" not in str(public_video), public_video

    admin_list = app.admin_tasks(limit=20, _=None)["tasks"]
    admin_video = next(t for t in admin_list if t["id"] == vtask["id"])
    assert admin_video["error"] == raw_refusal, admin_video
    assert admin_video["last_error"] == raw_refusal, admin_video

    # 2. Image async task: user sees generic error, admin sees full raw error
    itask = app.store.create_task("image", "test image prompt")
    app.store.update_task(itask["id"], status="failed", error=raw_refusal, last_error=raw_refusal)
    public_image = app.get_image_task(itask["id"], None)
    assert public_image["error"] == app.PUBLIC_GENERATION_ERROR, public_image
    assert public_image["last_error"] == app.PUBLIC_GENERATION_ERROR, public_image

    admin_image = next(t for t in app.admin_tasks(limit=20, _=None)["tasks"] if t["id"] == itask["id"])
    assert admin_image["error"] == raw_refusal, admin_image

    # 3. Sync image generation endpoint: HTTPException 502 hides raw refusal text
    with patch.object(app, "_run_generation", side_effect=app.MuseModelRefusalError(raw_refusal)):
        try:
            asyncio.run(app.images_generations(app.ImageRequest(prompt="test"), None))
        except app.HTTPException as exc:
            assert exc.status_code == 502, exc.status_code
            assert exc.detail == app.PUBLIC_GENERATION_ERROR, exc.detail
        else:
            raise AssertionError("expected HTTPException 502")

    # 4. Any other internal generation error (timeout, 503, pool empty, etc.) is also sanitized
    for internal_err in (
        "生成时限已到（不含排队时间），已停止等待",
        "没有可用的生成账号，请检查账号池",
        "Muse 媒体服务暂时不可用（上游过载/503）",
    ):
        assert app._public_error_message(internal_err) == app.PUBLIC_GENERATION_ERROR, internal_err
    assert app._public_error_message(None) is None
    assert app._public_error_message("") == ""

print("PASS: public endpoints hide all internal generation errors while admin retains full details")
