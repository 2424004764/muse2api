"""muse2api 配置。"""
from __future__ import annotations

import os
import shutil
from dataclasses import dataclass, field

_DEFAULT_BASE_DIR = os.path.dirname(os.path.abspath(__file__))


# An explicit deployment key wins; Compose also passes an empty value by default.
API_KEY_FROM_ENV = bool(os.environ.get("MUSE2API_KEY", "").strip())


def _load_dotenv():
    """自动加载项目根目录下的 .env 文件（不覆盖已存在的系统环境变量）。"""
    base = os.environ.get("MUSE2API_HOME") or _DEFAULT_BASE_DIR
    env_path = os.path.join(base, ".env")
    if not os.path.isfile(env_path):
        return
    try:
        with open(env_path, encoding="utf-8") as f:
            for line in f:
                s = line.strip()
                if not s or s.startswith("#") or "=" not in s:
                    continue
                k, v = s.split("=", 1)
                k = k.strip()
                v = v.strip().strip("'\"")
                if k and (k not in os.environ or (k == "MUSE2API_KEY" and not API_KEY_FROM_ENV)):
                    os.environ[k] = v
    except OSError:
        pass


_load_dotenv()


def _env(key: str, default: str) -> str:
    return os.environ.get(key, default)


def _detect_chromium() -> str:
    """优先使用 MUSE2API_CHROMIUM；若未设置或路径不存在，则自动探测系统已安装的 Chromium/Chrome。"""
    configured = os.environ.get("MUSE2API_CHROMIUM", "").strip()
    if configured and (os.path.isfile(configured) or shutil.which(configured)):
        return configured
    candidates = [
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
        "/snap/bin/chromium",
        "/usr/bin/google-chrome",
        "/usr/bin/google-chrome-stable",
        "chromium",
        "chromium-browser",
        "google-chrome",
        "chrome",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    ]
    for c in candidates:
        if os.path.isfile(c) or shutil.which(c):
            return c
    return configured or "chromium"


@dataclass
class Config:
    base_dir: str = field(default_factory=lambda: _env("MUSE2API_HOME", _DEFAULT_BASE_DIR))
    host: str = field(default_factory=lambda: _env("MUSE2API_HOST", "0.0.0.0"))
    port: int = field(default_factory=lambda: int(_env("MUSE2API_PORT", "18610")))

    # 浏览器
    chromium: str = field(default_factory=_detect_chromium)
    cdp_port: int = field(default_factory=lambda: int(_env("MUSE2API_CDP_PORT", "19210")))
    home_dir: str = field(default_factory=lambda: _env("MUSE2API_HOME_DIR", os.path.expanduser("~")))
    extra_path: str = field(default_factory=lambda: _env("MUSE2API_EXTRA_PATH", "/snap/bin"))
    site_url: str = field(default_factory=lambda: _env("MUSE2API_SITE", "https://muse.ai/"))
    login_wait: int = field(default_factory=lambda: int(_env("MUSE2API_LOGIN_WAIT", "60")))
    browser_idle_timeout: int = field(default_factory=lambda: int(_env("MUSE2API_BROWSER_IDLE_TIMEOUT", "300")))
    browser_max_sessions: int = field(default_factory=lambda: int(_env("MUSE2API_BROWSER_MAX_SESSIONS", "60")))

    # 浏览器 profile 根目录。
    # 踩过的坑：snap 版 chromium 受 AppArmor 约束，只能读写 $HOME 下的路径。
    # 传 --user-data-dir=/opt/... 或 /tmp/... 不会报错，但会被静默忽略，
    # 浏览器回落到 ~/snap/chromium/common/chromium。
    # 所以必须落在 $HOME 下（不要用点开头的隐藏目录，snap 的 home 接口排除隐藏文件）。
    profile_root: str = field(
        default_factory=lambda: _env("MUSE2API_PROFILE_ROOT",
                                     os.path.join(os.path.expanduser("~"),
                                                  "muse2api-profiles")))

    # 鉴权
    api_key: str = field(default_factory=lambda: _env("MUSE2API_KEY", "").strip())

    # 对外地址（管理页面显示「接入地址」用；留空则页面用当前域名兜底）
    public_base: str = field(
        default_factory=lambda: _env("MUSE2API_PUBLIC_BASE", ""))

    # 允许跨域调用导入接口的来源（Cookie 助手脚本从 muse.ai 页面提交时用）
    cors_origins: str = field(
        default_factory=lambda: _env("MUSE2API_CORS_ORIGINS",
                                     "https://muse.ai,https://www.muse.ai"))

    # 生成
    image_timeout: int = field(default_factory=lambda: int(_env("MUSE2API_IMAGE_TIMEOUT", "240")))
    video_timeout: int = field(default_factory=lambda: int(_env("MUSE2API_VIDEO_TIMEOUT", "1000")))
    chat_timeout: int = field(default_factory=lambda: int(_env("MUSE2API_CHAT_TIMEOUT", "300")))
    max_concurrency: int = field(default_factory=lambda: max(1, int(_env("MUSE2API_CONCURRENCY", "8"))))

    # 参考图输入默认只允许调用方直接提供数据和公网 URL。
    # 仅可信单用户部署可显式设为 1 恢复服务器本地文件或私网抓取。
    ref_image_local_files: bool = field(
        default_factory=lambda: _env("MUSE2API_REF_IMAGE_LOCAL_FILES", "0").strip() == "1")
    ref_image_private_fetch: bool = field(
        default_factory=lambda: _env("MUSE2API_REF_IMAGE_PRIVATE_FETCH", "0").strip() == "1")

    # 工具调用（function calling）协议适配开关，**默认关闭**。
    # 实测 muse.ai 的助手会明确拒绝输出"伪工具调用"（原话：「我不会按这种 JSON
    # 格式输出'伪工具调用'」），强行注入协议反而会污染正常回答。
    # 所以默认只做「参数兼容」（客户端传 tools 不会 422），不注入、不解析。
    # 若目标模型行为有变，可设 MUSE2API_TOOL_PROTOCOL=1 打开这层适配再试。
    tool_protocol: bool = field(
        default_factory=lambda: _env("MUSE2API_TOOL_PROTOCOL", "0").strip() != "0")

    # 用量估算（默认关闭）。muse.ai 网页不返回 token 数，所以 usage 默认全是 0。
    # 设 MUSE2API_ESTIMATE_USAGE=1 后，对话类接口（/v1/chat/completions、/v1/responses、/v1/messages）
    # 按字符粗估 token：CJK 字符每字算 1，其余每 4 个字符算 1；响应头带
    # X-Muse2api-Usage: estimated，提醒下游这是估算值，不是上游计量。
    estimate_usage: bool = field(
        default_factory=lambda: _env("MUSE2API_ESTIMATE_USAGE", "0").strip() == "1")

    # 保活设置：是否对已禁用的账号执行自动保活，**默认关闭**。
    # 开启后，被管理员在后台手动禁用的账号仍会由后台守护进程执行自动保活与 VM 唤醒，
    # 保持会话活性不失效，但依然不会参与正常业务生图、生视频与对话轮转调度。
    keepalive_disabled_accounts: bool = field(
        default_factory=lambda: _env("MUSE2API_KEEPALIVE_DISABLED_ACCOUNTS", "0").strip() != "0")

    # 存储清理：临时下载目录默认保留 2 小时；历史媒体默认 0（永久保留，可按天数开启自动清理）
    download_temp_ttl: int = field(
        default_factory=lambda: max(600, int(_env("MUSE2API_DOWNLOAD_TEMP_TTL", "7200"))))
    media_retention_days: int = field(
        default_factory=lambda: max(0, int(_env("MUSE2API_MEDIA_RETENTION_DAYS", "0"))))

    @property
    def data_dir(self) -> str:
        return os.path.join(self.base_dir, "data")

    @property
    def media_dir(self) -> str:
        return os.path.join(self.data_dir, "media")

    @property
    def download_dir(self) -> str:
        return os.path.join(self.data_dir, "downloads")

    @property
    def profile_dir(self) -> str:
        """生成用浏览器 profile。"""
        return os.path.join(self.profile_root, "generate")

    @property
    def accounts_file(self) -> str:
        return os.path.join(self.data_dir, "accounts.json")

    @property
    def tasks_file(self) -> str:
        return os.path.join(self.data_dir, "tasks.json")

    def ensure_dirs(self):
        for d in (self.base_dir, self.data_dir, self.media_dir, self.download_dir,
                  self.profile_dir):
            os.makedirs(d, exist_ok=True)


_MIN_API_KEY_BODY_LEN = 16
_MIN_API_KEY_UNIQUE_CHARS = 6
_COMMON_KEY_PREFIXES = ("m2a_", "sk-", "sk_")
_WEAK_API_KEYS = frozenset({
    "m2a_your_secret_admin_key_here",
    "your_secret_admin_key_here",
    "your-api-key",
    "your_api_key",
    "changeme",
    "change_me",
    "replace_me",
    "placeholder",
    "default",
    "admin",
    "administrator",
    "root",
    "password",
    "passwd",
    "secret",
    "token",
    "apikey",
    "api_key",
    "muse2api",
    "123456",
    "12345678",
    "123456789",
    "1234567890",
    "qwerty",
    "qwertyuiop",
    "test",
    "test-only",
    "test-secret",
    "fixture-only",
})
_WEAK_API_KEY_SUBSTRINGS = (
    "your_secret",
    "your-secret",
    "changeme",
    "change_me",
    "replace_me",
    "placeholder",
    "example_key",
    "example-key",
)
_KEY_GEN_HINT = '请配置强随机 MUSE2API_KEY（例如执行: python3 -c "import secrets; print(\'m2a_\' + secrets.token_hex(24))"）'


def _strip_key_prefix(key: str) -> str:
    lower = key.lower()
    for prefix in _COMMON_KEY_PREFIXES:
        if lower.startswith(prefix):
            return key[len(prefix):]
    return key


def _is_sequential_text(text: str) -> bool:
    if len(text) < 4:
        return False
    lower = text.lower()
    diffs = [ord(lower[i + 1]) - ord(lower[i]) for i in range(len(lower) - 1)]
    if not diffs:
        return False
    step_one = sum(1 for d in diffs if d in (-1, 1))
    return step_one / len(diffs) >= 0.75


def validate_api_key(api_key: str | None) -> str:
    """校验 MUSE2API_KEY 是否已配置且满足基本强度要求；不满足则抛出 ValueError。"""
    raw = (api_key or "").strip()
    if not raw:
        raise ValueError(f"MUSE2API_KEY 未配置或为空，拒绝启动。{_KEY_GEN_HINT}")
    if any(ch.isspace() for ch in raw):
        raise ValueError(f"MUSE2API_KEY 不能包含空白字符，拒绝启动。{_KEY_GEN_HINT}")

    lower = raw.lower()
    body = _strip_key_prefix(raw)
    body_lower = body.lower()

    if lower in _WEAK_API_KEYS or body_lower in _WEAK_API_KEYS:
        raise ValueError(f"MUSE2API_KEY 使用了示例占位符或常见弱密钥，拒绝启动。{_KEY_GEN_HINT}")
    if any(sub in lower for sub in _WEAK_API_KEY_SUBSTRINGS):
        raise ValueError(f"MUSE2API_KEY 包含占位符或示例关键词，拒绝启动。{_KEY_GEN_HINT}")
    if len(body) < _MIN_API_KEY_BODY_LEN:
        raise ValueError(
            f"MUSE2API_KEY 过于简单（去除前缀后长度 {len(body)} < {_MIN_API_KEY_BODY_LEN}），拒绝启动。{_KEY_GEN_HINT}"
        )
    if len(set(body_lower)) < _MIN_API_KEY_UNIQUE_CHARS:
        raise ValueError(
            f"MUSE2API_KEY 过于简单（字符复杂度过低，不同字符数 < {_MIN_API_KEY_UNIQUE_CHARS}），拒绝启动。{_KEY_GEN_HINT}"
        )
    if _is_sequential_text(body):
        raise ValueError(f"MUSE2API_KEY 过于简单（包含明显连续字符序列），拒绝启动。{_KEY_GEN_HINT}")
    return raw


CFG = Config()
