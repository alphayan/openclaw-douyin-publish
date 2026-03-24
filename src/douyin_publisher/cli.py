"""CLI: login | check-login | publish-video."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from douyin_publisher.browser import get_or_create_page, persistent_browser
from douyin_publisher.config import (
    DEFAULT_LOGIN_WAIT_TIMEOUT_SEC,
    DEFAULT_POLL_INTERVAL_SEC,
    profile_dir,
)
from douyin_publisher.login import check_login, open_creator_for_login, wait_for_login
from douyin_publisher.video_publish import publish_video


def _pause_before_close(
    message: str = "按 Enter 关闭浏览器…",
    *,
    honor_no_pause: bool = True,
) -> None:
    """honor_no_pause=False：即使设置了 DOUYIN_PY_NO_PAUSE 也会等待（用于填表后需人工点发布）。"""
    if honor_no_pause and os.environ.get("DOUYIN_PY_NO_PAUSE"):
        return
    try:
        input(message)
    except EOFError:
        pass


def _cmd_login(args: argparse.Namespace) -> int:
    prof = Path(args.profile) if getattr(args, "profile", None) else profile_dir()
    with persistent_browser(prof) as (_pw, context):
        page = get_or_create_page(context)
        open_creator_for_login(page)
        print("请在浏览器中完成登录（扫码等）。等待登录…")
        ok = wait_for_login(
            context,
            page,
            timeout_sec=args.timeout,
            interval_sec=args.interval,
        )
        if ok:
            print("登录成功，登录态已写入 profile。")
            _pause_before_close()
            return 0
        print("等待登录超时。", file=sys.stderr)
        _pause_before_close("按 Enter 关闭浏览器（可稍后重试 login）…")
        return 1


def _cmd_check_login(args: argparse.Namespace) -> int:
    prof = Path(args.profile) if getattr(args, "profile", None) else profile_dir()
    with persistent_browser(prof) as (_pw, context):
        page = get_or_create_page(context)
        ok = check_login(context, page, navigate=True)
        if ok:
            print("已登录")
            return 0
        print("未登录", file=sys.stderr)
        return 1


def _cmd_publish_video(args: argparse.Namespace) -> int:
    prof = Path(args.profile) if getattr(args, "profile", None) else profile_dir()
    video = Path(args.video).expanduser().resolve()
    auto = bool(getattr(args, "auto_publish", False))
    fill_only = not auto

    with persistent_browser(prof) as (_pw, context):
        page = get_or_create_page(context)
        if not check_login(context, page, navigate=True):
            print(
                f"未登录，请先运行: {sys.executable} -m douyin_publisher.cli login",
                file=sys.stderr,
            )
            return 1

        try:
            publish_video(
                page,
                video,
                args.title,
                args.description,
                fill_only=fill_only,
            )
        except Exception as e:
            print(f"发布流程失败: {e}", file=sys.stderr)
            _pause_before_close("按 Enter 关闭浏览器以排查…")
            return 1

        if fill_only:
            print("已上传并填写标题/简介，请在浏览器中确认后手动发布。")
            _pause_before_close(
                "上传与填表已完成：请在浏览器中点「发布」；完成后按 Enter 关闭浏览器…",
                honor_no_pause=False,
            )
        else:
            print("已尝试自动发布，请在创作者后台确认状态。")
            _pause_before_close()
        return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="douyin_publisher", description="抖音创作者中心：登录与视频发布（Python + Playwright）")
    p.add_argument(
        "--profile",
        type=str,
        default=None,
        help="持久化浏览器目录（默认 ~/.douyin-py/profile 或 DOUYIN_PY_PROFILE_DIR）",
    )
    sub = p.add_subparsers(dest="command", required=True)

    p_login = sub.add_parser("login", help="打开创作者中心并等待手动登录")
    p_login.add_argument(
        "--timeout",
        type=int,
        default=DEFAULT_LOGIN_WAIT_TIMEOUT_SEC,
        help=f"等待登录超时秒数（默认 {DEFAULT_LOGIN_WAIT_TIMEOUT_SEC}）",
    )
    p_login.add_argument(
        "--interval",
        type=int,
        default=DEFAULT_POLL_INTERVAL_SEC,
        help=f"轮询间隔秒数（默认 {DEFAULT_POLL_INTERVAL_SEC}）",
    )
    p_login.set_defaults(_handler=_cmd_login)

    p_check = sub.add_parser("check-login", help="检查当前 profile 是否已登录")
    p_check.set_defaults(_handler=_cmd_check_login)

    p_pub = sub.add_parser("publish-video", help="上传视频并填写标题与简介")
    p_pub.add_argument("--video", required=True, help="视频文件绝对或相对路径")
    p_pub.add_argument("--title", required=True, help="标题（最多 30 字）")
    p_pub.add_argument("--description", required=True, help="简介（最多 1000 字）")
    p_pub.add_argument(
        "--auto-publish",
        action="store_true",
        help="填写后自动点击发布（默认仅填表不发布）",
    )
    p_pub.add_argument(
        "--fill-only",
        action="store_true",
        help="显式仅填表（与默认行为相同；与 --auto-publish 互斥）",
    )
    p_pub.set_defaults(_handler=_cmd_publish_video)

    return p


def main(argv: list[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "publish-video" and getattr(args, "fill_only", False) and getattr(
        args, "auto_publish", False
    ):
        print("不能同时使用 --fill-only 与 --auto-publish", file=sys.stderr)
        return 2

    handler = getattr(args, "_handler", None)
    if handler is None:
        parser.print_help()
        return 2
    return int(handler(args))


if __name__ == "__main__":
    raise SystemExit(main())
