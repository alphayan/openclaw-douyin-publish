# douyin-publisher-py

**OpenClaw / Agent 调用说明**：见仓库根目录 [`SKILL.md`](SKILL.md)。

基于 **Python + Playwright** 的最小抖音创作者中心工具：仅支持 **登录** 与 **发布视频**（填表默认不点最终发布，可选自动发布）。

**默认**连接本机 **Chrome 远程调试 `127.0.0.1:7222`**（本仓库约定抖音专用 Chrome 使用该端口）：若 7222 已在监听则直接接入；否则自动拉起 Chrome（`--user-data-dir` 默认 `~/.douyin/chrome-profile`）。若要用旧行为（Playwright 自起 Chromium + `~/.douyin-py/profile`），请加 **`--legacy-profile`**。

## 环境要求

- Python 3.10+
- 安装浏览器内核（首次需执行一次）：

```bash
pip install -e ".[dev]"
playwright install chromium
# 若本机已装 Chrome，启动时会优先尝试 channel=chrome（见 browser 模块）
```

## 安装

建议使用虚拟环境（macOS Homebrew Python 常开启 PEP 668）：

```bash
cd douyin-publisher-py
python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
playwright install chromium
```

## 命令

**说明：** macOS 上常只有 `python3`、没有 `python`。请用下面 **`python3`**，或先 `source .venv/bin/activate` 再用 `python -m ...`。

全局参数须写在子命令**前**，例如：`python3 -m douyin_publisher.cli --cdp-port 7222 check-login`。

`publish-video` 校验登录时**直接进入** [`https://creator.douyin.com/creator-micro/content/upload`](https://creator.douyin.com/creator-micro/content/upload)，不再先刷两遍 [`…/creator-micro/home`](https://creator.douyin.com/creator-micro/home) 再进上传页（`check-login` 仍走首页）。

```bash
# 默认：CDP 7222（先检测端口，未监听则自动起 Chrome + ~/.douyin/chrome-profile）
python3 -m douyin_publisher.cli check-login
python3 -m douyin_publisher.cli publish-video \
  --video "/绝对路径/video.mp4" \
  --title "标题" \
  --description "简介"

# 指定端口（默认即为 7222，一般可省略）
python3 -m douyin_publisher.cli --cdp-port 7222 check-login

# 旧模式：Playwright 自起 Chromium，profile 默认 ~/.douyin-py/profile
python3 -m douyin_publisher.cli --legacy-profile login

# 或使用 venv 里的解释器（不依赖 PATH）
./.venv/bin/python -m douyin_publisher.cli publish-video --video "..." --title "..." --description "..."

# 方式二（安装后 entry point）
douyin-publish-py check-login
```

- `login`：打开创作者中心，在浏览器内扫码/登录；**CDP 模式**下登录态在 Chrome 的 user-data-dir（默认 `~/.douyin/chrome-profile`）。
- `check-login`：检测当前浏览器会话是否已登录创作者（进程退出码 0/1）。
- `publish-video`：进入上传页、上传视频、填写标题与简介。  
  - **简介**：提交前会**自动去掉所有 `#话题`**（只保留正文，避免误填话题与联想层挡按钮）；删光后若为空会报错。  
  - **默认**：仅填表，不点「发布」（便于等大文件传完再人工确认）。  
  - **`--auto-publish`**：填完后尝试自动点击发布并处理常见确认弹窗。

### 可选环境变量

| 变量 | 说明 |
|------|------|
| `DOUYIN_PY_CDP_PORT` | CDP 端口，默认 **7222**（未使用 `--legacy-profile` 时） |
| `DOUYIN_PY_CDP_PROFILE_DIR` / `DOUYIN_PROFILE_DIR` | 本工具**自动拉起** Chrome 时的 `--user-data-dir`，默认 `~/.douyin/chrome-profile` |
| `CHROME_BIN` | 自动拉起 Chrome 时使用的可执行文件路径 |
| `DOUYIN_PY_PROFILE_DIR` | **仅 `--legacy-profile`**：Playwright profile，默认 `~/.douyin-py/profile` |
| `DOUYIN_PY_LOGIN_TIMEOUT` | `login` 默认等待超时秒数（默认 300） |
| `DOUYIN_PY_LOGIN_INTERVAL` | 登录轮询间隔秒数（默认 5） |
| `DOUYIN_PY_NO_PAUSE` | 非空时多数场景不等待 `input()`；**`publish-video` 默认仅填表时仍会等待 Enter**，避免未点发布就关浏览器 |
| `DOUYIN_PY_HUMAN_MODE` | 默认 `on`：点击/轮询/打字带随机抖动，降低固定节拍特征；设为 `off` / `fast` 可关闭（**测试已默认 off**） |
| `DOUYIN_PY_MANAGE_URL` | 作品管理页 URL（默认 `https://creator.douyin.com/creator-micro/content/manage`） |
| `DOUYIN_MANAGE_VERIFY` | 设为 `0` / `false` / `off` / `skip` 时，**跳过** `--auto-publish` 之后的作品管理 Tab 核对（默认开启） |
| `DOUYIN_MANAGE_VERIFY_POLL_MIN_SEC` / `DOUYIN_MANAGE_VERIFY_POLL_MAX_SEC` | 两轮完整核对之间的随机等待秒数区间（默认 `5`～`22`） |

自动化无法保证不被平台风控；拟人化仅为降低脚本痕迹，请遵守各站用户协议与频率限制。

### 发布后作品管理核对（已发布 / 审核中 / 未通过）

`--auto-publish` 成功后**默认**在最多 **300 秒**内（`--verify-manage-wait-sec` 可改）**立即开始**作品管理核对：反复 **goto 管理页** 并依次切换 Tab **已发布 → 审核中 → 未通过**（终态优先）；若未命中，按随机间隔（默认约 5～22 秒，见上表环境变量）再查，直到命中或超时。不需再传 `--verify-manage`；不要此步骤时设 **`DOUYIN_MANAGE_VERIFY=0`**。

```bash
DOUYIN_PY_NO_PAUSE=1 ./.venv/bin/python -m douyin_publisher.cli publish-video \
  --video "/绝对路径/video.mp4" --title "标题" --description "简介" \
  --auto-publish --verify-manage-wait-sec 300
```

- 各 Tab **仅在该 Tab 点击成功后才**在列表中匹配（避免停留在默认 Tab 误报）。
- **终态优先**：已过审上线则不会再判成「仅审核中」；在可见列表中用标题**前约 20 字**做子串匹配。
- **语义（对齐快手）**：时间窗口内若在「**审核中**」找到，**不立即结束**，继续随机间隔轮询，直到出现在「**已发布**」（`publish_ok`）、「**未通过**」（失败），或**窗口耗尽**且曾出现过「审核中」→ `pending_timeout`（退出码仍为 `0`，与快手 `pending_timeout` 一致）。仅「未通过」或全程未找到 → 退出码 `1`。
- **`--verify-manage-wait-sec` > 0** 时上述成立；**`--wait-sec 0` / 只查一轮**时仍可直接得到「审核中」→ `submit_ok`。
- 标准输出会多一行 **`DOUYIN_VERIFY_NOTIFY=…`**：`publish_ok` | `submit_ok` | `pending_timeout` | `review_failed` | `not_found`。

仅核对、不重新发布（例如你已在浏览器里点过发布）：

```bash
./.venv/bin/python -m douyin_publisher.cli verify-work --title "标题" --wait-sec 300
# 只查一轮（不进时间窗口轮询）：
./.venv/bin/python -m douyin_publisher.cli verify-work --title "标题" --wait-sec 0
```

## 测试

```bash
cd douyin-publisher-py
PYTHONPATH=src pytest tests/ -v
# 或
pip install -e ".[dev]"
pytest tests/ -v
```

仅验证 Playwright 能否拉起 Chromium（不访问抖音）：

```bash
playwright install chromium
pytest tests/test_browser_smoke.py -v -m browser
```

### E2E（真实抖音）

默认 **不跑** 抖音站用例（`pytest tests/` 下会 **skip**）。需 **小号 + 专用 profile**，勿与日常 `~/.douyin-py/profile` 混用。

| 变量 | 说明 |
|------|------|
| `DOUYIN_E2E` | 设为 `1` 才收集并执行 `e2e_douyin` 用例 |
| `DOUYIN_PY_NO_PAUSE` | 必须非空（如 `1`），避免测试被 `input()` 卡住 |
| `DOUYIN_E2E_PROFILE_DIR` | 专用持久化目录（先对该路径执行 `login --profile ...`） |
| `DOUYIN_E2E_LOGIN_MODE` | 未设置或 `saved`：要求已登录；`interactive`：等待扫码 |
| `DOUYIN_E2E_LOGIN_TIMEOUT_SEC` | 可选；`interactive` 等待超时（默认与 `DOUYIN_PY_LOGIN_TIMEOUT` 一致） |
| `DOUYIN_E2E_VIDEO` | 上传用例必填：短视频绝对路径 |
| `DOUYIN_E2E_TITLE` / `DOUYIN_E2E_DESCRIPTION` | 可选；覆盖默认测试标题/简介 |
| `DOUYIN_E2E_ARTIFACTS_DIR` | 可选；失败时写入整页截图；与 `DOUYIN_E2E_TRACE=1` 时另存 `e2e-trace.zip` |
| `DOUYIN_E2E_CLI_SMOKE` | 设为 `1` 时额外跑子进程 `check-login --profile` 冒烟（不启 Playwright session） |
| `DOUYIN_E2E_AUTO_PUBLISH` | 设为 `1` 且设置 `DOUYIN_E2E_VIDEO` 时跑 **真实发布** 用例（**必须小号**）；建议 `pytest -k auto_publish` 单独执行 |

遇验证码、风控或页面改版时，以 **失败 + 截图/trace 留证** 为准，用例 **不会** 因「像验证码」而自动 `skip`。

示例（已登录专用 profile + 样例视频）：

```bash
cd douyin-publisher-py
DOUYIN_E2E=1 DOUYIN_PY_NO_PAUSE=1 \
  DOUYIN_E2E_PROFILE_DIR="$HOME/.douyin-py-e2e/profile" \
  DOUYIN_E2E_VIDEO="/绝对路径/small.mp4" \
  DOUYIN_E2E_ARTIFACTS_DIR="./artifacts/e2e" \
  pytest tests/e2e -m e2e_douyin -v
```

## 调试（CDP 已开时）

采集当前页含「发布」的 `button` / `[role=button]`（用于改选择器）：

```bash
DOUYIN_PY_CDP_PORT=7222 python3 scripts/inspect_publish_ui.py --goto-upload --wait-ms 15000 --all-short-buttons
```

## 说明

- 抖音页面与选择器可能改版，失败时请先看浏览器当前页状态。
- 自动发布依赖站内按钮与弹窗结构，不稳定时请改用默认填表 + 人工点发布。

## 许可证

MIT
