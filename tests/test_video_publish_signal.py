"""发布完成判定（无真实浏览器）。"""

from __future__ import annotations

from unittest.mock import MagicMock

from douyin_publisher.video_publish import (
    _description_dom_matches_expected,
    _url_suggests_publish_submitted,
    _wait_publish_signal,
    strip_hashtags_from_description,
)


def test_url_suggests_publish_submitted() -> None:
    assert _url_suggests_publish_submitted(
        "https://creator.douyin.com/creator-micro/content/manage",
    )
    assert _url_suggests_publish_submitted(
        "https://creator.douyin.com/creator-micro/content/works",
    )
    assert not _url_suggests_publish_submitted(
        "https://creator.douyin.com/creator-micro/content/upload",
    )
    assert not _url_suggests_publish_submitted(
        "https://creator.douyin.com/creator-micro/login",
    )


def test_wait_publish_signal_manage_url_without_toast() -> None:
    """已跳转到作品/管理页时，即使未匹配到「发布成功」文案也应判成功（避免 CLI 误返回 1）。"""
    page = MagicMock()
    page.url = "https://creator.douyin.com/creator-micro/content/manage"
    loc = MagicMock()
    loc.count.return_value = 0
    page.locator.return_value = loc
    page.wait_for_timeout = MagicMock()
    assert _wait_publish_signal(page, timeout_ms=500) is True


def test_description_dom_matches_expected() -> None:
    long_exp = "① 第一条摘要内容较长 " * 20
    long_got = ("① 第一条摘要内容较长 " * 20).replace(" ", "  ")  # 多空格仍应匹配
    assert _description_dom_matches_expected(long_got, long_exp)
    assert _description_dom_matches_expected(long_exp, long_exp)
    assert not _description_dom_matches_expected("① 错前缀", long_exp)
    assert _description_dom_matches_expected("", "")


def test_strip_hashtags_from_description() -> None:
    assert strip_hashtags_from_description("正文\n#RSS\n") == "正文"
    assert strip_hashtags_from_description("行末 #RSS 前后") == "行末 前后"
    assert strip_hashtags_from_description("＃全角话题") == ""
    assert strip_hashtags_from_description("无话题纯文本") == "无话题纯文本"
    assert strip_hashtags_from_description("多 #a #b 个") == "多 个"


def test_wait_publish_signal_polls_until_deadline() -> None:
    """无 URL 启发式且无文案时应在超时内轮询，而非首轮即 False。"""
    page = MagicMock()
    page.url = "https://creator.douyin.com/creator-micro/home"
    loc = MagicMock()
    loc.count.return_value = 0
    page.locator.return_value = loc
    page.wait_for_timeout = MagicMock()
    assert _wait_publish_signal(page, timeout_ms=80) is False
