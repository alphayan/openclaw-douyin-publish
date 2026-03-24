"""Defaults and environment-driven config."""

from __future__ import annotations

import os
from pathlib import Path


def _home() -> Path:
    return Path.home()


def profile_dir() -> Path:
    """Persistent browser profile (login state)."""
    raw = os.environ.get("DOUYIN_PY_PROFILE_DIR", "")
    if raw.strip():
        return Path(raw).expanduser().resolve()
    return _home() / ".douyin-py" / "profile"


def cdp_profile_dir() -> Path:
    """Chrome user-data-dir when 本工具负责拉起带 CDP 的 Chrome（与 Node 版 ~/.douyin/chrome-profile 对齐）。"""
    raw = os.environ.get("DOUYIN_PY_CDP_PROFILE_DIR", "") or os.environ.get("DOUYIN_PROFILE_DIR", "")
    if raw.strip():
        return Path(raw).expanduser().resolve()
    return _home() / ".douyin" / "chrome-profile"


def cdp_port_from_env() -> int:
    return int(os.environ.get("DOUYIN_PY_CDP_PORT", "7222"))


CREATOR_HOME_URL = "https://creator.douyin.com/creator-micro/home"
CONTENT_UPLOAD_URL = "https://creator.douyin.com/creator-micro/content/upload"
# 作品管理（视频列表；Tab：全部作品 / 已发布 / 审核中 / 未通过）
CONTENT_MANAGE_URL = os.environ.get(
    "DOUYIN_PY_MANAGE_URL",
    "https://creator.douyin.com/creator-micro/content/manage",
).strip() or "https://creator.douyin.com/creator-micro/content/manage"

# Timeouts (ms)
DEFAULT_LOGIN_WAIT_TIMEOUT_SEC = int(os.environ.get("DOUYIN_PY_LOGIN_TIMEOUT", "300"))
DEFAULT_POLL_INTERVAL_SEC = int(os.environ.get("DOUYIN_PY_LOGIN_INTERVAL", "5"))
UPLOAD_PAGE_READY_TIMEOUT_MS = 60_000
TITLE_WAIT_TIMEOUT_MS = 120_000
PUBLISH_RESULT_TIMEOUT_MS = 90_000
