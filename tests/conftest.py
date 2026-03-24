"""单测默认关闭拟人化随机，避免时长与断言不稳定。"""

from __future__ import annotations

import os


def pytest_configure() -> None:
    os.environ.setdefault("DOUYIN_PY_HUMAN_MODE", "off")
