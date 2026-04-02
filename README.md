# douyin-publisher-py

**GitHub：** [alphayan/openclaw-douyin-publish](https://github.com/alphayan/openclaw-douyin-publish)

## 项目概览

本仓库是面向 **[OpenClaw](https://docs.openclaw.ai/tools/creating-skills)** 的 **独立技能包（skill runtime repository）**：仓库根目录 [`SKILL.md`](SKILL.md) 为 **技能入口**（YAML frontmatter + Agent 指令）；**Python + Playwright CLI**（`src/douyin_publisher`）为实际执行发布的运行时。目标分发形态包括通过 **[ClawHub](https://docs.openclaw.ai/tools/clawhub)** 等指标共享技能（安装与目录约定以 ClawHub/OpenClaw 当前文档为准）。

仅把 `SKILL.md` 同步到 OpenClaw **不能**代替本机安装依赖：**必须**在仓库根完成 `pip install` 与 `playwright install chromium`，CLI 才可用。

## 功能边界

- **支持**：抖音创作者中心 **登录检测**、打开登录页等待登录、**上传视频**、填写标题与简介；可选 **自动点击站内发布**；可选发布后 **作品管理 Tab 核对**（见下文环境变量与命令说明）。
- **不支持**：绕过验证码/风控；保证永不封号；替代抖音官方客户端全部能力。
- **默认**连接本机 **Chrome 远程调试 `127.0.0.1:7222`**（约定抖音专用 Chrome 使用该端口）：若端口已在监听则接入；否则本工具可自动拉起 Chrome（`--user-data-dir` 默认 `~/.douyin/chrome-profile`）。旧行为（Playwright 自带 Chromium + `~/.douyin-py/profile`）请加 **`--legacy-profile`**。

## 快速开始

- **环境**：Python 3.10+；首次需安装 Chromium 内核（见下）。
- **安装**（建议在仓库根使用虚拟环境）：

```bash
cd /path/to/openclaw-douyin-publish   # 克隆 https://github.com/alphayan/openclaw-douyin-publish 后的目录
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
playwright install chromium
```

<details>
<summary>Windows (PowerShell)</summary>

```powershell
cd C:\path\to\douyin
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
playwright install chromium
```

验证：`python -m douyin_publisher.cli check-login`

</details>

单机验证：`python3 -m douyin_publisher.cli check-login`（默认 CDP 7222）。

## 常用命令

**说明：** macOS 上常只有 `python3`、没有 `python`。请用 **`python3`**，或先激活 venv 再用 `python -m ...`。

全局参数写在子命令**前**，例如：`python3 -m douyin_publisher.cli --cdp-port 7222 check-login`。

`publish-video` 校验登录时**直接进入**上传页 [`…/content/upload`](https://creator.douyin.com/creator-micro/content/upload)，不再先反复打开首页再跳转（`check-login` 仍走首页）。

```bash
python3 -m douyin_publisher.cli check-login
python3 -m douyin_publisher.cli publish-video \
  --video "/绝对路径/video.mp4" \
  --title "标题" \
  --description "简介"

python3 -m douyin_publisher.cli --cdp-port 7222 check-login
python3 -m douyin_publisher.cli --legacy-profile login

./.venv/bin/python -m douyin_publisher.cli publish-video --video "..." --title "..." --description "..."
douyin-publish-py check-login
```

<details>
<summary>Windows (PowerShell) 命令对照</summary>

```powershell
python -m douyin_publisher.cli check-login
python -m douyin_publisher.cli publish-video `
  --video "C:\绝对路径\video.mp4" --title "标题" --description "简介"

# 无人值守
$env:DOUYIN_PY_NO_PAUSE="1"
python -m douyin_publisher.cli publish-video `
  --video "C:\绝对路径\video.mp4" --title "标题" --description "简介" --auto-publish
```

</details>

- `login`：打开创作者中心扫码/登录；CDP 模式下登录态在 Chrome 的 user-data-dir（默认 `~/.douyin/chrome-profile`）。
- `check-login`：是否已登录（退出码 0/1）。
- `publish-video`：上传、填标题与简介；默认**不**点最终「发布」；**`--auto-publish`** 尝试自动发布。简介提交前会**去掉 `#话题`**；删光后若为空会报错。

### 发布后作品管理核对（`--auto-publish`）

`--auto-publish` 后**默认**在最多 **300 秒**内（`--verify-manage-wait-sec`）进入作品管理，在 **已发布 / 审核中 / 未通过** 等 Tab 中按标题子串核对；详情与 `DOUYIN_VERIFY_NOTIFY` 含义见下文环境变量表格与原先逻辑说明。跳过核对：`DOUYIN_MANAGE_VERIFY=0`。

```bash
DOUYIN_PY_NO_PAUSE=1 ./.venv/bin/python -m douyin_publisher.cli publish-video \
  --video "/绝对路径/video.mp4" --title "标题" --description "简介" \
  --auto-publish --verify-manage-wait-sec 300
```

仅核对、不重新发布：

```bash
./.venv/bin/python -m douyin_publisher.cli verify-work --title "标题" --wait-sec 300
./.venv/bin/python -m douyin_publisher.cli verify-work --title "标题" --wait-sec 0
```

## 环境变量

> **Windows PowerShell** 设置环境变量：`$env:VAR="值"`；CMD 下：`set VAR=值`。

| 变量 | 说明 |
|------|------|
| `DOUYIN_PY_CDP_PORT` | CDP 端口，默认 **7222**（未 `--legacy-profile` 时） |
| `DOUYIN_PY_CDP_PROFILE_DIR` / `DOUYIN_PROFILE_DIR` | 自动拉起 Chrome 时的 `--user-data-dir`，默认 `~/.douyin/chrome-profile` |
| `CHROME_BIN` | 自动拉起 Chrome 的可执行文件路径 |
| `DOUYIN_PY_PROFILE_DIR` | **仅 `--legacy-profile`**：Playwright profile，默认 `~/.douyin-py/profile` |
| `DOUYIN_PY_LOGIN_TIMEOUT` | `login` 等待超时秒数（默认 300） |
| `DOUYIN_PY_LOGIN_INTERVAL` | 登录轮询间隔（默认 5） |
| `DOUYIN_PY_NO_PAUSE` | 非空时多数场景跳过 `input()`；无人值守发布建议设 `1` |
| `DOUYIN_PY_HUMAN_MODE` | 默认 `on`：拟人延迟；`off` / `fast` 关闭（测试常设 off） |
| `DOUYIN_PY_MANAGE_URL` | 作品管理页 URL（有默认） |
| `DOUYIN_MANAGE_VERIFY` | `0`/`false`/`off`/`skip` 时跳过 `--auto-publish` 后作品管理核对 |
| `DOUYIN_MANAGE_VERIFY_POLL_MIN_SEC` / `DOUYIN_MANAGE_VERIFY_POLL_MAX_SEC` | 核对轮询随机间隔（默认约 5～22 秒） |

发布后核对语义简述：时间窗口内若在「审核中」命中会继续轮询直至「已发布」「未通过」或超时；**退出码与 `DOUYIN_VERIFY_NOTIFY`**（如 `publish_ok`、`submit_ok`、`pending_timeout` 等）请以 stderr/stdout 与本文一致性为准，上游编排以 **进程退出码** 为主。

自动化无法保证通过平台风控；请遵守各站协议与频率限制。

## 限制与运维风险

- 抖音页面与选择器可能随时改版，失败时以浏览器当前页为准。
- 自动发布依赖站内按钮与弹窗结构，不稳定时请改用**仅填表 + 人工点发布**。
- 遇验证码、风控应**人工处理**，勿指望本工具自动绕过。

## 测试

```bash
cd /path/to/openclaw-douyin-publish
PYTHONPATH=src pytest tests/ -v
# 或
pip install -e ".[dev]"
pytest tests/ -v
```

默认回归建议排除 E2E 目录（与 CI 一致）：`pytest tests/ -q --ignore=tests/e2e`。

Playwright 本地冒烟（不访问抖音）：`pytest tests/test_browser_smoke.py -v -m browser`（需已 `playwright install chromium`）。

### E2E（真实抖音）

默认 **不跑** `e2e_douyin`。需 **小号 + 专用 profile**，勿与日常 profile 混用。

| 变量 | 说明 |
|------|------|
| `DOUYIN_E2E` | `1` 才收集执行 `e2e_douyin` |
| `DOUYIN_PY_NO_PAUSE` | 建议 `1` |
| `DOUYIN_E2E_PROFILE_DIR` | 专用目录 |
| `DOUYIN_E2E_VIDEO` | 上传用例：视频绝对路径 |
| `DOUYIN_E2E_AUTO_PUBLISH` | `1` 且设 `DOUYIN_E2E_VIDEO` 时可能真实发布（必须小号） |

详见原 `docs/e2e-douyin-flow-test-design.md` 与源码 `tests/e2e/`。

## OpenClaw 与 ClawHub

- **技能文件**：根目录 [`SKILL.md`](SKILL.md)；`name` 为 **`douyin_publisher_py`**（snake_case，见 [Creating Skills](https://docs.openclaw.ai/tools/creating-skills)）。
- **工作区加载**：OpenClaw 通常在 **你的 agent 工作区** 下扫描 `skills/`；可将本仓库之 `SKILL.md` **复制或同步**到例如 `skills/douyin_publisher_py/SKILL.md`，或在配置中使用 `skills.load.extraDirs` 等机制（以 [Skills](https://docs.openclaw.ai/tools/skills) 文档为准）。
- **ClawHub**：公开发现与同步流程见 [ClawHub](https://docs.openclaw.ai/tools/clawhub)；发布前请确认 **技能包内容含完整可安装运行时**（本仓库为「整仓」分发：含 `src/` 与 `pyproject.toml`）。
- **自检**：新会话或重启 gateway 后可用 `openclaw skills list`（子命令以本机 `openclaw --help` 为准）。

## 调试（CDP 已开时）

```bash
DOUYIN_PY_CDP_PORT=7222 python3 scripts/inspect_publish_ui.py --goto-upload --wait-ms 15000 --all-short-buttons
```

## 许可证

[MIT](LICENSE)

## 包元数据与 Fork 说明

- `pyproject.toml` 中 `[project.urls]` 已指向 **[openclaw-douyin-publish](https://github.com/alphayan/openclaw-douyin-publish)**；若你 Fork 到自己的命名空间，请同步改掉 `Homepage` / `Repository` / `Issues`。
- PyPI 包名仍为 **`douyin-publisher-py`**（`pyproject.toml` 的 `project.name`），与 GitHub 仓库名可以不同。
