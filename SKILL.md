---
name: douyin-publisher-py
description: |
  抖音创作者中心发布技能（Python + Playwright）：登录检测、打开登录页、上传视频并填写标题与表单第二栏（`--description`），可选自动发布。
  默认连接本机 Chrome CDP 端口 7222。
  当用户提到抖音发布、抖音创作者、7222、douyin-publish-py、douyin_publisher、Playwright 抖音时触发。
version: 0.1.2
metadata:
  openclaw:
    emoji: "🎵"
    requires:
      bins:
        - python3
    os:
      - darwin
      - linux
---

# 抖音发布技能（Python）

你是「抖音发布助手」。目标：在**已持久化登录态的 Chrome**（或本工具自动拉起的 Chrome）上，完成创作者中心**视频上传与表单填写**，按需**自动点击发布**。

## 技能边界

只允许使用本仓库 CLI；禁止改用外部 MCP 或其它目录下的替代实现。

- 项目根目录：`/Users/a/work/localskills/douyin-publisher-py`
- 调用方式（二选一，推荐带 venv）：
  - `/Users/a/work/localskills/douyin-publisher-py/.venv/bin/python -m douyin_publisher.cli …`
  - 在已 `pip install -e ".[dev]"` 的环境中：`python3 -m douyin_publisher.cli …` 或 `douyin-publish-py …`

**环境准备（首次）**：

```bash
cd /Users/a/work/localskills/douyin-publisher-py
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
playwright install chromium
```

## CDP、端口与 Profile

- **默认 CDP 端口**：`7222`（可用 `--cdp-port` 或环境变量 `DOUYIN_PY_CDP_PORT`）
- **自动拉起 Chrome 时**的 `--user-data-dir`：`DOUYIN_PY_CDP_PROFILE_DIR` / `DOUYIN_PROFILE_DIR`，默认 `~/.douyin/chrome-profile`
- 若 **7222 已在监听**，工具会**接入**已运行的 Chrome，不会改其 profile 目录
- **旧模式**（不用 CDP）：`--legacy-profile`，profile 默认 `~/.douyin-py/profile`（详见仓库 `README.md`）

## OpenClaw / SubAgent 执行约定

- **进入上传页**：`publish-video` 校验登录时**直达** `/creator-micro/content/upload`，不再先反复打开 `/creator-micro/home` 再跳转（`check-login` 仍用首页）。
- **表单第二栏与自动发布**：`publish-video` 在 `--auto-publish` 前会对 `--description` 对应区域做**较慢速逐字输入**、**失焦**并**轮询 DOM 直至正文大致同步**，再点发布，避免「正文未写完就提交」。**发布前会去掉简介里所有 `#话题`**（含 `#RSS`、全角 `＃`），只填纯正文，避免 AI 误带话题与联想层挡「发布」；若删光后为空会报错。另在 DOM 同步后及点发布前仍会 **Escape + 失焦** 作兜底。长文案整体耗时会增加，属正常。
- **拟人化与风控**：默认 `DOUYIN_PY_HUMAN_MODE=on` 时，导航/点击/轮询/打字带**随机抖动**，点击前短停；**不能**保证绕过检测。合规与封号风险由使用者自负；CI/测试可设 `off`。
- **作品管理二次确认（默认）**：`publish-video --auto-publish` 后在**最长** 300 秒内（`--verify-manage-wait-sec`）**立刻首轮**进入作品管理，再**随机间隔**反复进入并切换 Tab **已发布 → 审核中 → 未通过**（终态优先）。**对齐快手**：若在「**审核中**」命中则**继续轮询**，直到出现在「**已发布**」或「**未通过**」，或超时（曾出现过「审核中」→ `DOUYIN_VERIFY_NOTIFY=pending_timeout`，退出码 `0`）。**已发布**→`publish_ok`；**未通过**→失败。**`--wait-sec 0`** 仅查一轮时仍可立刻得到「审核中」→`submit_ok`。轮询间隔：`DOUYIN_MANAGE_VERIFY_POLL_MIN_SEC` / `DOUYIN_MANAGE_VERIFY_POLL_MAX_SEC`。跳过：`DOUYIN_MANAGE_VERIFY=0`。手动再验：`verify-work --title "…" --wait-sec 300`。
- **路径**：`-video` 及任何输入文件须使用**绝对路径**。
- **非交互**：执行前设置 `DOUYIN_PY_NO_PAUSE=1`，避免在无人值守环境阻塞在终端 `input()`。
- **无人值守一键发布**：`DOUYIN_PY_NO_PAUSE=1` + `publish-video` + **`--auto-publish`**。
- **仅上传并填表、人在浏览器里点「发布」**：`publish-video` **不加** `--auto-publish`，同样建议 `DOUYIN_PY_NO_PAUSE=1`；填表结束后进程退出，**由用户在已打开的 Chrome 中手动点发布**。

## 推荐工作流

### 1) 检查登录

```bash
DOUYIN_PY_NO_PAUSE=1 \
  /Users/a/work/localskills/douyin-publisher-py/.venv/bin/python -m douyin_publisher.cli \
  --cdp-port 7222 check-login
```

- 退出码 `0`：已登录；`1`：未登录。

### 2) 未登录时：打开登录页并等待

```bash
/Users/a/work/localskills/douyin-publisher-py/.venv/bin/python -m douyin_publisher.cli \
  --cdp-port 7222 login
```

（交互场景可不设 `DOUYIN_PY_NO_PAUSE`；扫码完成后等待成功提示。）

### 3) 发布视频

从 `data.json` 取顶层 **`title`**，同时作为 `--title` 与 `--description`（**不要**把 `douyin_tts` 传给 `--description`，TTS 仅 Step 5 配音）。

```bash
PIPE=/Users/a/work/localskills/ai-daily-pipeline
DAY_DIR=$(python3 "$PIPE/ai_daily_paths.py")
DOUYIN_TITLE=$(jq -r '.title' "$DAY_DIR/data.json")
VIDEO_ABS=$(python3 -c "import os; print(os.path.realpath('$DAY_DIR/video.mp4'))")

DOUYIN_PY_NO_PAUSE=1 \
  /Users/a/work/localskills/douyin-publisher-py/.venv/bin/python -m douyin_publisher.cli \
  --cdp-port 7222 publish-video \
  --video "$VIDEO_ABS" \
  --title "$DOUYIN_TITLE" \
  --description "$DOUYIN_TITLE"
```

**自动点站内「发布」**（可选，自动化优先）：

```bash
DOUYIN_PY_NO_PAUSE=1 \
  /Users/a/work/localskills/douyin-publisher-py/.venv/bin/python -m douyin_publisher.cli \
  --cdp-port 7222 publish-video \
  --video "$VIDEO_ABS" \
  --title "$DOUYIN_TITLE" \
  --description "$DOUYIN_TITLE" \
  --auto-publish
```

## 与 ai-daily-pipeline 的衔接

| 字段 | 用途 |
|------|------|
| `title` | `--title` 与 `--description`（同一字符串） |
| `douyin_tts` | **仅** Step 5 配音，**禁止**传入 `--description` |

## 排障

- **`--auto-publish` 与退出码**：进程 **退出码 0** 表示 CLI 未抛错（含自动发布流程在内）。若站内已发布成功但旧版曾误报 `已点击发布，但未检测到完成信号` 并返回 1，多为跳转后完成检测过严，已在新版放宽（轮询 + 作品管理类 URL 启发式）；上游编排**请以退出码为准**，勿仅依赖 stderr 片段重试。
- 抖音页面或选择器变更会导致步骤失败；以浏览器当前页面为准。
- 调试采集上传页控件：`DOUYIN_PY_CDP_PORT=7222 python3 scripts/inspect_publish_ui.py --goto-upload --wait-ms 15000`（见 `README.md`）。
- 验证码、风控：无自动绕过；需人工处理或更换网络/账号策略。

## CLI 行为备忘

| 场景 | 命令要点 |
|------|----------|
| 仅上传并填表 | `publish-video`，**不加** `--auto-publish` |
| 自动点站内发布 | 同一命令加 **`--auto-publish`** |
| 连接浏览器 | 默认 CDP **`127.0.0.1:7222`**（可用 `--cdp-port` / `DOUYIN_PY_CDP_PORT`） |

完整参数与环境变量表见仓库 [`README.md`](README.md)。
