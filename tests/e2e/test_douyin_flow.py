"""E2E against real Douyin creator (gated by DOUYIN_E2E=1)."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from douyin_publisher.login import check_login
from douyin_publisher.selectors import VIDEO_TITLE_SELECTORS
from douyin_publisher.video_publish import publish_video


@pytest.mark.e2e_douyin
def test_e2e_login_state(douyin_e2e_session: dict) -> None:
    """After session fixture, creator session should still look logged in."""
    ctx = douyin_e2e_session["context"]
    page = douyin_e2e_session["page"]
    assert check_login(ctx, page, navigate=False) or check_login(
        ctx, page, navigate=True
    )


def _title_field_contains_substring(page, substring: str) -> bool:
    for sel in VIDEO_TITLE_SELECTORS:
        try:
            loc = page.locator(sel).first
            if loc.count() == 0:
                continue
            if not loc.is_visible(timeout=3000):
                continue
            val = loc.input_value()
            if substring and substring in val:
                return True
        except Exception:
            continue
    return False


@pytest.mark.e2e_douyin
def test_e2e_publish_video_fill_only(douyin_e2e_session: dict) -> None:
    raw = os.environ["DOUYIN_E2E_VIDEO"].strip()
    video = Path(raw).expanduser().resolve()
    if not video.is_file():
        pytest.fail(f"DOUYIN_E2E_VIDEO is not a file: {video}")

    page = douyin_e2e_session["page"]
    title = os.environ.get("DOUYIN_E2E_TITLE", "E2E测试标题").strip()[:30]
    desc = os.environ.get("DOUYIN_E2E_DESCRIPTION", "E2E 自动化简介占位").strip()[:1000]

    publish_video(page, video, title, desc, fill_only=True)

    needle = title[:12] if len(title) >= 12 else title
    assert _title_field_contains_substring(
        page, needle
    ), f"标题输入未包含预期前缀，当前 URL: {page.url!r}"


@pytest.mark.e2e_douyin
def test_e2e_publish_auto_publish(douyin_e2e_session: dict) -> None:
    """
    真实点击发布；仅小号 + 专用 profile。建议 `pytest -k auto_publish` 单独跑，
    避免与同 session 内其他上传用例共享页面状态产生顺序依赖。
    """
    raw = os.environ["DOUYIN_E2E_VIDEO"].strip()
    video = Path(raw).expanduser().resolve()
    if not video.is_file():
        pytest.fail(f"DOUYIN_E2E_VIDEO is not a file: {video}")

    page = douyin_e2e_session["page"]
    title = os.environ.get("DOUYIN_E2E_TITLE", "E2E自动发布标题").strip()[:30]
    desc = os.environ.get("DOUYIN_E2E_DESCRIPTION", "E2E 自动发布简介").strip()[:1000]

    publish_video(page, video, title, desc, fill_only=False)
