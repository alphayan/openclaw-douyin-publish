"""CLI argument parsing and exit codes (no browser)."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

from douyin_publisher.cli import _cli_browser, build_parser, main


def test_parser_login_defaults() -> None:
    p = build_parser()
    args = p.parse_args(["login"])
    assert args.command == "login"
    assert args.timeout > 0
    assert args.interval > 0
    assert args.legacy_profile is False
    assert args.cdp_port is None


def test_parser_global_cdp_flags() -> None:
    args = build_parser().parse_args(["--legacy-profile", "check-login"])
    assert args.legacy_profile is True
    assert args.command == "check-login"
    args2 = build_parser().parse_args(["--cdp-port", "9333", "login"])
    assert args2.cdp_port == 9333
    assert args2.command == "login"


def test_parser_login_timeout() -> None:
    args = build_parser().parse_args(["login", "--timeout", "42", "--interval", "3"])
    assert args.timeout == 42
    assert args.interval == 3


def test_publish_video_fill_only_default() -> None:
    args = build_parser().parse_args(
        ["publish-video", "--video", "/tmp/a.mp4", "--title", "标题", "--description", "简介"],
    )
    assert args.auto_publish is False


def test_publish_video_auto_publish() -> None:
    args = build_parser().parse_args(
        [
            "publish-video",
            "--video",
            "/tmp/a.mp4",
            "--title",
            "标题",
            "--description",
            "简介",
            "--auto-publish",
        ],
    )
    assert args.auto_publish is True


def test_main_rejects_fill_and_auto() -> None:
    code = main(
        [
            "publish-video",
            "--video",
            "x.mp4",
            "--title",
            "t",
            "--description",
            "d",
            "--fill-only",
            "--auto-publish",
        ],
    )
    assert code == 2


def test_main_verify_manage_requires_auto_publish() -> None:
    code = main(
        [
            "publish-video",
            "--video",
            "x.mp4",
            "--title",
            "t",
            "--description",
            "d",
            "--verify-manage",
        ],
    )
    assert code == 2


def test_parser_verify_work() -> None:
    args = build_parser().parse_args(["verify-work", "--title", "我的标题", "--wait-sec", "0"])
    assert args.command == "verify-work"
    assert args.title == "我的标题"
    assert args.wait_sec == 0


def test_check_login_subcommand() -> None:
    args = build_parser().parse_args(["check-login"])
    assert args.command == "check-login"


def test_main_login_no_fill_only_attribute_error() -> None:
    """login 子命令的 namespace 无 fill_only/auto_publish，main 不得因此抛 AttributeError。"""
    with patch("douyin_publisher.cli._cmd_login", return_value=0):
        assert main(["login"]) == 0


def test_main_check_login_no_fill_only_attribute_error() -> None:
    with patch("douyin_publisher.cli._cmd_check_login", return_value=0):
        assert main(["check-login"]) == 0


def test_publish_video_fill_only_pause_respects_no_pause_env() -> None:
    """填表分支应 honor DOUYIN_PY_NO_PAUSE，避免 OpenClaw 阻塞在 input()。"""
    args = build_parser().parse_args(
        ["publish-video", "--video", "/tmp/douyin_test.mp4", "--title", "t", "--description", "d"],
    )
    with patch("douyin_publisher.cli._pause_before_close") as mock_pause:
        with patch("douyin_publisher.cli._cli_browser") as mock_bm:
            cm = MagicMock()
            cm.__enter__.return_value = (None, MagicMock())
            cm.__exit__.return_value = False
            mock_bm.return_value = cm
            with patch("douyin_publisher.cli.get_or_create_page"):
                with patch("douyin_publisher.cli.check_login", return_value=True):
                    with patch("douyin_publisher.cli.publish_video"):
                        from douyin_publisher.cli import _cmd_publish_video

                        _cmd_publish_video(args)
    mock_pause.assert_called()
    last = mock_pause.call_args_list[-1]
    assert last.kwargs.get("honor_no_pause") is True


def test_cli_browser_legacy_profile_expands_tilde() -> None:
    """--legacy-profile --profile ~/x 须 expanduser，避免 mkdir 使用字面 ~/。"""
    args = build_parser().parse_args(
        ["--legacy-profile", "--profile", "~/douyin_py_tilde_test_profile", "check-login"],
    )
    with patch("douyin_publisher.cli.persistent_browser") as pb:
        cm = MagicMock()
        cm.__enter__.return_value = (None, None)
        cm.__exit__.return_value = False
        pb.return_value = cm
        with _cli_browser(args):
            pass
        pb.assert_called_once()
        prof: Path = pb.call_args[0][0]
        assert "~" not in str(prof)
        assert prof.is_absolute()
        assert prof.name == "douyin_py_tilde_test_profile"
