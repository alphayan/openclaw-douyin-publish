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


CREATOR_HOME_URL = "https://creator.douyin.com/creator-micro/home"
CONTENT_UPLOAD_URL = "https://creator.douyin.com/creator-micro/content/upload"

# Timeouts (ms)
DEFAULT_LOGIN_WAIT_TIMEOUT_SEC = int(os.environ.get("DOUYIN_PY_LOGIN_TIMEOUT", "300"))
DEFAULT_POLL_INTERVAL_SEC = int(os.environ.get("DOUYIN_PY_LOGIN_INTERVAL", "5"))
UPLOAD_PAGE_READY_TIMEOUT_MS = 60_000
TITLE_WAIT_TIMEOUT_MS = 120_000
PUBLISH_RESULT_TIMEOUT_MS = 90_000
