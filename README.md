# douyin-publisher-py

基于 **Python + Playwright** 的最小抖音创作者中心工具：仅支持 **登录** 与 **发布视频**（填表默认不点最终发布，可选自动发布）。

与仓库内 TypeScript 版 `douyin-publisher` 并行存在，使用独立持久化 profile（默认 `~/.douyin-py/profile`）。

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

```bash
# 方式一（推荐写死 python3，避免 command not found）
python3 -m douyin_publisher.cli login
python3 -m douyin_publisher.cli check-login
python3 -m douyin_publisher.cli publish-video \
  --video "/绝对路径/video.mp4" \
  --title "标题" \
  --description "简介"

# 或使用 venv 里的解释器（不依赖 PATH）
./.venv/bin/python -m douyin_publisher.cli publish-video --video "..." --title "..." --description "..."

# 方式二（安装后 entry point）
douyin-publish-py login
```

- `login`：打开创作者中心，在浏览器内扫码/登录；登录态写入 profile。
- `check-login`：检测当前 profile 是否已登录（进程退出码 0/1）。
- `publish-video`：进入上传页、上传视频、填写标题与简介。  
  - **默认**：仅填表，不点「发布」（便于等大文件传完再人工确认）。  
  - **`--auto-publish`**：填完后尝试自动点击发布并处理常见确认弹窗。

### 可选环境变量

| 变量 | 说明 |
|------|------|
| `DOUYIN_PY_PROFILE_DIR` | 持久化浏览器目录（覆盖默认 `~/.douyin-py/profile`） |
| `DOUYIN_PY_LOGIN_TIMEOUT` | `login` 默认等待超时秒数（默认 300） |
| `DOUYIN_PY_LOGIN_INTERVAL` | 登录轮询间隔秒数（默认 5） |
| `DOUYIN_PY_NO_PAUSE` | 非空时多数场景不等待 `input()`；**`publish-video` 默认仅填表时仍会等待 Enter**，避免未点发布就关浏览器 |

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

## 说明

- 抖音页面与选择器可能改版，失败时请先看浏览器当前页状态。
- 自动发布依赖站内按钮与弹窗结构，不稳定时请改用默认填表 + 人工点发布。

## 许可证

MIT
