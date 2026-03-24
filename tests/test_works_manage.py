"""作品管理核对：纯函数与枚举。"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

from douyin_publisher.works_manage import (
    WorkManageStatus,
    _manage_poll_interval_bounds,
    _title_needle,
    manage_verify_disabled,
    notify_token,
    status_message,
    verify_after_publish_wait,
)


def test_manage_poll_interval_bounds_default(monkeypatch) -> None:
    monkeypatch.delenv("DOUYIN_MANAGE_VERIFY_POLL_MIN_SEC", raising=False)
    monkeypatch.delenv("DOUYIN_MANAGE_VERIFY_POLL_MAX_SEC", raising=False)
    lo, hi = _manage_poll_interval_bounds()
    assert lo == 5.0 and hi == 22.0


def test_verify_after_publish_wait_zero_window_single_call() -> None:
    with patch(
        "douyin_publisher.works_manage.verify_title_in_manage_tabs",
        return_value=WorkManageStatus.NOT_FOUND,
    ) as m:
        page = MagicMock()
        assert verify_after_publish_wait(page, "标题", wait_sec=0) == WorkManageStatus.NOT_FOUND
        m.assert_called_once_with(page, "标题")


def test_verify_after_publish_wait_stops_on_first_hit() -> None:
    with patch(
        "douyin_publisher.works_manage.verify_title_in_manage_tabs",
        return_value=WorkManageStatus.PUBLISHED,
    ) as m:
        page = MagicMock()
        assert verify_after_publish_wait(page, "t", wait_sec=300) == WorkManageStatus.PUBLISHED
        m.assert_called_once_with(page, "t")


def test_manage_verify_disabled_env(monkeypatch) -> None:
    monkeypatch.delenv("DOUYIN_MANAGE_VERIFY", raising=False)
    assert manage_verify_disabled() is False
    monkeypatch.setenv("DOUYIN_MANAGE_VERIFY", "0")
    assert manage_verify_disabled() is True


def test_title_needle_short() -> None:
    assert _title_needle("  hello  ") == "hello"
    assert _title_needle("ab") == "ab"


def test_title_needle_truncates() -> None:
    s = "①" + "x" * 50
    assert len(_title_needle(s)) == 20


def test_status_message_covers_enum() -> None:
    for st in WorkManageStatus:
        assert len(status_message(st)) > 0


def test_notify_token_covers_enum() -> None:
    assert notify_token(WorkManageStatus.PUBLISHED) == "publish_ok"
    assert notify_token(WorkManageStatus.IN_REVIEW) == "submit_ok"
    assert notify_token(WorkManageStatus.REJECTED) == "review_failed"
    assert notify_token(WorkManageStatus.NOT_FOUND) == "not_found"
    assert notify_token(WorkManageStatus.REVIEW_PENDING_TIMEOUT) == "pending_timeout"


def test_verify_after_publish_wait_skips_immediate_exit_on_in_review() -> None:
    """窗口内命中「审核中」须继续轮询，直至「已发布」。"""
    with patch(
        "douyin_publisher.works_manage.verify_title_in_manage_tabs",
        side_effect=[WorkManageStatus.IN_REVIEW, WorkManageStatus.PUBLISHED],
    ):
        with patch("douyin_publisher.works_manage.wait_seconds_chunked"):
            with patch("douyin_publisher.works_manage.random.uniform", return_value=1.0):
                with patch(
                    "douyin_publisher.works_manage.time.monotonic",
                    side_effect=[0.0, 50.0, 50.0],
                ):
                    page = MagicMock()
                    out = verify_after_publish_wait(page, "t", wait_sec=300)
                    assert out == WorkManageStatus.PUBLISHED


def test_verify_after_publish_wait_timeout_after_in_review() -> None:
    with patch(
        "douyin_publisher.works_manage.verify_title_in_manage_tabs",
        return_value=WorkManageStatus.IN_REVIEW,
    ):
        with patch("douyin_publisher.works_manage.wait_seconds_chunked"):
            with patch(
                "douyin_publisher.works_manage.time.monotonic",
                side_effect=[0.0, 5.0, 5.0, 15.0],
            ):
                page = MagicMock()
                assert (
                    verify_after_publish_wait(page, "t", wait_sec=10)
                    == WorkManageStatus.REVIEW_PENDING_TIMEOUT
                )
