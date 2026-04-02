---
name: douyin_publisher_py
description: 抖音创作者中心视频发布（Python + Playwright）：检查登录、上传并填写表单、可选自动发布。
metadata:
  openclaw:
    homepage: "https://github.com/alphayan/openclaw-douyin-publish"
    os:
      - darwin
      - linux
      - windows
    requires:
      bins:
        - python3
---

# Douyin Publisher Skill

本仓库是 **OpenClaw / ClawHub 可用的独立技能包**：根目录 `SKILL.md` 为技能入口；**Python CLI**（`src/douyin_publisher`）为运行时。使用前需在仓库根完成 `pip install` 与 `playwright install chromium`（详见 [`README.md`](README.md)）。`openclaw.json` 中技能配置键名：`douyin_publisher_py`（与上文 `name` 一致）。

## What This Skill Does

- 检测抖音创作者中心是否已登录。
- 需要时打开登录流程并完成扫码/登录等待。
- 上传视频、填写标题与简介；可选自动点击站内发布。
- 通过既有 CLI 做发布后状态核对（如 `verify-work`）。

## When To Use

- 用户要在 **抖音创作者中心** 发视频或处理上传页流程。
- 用户提到 CDP **7222**、`douyin-publish-py`、`douyin_publisher.cli`、或本仓库 CLI。
- 任务应 **只使用本仓库提供的 CLI**，禁止改用其它目录下的替代实现或随意手写 Playwright 脚本绕过本工具。

## Commands

以下均在 **本仓库根目录** 执行（含 `pyproject.toml`、`src/`）；建议使用已创建的 `.venv`。

```bash
DOUYIN_PY_NO_PAUSE=1 ./.venv/bin/python -m douyin_publisher.cli --cdp-port 7222 check-login
./.venv/bin/python -m douyin_publisher.cli --cdp-port 7222 login
DOUYIN_PY_NO_PAUSE=1 ./.venv/bin/python -m douyin_publisher.cli --cdp-port 7222 publish-video \
  --video "/绝对路径/video.mp4" --title "标题" --description "简介"
DOUYIN_PY_NO_PAUSE=1 ./.venv/bin/python -m douyin_publisher.cli --cdp-port 7222 publish-video \
  --video "/绝对路径/video.mp4" --title "标题" --description "简介" --auto-publish
```

无人值守时务设 `DOUYIN_PY_NO_PAUSE=1`。`--video` 须为 **绝对路径**。

## Rules

- **只使用** 本仓库 CLI（`python -m douyin_publisher.cli` 或 `douyin-publish-py`），全局参数写在子命令前。
- **不要** 将 `douyin_tts` 或其它字段误传入 `--description`（与 `ai-daily-pipeline` 衔接时仅用顶层 `title` 作标题与简介，详见 README）。
- 默认 `--description` 会去掉 `#话题`；若删光后为空会失败。
- 自动发布失败或不确定时，**降级**为仅填表 + 用户在浏览器内手动点「发布」。
- 遇验证码、风控弹窗：**停止自动化**，提示人工处理。

## Failure Handling

- 未登录：先 `login` 或让用户登录后再 `check-login` / `publish-video`。
- 环境未就绪（缺少 `python3`、未 `pip install`、未安装 Chromium）：按 README 补齐后再执行。
- 页面结构变更导致步骤失败：以当前浏览器页面为准，勿盲目重试；复杂排障见 README。
- 发布后核验：`publish --auto-publish` 后 CLI 可能轮询作品管理；退出码与 `DOUYIN_VERIFY_NOTIFY` 含义以 README 为准。

## More Details

完整安装步骤、环境变量、E2E、调试脚本与合规说明见 [`README.md`](README.md)。OpenClaw 技能格式参考 [Creating Skills](https://docs.openclaw.ai/tools/creating-skills)。
