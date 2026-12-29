# AGENTS.md

## Git 提交规范

- 所有 Git commit message **必须使用中文**（可保留常规前缀，如 `feat: `、`fix: `、`perf: `、`chore: `、`docs: `，冒号后的描述内容必须是清晰简洁的中文）。
- 示例：
  - `feat: /admin/accounts 接口返回节点系统资源指标`
  - `perf: 精简 Chromium 启动参数并支持空闲/定期自动回收`
  - `fix: 修复并发场景下代理中继未正确释放的问题`

## 上游合并与参数限制规范

- 每次合并官方上游代码（如 `upstream/main`）后，**必须检查并拒绝过低的人为硬截断/硬限制**，严禁被上游改动悄悄收紧我方已放开的参数：
  - **视频时长上限**（`app.py` 中的 `VIDEO_MAX_SECONDS`）：禁止被上游截断回 `30` 秒，保持 `60` 秒（不强行截断用户的 60 秒视频请求，且严禁在提示词里引导分段拼接，直接一次性直出）。
  - **参考素材数量上限**（`engine.py` 中的 `MAX_REFERENCE_IMAGES`）：禁止被上游收紧回 `10`，保持 `20`。
  - **超时与环境变量**（`config.py`、`docker-compose.yml`）：`MUSE2API_VIDEO_TIMEOUT` 等超时变量在 `docker-compose.yml` 中必须使用 `${VAR:-default}` 语法优先读取 `.env`，禁止硬编码写死覆盖 `.env`。
  - **自定义能力保留**：合并后需核对 R2 直传、`/admin/accounts` 系统资源指标、Chromium 精简启动参数与空闲/定期回收、远程参考图下载自动重试、管理端筛选与批量导入导出等功能未被覆盖。
