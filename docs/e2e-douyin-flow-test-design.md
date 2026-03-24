# 抖音创作者端到端测试设计：打开 → 登录 → 上传 → 填文案 → 发布

**状态：** 设计稿（未实现）  
**范围：** 验证「真实浏览器 + 抖音创作者后台」全链路；与单元测试、example.com 冒烟测试分层。

---

## 1. 目标与边界

### 1.1 目标

在**可控条件**下自动或半自动验证：

1. 能打开抖音创作者相关页面；
2. 登录态可用（已登录或能完成登录）；
3. 能进入视频上传流程并选中本地视频文件；
4. 能填写标题、简介等文案；
5. 能触发最终发布（或停在「待人工确认发布」的安全模式）。

### 1.2 明确不做 / 非目标（第一版）

- 不作为 CI 必过门禁（页面改版、风控、验证码会导致高 flaky）。
- 不默认向**生产主号**自动点「发布」；默认应有「填完即止」或「测试专用小号」策略。
- 不破解验证码；遇滑块/短信验证则测试标记为 **skipped** 或 **manual**。

---

## 2. 测试分层（推荐）

| 层级 | 内容 | 稳定性 | 建议 |
|------|------|--------|------|
| L0 | Playwright 无头打开 example.com | 高 | 已有 `test_browser_smoke.py` |
| L1 | 打开 `creator.douyin.com` 仅断言 HTTP/标题/重定向范围 | 中 | 可选，仍可能风控 |
| L2 | 使用**已登录持久化 profile**，从上传页开始：上传 → 填表 | 中 | **推荐作为「半 E2E」主路径** |
| L3 | 含登录步骤（扫码/短信） | 低 | 仅本地手测或录屏验收 |
| L4 | 完整自动点发布并校验「发布成功」文案 | 低 | 小号 + 明确 opt-in |

**推荐默认路径：** 以 **L2** 为主（`DOUYIN_E2E_USE_SAVED_LOGIN=1` + 专用 profile），登录用一次性 `login` 命令人工完成，测试只跑「业务步骤」。

---

## 3. 前置条件

### 3.1 环境与依赖

- 已安装 Playwright 浏览器：`playwright install chromium`（或本机 Chrome + channel）。
- 测试用**小号**抖音账号（降低违规与社死风险）。
- 本地**短视频样例**（如 2～5MB、合法版权的 mp4），路径由环境变量或 fixture 指定。

### 3.2 敏感信息

- **禁止**把 cookie、账号密码写入仓库。
- 使用专用 user-data-dir（与日常 `~/.douyin-py/profile` 隔离），例如：  
  `DOUYIN_E2E_PROFILE_DIR=$HOME/.douyin-py-e2e/profile`
- CI 若未来要做 L2：用加密 secret 挂载 profile 压缩包（维护成本高，首版不建议）。

### 3.3 网络与风控

- 固定较稳定网络；异常时测试应失败并保留 trace/截图。
- 识别「登录页 / 验证页 / 空白拦截」并给出明确失败原因字符串。

---

## 4. 端到端流程步骤（逻辑顺序）

以下步骤对应**一条可编排的测试场景**；实现时可拆成子步骤函数，便于 L2 从中间插入。

```mermaid
sequenceDiagram
  participant T as TestRunner
  participant B as Browser
  participant D as DouyinCreator

  T->>B: launch_persistent_context(profile)
  T->>B: new_page_or_reuse
  alt 未启用已登录 profile
    B->>D: goto creator home
    D-->>B: 登录页或工作台
    Note over T,D: 人工扫码或超时失败
  end
  B->>D: navigate_to_content_upload
  B->>D: switch_tab_publish_video
  B->>D: set_input_files(video)
  B->>D: wait_editor_ready
  B->>D: fill_title_and_description
  alt fill_only
    T-->>T: assert fields OK, stop
  else auto_publish
    B->>D: click_publish_and_confirm
    B->>D: wait_success_signal_or_url
  end
```

### 4.1 Step A — 启动浏览器

- 使用与 CLI 一致的 `launch_persistent_context(user_data_dir)`。
- **E2E 推荐有头模式**（`headless=False`），便于本地观察；CI 可关闭整条用例。
- 可选：`slow_mo`、录制 `trace`。

### 4.2 Step B — 登录（可选分支）

| 模式 | 行为 |
|------|------|
| `saved_login` | 假定 profile 已登录；`goto` 创作者首页后做 `check_login`，失败则 **fail fast** 并提示先运行 `login`。 |
| `interactive_login` | 超时内轮询登录态；适合本地一次性验收，不适合无人 CI。 |

### 4.3 Step C — 进入视频上传页

- `goto` 上传中心 URL（与现实现 `CONTENT_UPLOAD_URL` 对齐）。
- 处理草稿弹窗、引导页（与 `video_publish.open_video_publish_page` 逻辑复用或抽公共库）。
- 断言：出现 `input[type=file]` 且 accept 含 video，或等价「上传视频」入口。

### 4.4 Step D — 上传视频

- `set_input_files` 指向fixture 视频路径。
- 等待：标题输入框或编辑器区域可见（超时如 60～120s，大文件可调）。

### 4.5 Step E — 填写文案

- 标题：截断至平台限制（如 30 字），断言 input 值或可见文本包含前缀。
- 简介：textarea 或 contenteditable，断言非空或包含前缀。
- 使用**固定测试前缀**便于在后台识别测试稿，例如：`[e2e] ` + 短随机串。

### 4.6 Step F — 发布（强 opt-in）

- **默认（推荐）：** `E2E_PUBLISH=0` —— 只断言填表成功，**不**点发布。
- **`E2E_PUBLISH=1`：** 调用与 CLI `--auto-publish` 相同逻辑；随后等待成功信号（文案或 URL 变化）。
- 断言失败时：保存 screenshot + trace.zip 路径到日志。

---

## 5. 成功判据（断言清单）

| 阶段 | 断言 |
|------|------|
| 登录后 | URL 含 `creator.douyin.com` 且无强制跳登录页（或 cookie 启发式通过） |
| 上传后 | 无「仅空白上传页」；编辑器或进度区域出现 |
| 填表后 | 标题/简介字段内容与输入一致（前缀匹配即可） |
| 发布（若开启） | 出现「发布成功 / 审核中」等信号，或离开上传页进入作品相关页；**且**非验证码页 |

---

## 6. 实现形态建议（Python / pytest）

- 文件建议：`tests/e2e/test_douyin_publish_flow.py`（或 `tests/manual/`）。
- 标记：`@pytest.mark.e2e` + `@pytest.mark.douyin`，默认 **不收集** 或默认 **skip**，除非设置 `RUN_DOUYIN_E2E=1`。
- 入口：单测内调用现有 `douyin_publisher.video_publish.publish_video` + `login.check_login`，减少重复选择器。
- 超时：全局 pytest 超时（如 10～15 分钟）防止挂死。

### 6.1 环境变量一览（建议）

| 变量 | 含义 |
|------|------|
| `RUN_DOUYIN_E2E` | 非空时才执行抖音 E2E |
| `DOUYIN_E2E_PROFILE_DIR` | 专用 profile |
| `DOUYIN_E2E_VIDEO_PATH` | 测试用 mp4 绝对路径 |
| `DOUYIN_E2E_PUBLISH` | `0` 仅填表 / `1` 真发布 |
| `DOUYIN_E2E_HEADLESS` | `1` 无头（默认 0） |

---

## 7. 风险与缓解

| 风险 | 缓解 |
|------|------|
| DOM 改版 | 选择器集中维护；失败保留截图/trace；与 TS 版对齐 URL 与步骤文档 |
| 验证码 | 检测关键词后 skip 或 fail 并提示人工 |
| 上传慢/转码 | 增大等待；发布步骤与填表步骤拆分两条用例 |
| 真实发布垃圾内容 | 默认不发布；小号 + `[e2e]` 前缀；定时删稿（人工） |

---

## 8. 验收（设计完成标准）

- [ ] 文档评审通过（本文）。
- [ ] 实现后：本地在 `RUN_DOUYIN_E2E=1` + 已登录 profile 下，**L2 填表用例**可稳定通过至少 3 次连续运行。
- [ ] `E2E_PUBLISH=1` 仅在明确小号上手动验证通过后再纳入可选夜间任务。

---

## 9. 与现有代码的映射

- 浏览器与会话：`douyin_publisher.browser.persistent_browser`
- 登录检测：`douyin_publisher.login.check_login` / `wait_for_login`
- 业务步骤：`douyin_publisher.video_publish.publish_video(..., fill_only=...)`

E2E 测试应**调用这些模块**而不是复制选择器，避免双份维护。
