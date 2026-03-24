"""CLI: login | check-login | publish-video."""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

from douyin_publisher.browser import cdp_browser, get_or_create_page, persistent_browser
from douyin_publisher.config import (
    CONTENT_UPLOAD_URL,
    DEFAULT_LOGIN_WAIT_TIMEOUT_SEC,
    DEFAULT_POLL_INTERVAL_SEC,
    cdp_port_from_env,
    cdp_profile_dir,
    profile_dir,
)
from douyin_publisher.login import check_login, open_creator_for_login, wait_for_login
from douyin_publisher.video_publish import publish_video
from douyin_publisher.works_manage import (
    WorkManageStatus,
    manage_verify_disabled,
    print_verify_outcome,
    verify_after_publish_wait,
)


@contextmanager
def _cli_browser(args: argparse.Namespace) -> Generator[tuple, None, None]:
    """默认 CDP 7222（本机 Chrome）；--legacy-profile 时用 Playwright 自起 Chromium + ~/.douyin-py/profile。"""
    if getattr(args, "legacy_profile", False):
        prof = (
            Path(args.profile).expanduser().resolve()
            if getattr(args, "profile", None)
            else profile_dir()
        )
        with persistent_browser(prof) as pair:
            yield pair
        return
    port = args.cdp_port if args.cdp_port is not None else cdp_port_from_env()
    cdp_prof = (
        Path(args.profile).expanduser().resolve()
        if getattr(args, "profile", None)
        else cdp_profile_dir()
    )
    with cdp_browser(port, cdp_prof) as pair:
        yield pair


def _pause_before_close(
    message: str = "按 Enter 关闭浏览器…",
    *,
    honor_no_pause: bool = True,
) -> None:
    """honor_no_pause=True 且设置 DOUYIN_PY_NO_PAUSE 时跳过等待（OpenClaw 非交互）。"""
    if honor_no_pause and os.environ.get("DOUYIN_PY_NO_PAUSE"):
        return
    try:
        input(message)
    except EOFError:
        pass


def _cmd_login(args: argparse.Namespace) -> int:
    prefer_cdp = not getattr(args, "legacy_profile", False)
    with _cli_browser(args) as (_pw, context):
        page = get_or_create_page(context, prefer_creator_host=prefer_cdp)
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


def _cmd_verify_work(args: argparse.Namespace) -> int:
    """仅执行：在时间窗口内轮询作品管理 Tab 查标题。"""
    prefer_cdp = not getattr(args, "legacy_profile", False)
    with _cli_browser(args) as (_pw, context):
        page = get_or_create_page(context, prefer_creator_host=prefer_cdp)
        if not check_login(context, page, navigate=True):
            print(
                f"未登录，请先 login。\n  {sys.executable} -m douyin_publisher.cli login",
                file=sys.stderr,
            )
            return 1
        w = max(0, int(getattr(args, "wait_sec", 0)))
        if w:
            print(
                f"作品管理核对：最长 {w} 秒内随机间隔进入管理页，按 Tab「已发布 → 审核中 → 未通过」观察（终态优先）…",
                flush=True,
            )
        else:
            print("作品管理核对：立即进入管理页并按 Tab 查标题…", flush=True)
        st = verify_after_publish_wait(page, args.title, wait_sec=w)
        print_verify_outcome(st)
        if st == WorkManageStatus.REJECTED:
            return 1
        if st == WorkManageStatus.NOT_FOUND:
            return 1
        return 0


def _cmd_check_login(args: argparse.Namespace) -> int:
    prefer_cdp = not getattr(args, "legacy_profile", False)
    with _cli_browser(args) as (_pw, context):
        page = get_or_create_page(context, prefer_creator_host=prefer_cdp)
        ok = check_login(context, page, navigate=True)
        if ok:
            print("已登录")
            return 0
        print("未登录", file=sys.stderr)
        return 1


def _cmd_publish_video(args: argparse.Namespace) -> int:
    video = Path(args.video).expanduser().resolve()
    auto = bool(getattr(args, "auto_publish", False))
    fill_only = not auto
    prefer_cdp = not getattr(args, "legacy_profile", False)

    with _cli_browser(args) as (_pw, context):
        page = get_or_create_page(context, prefer_creator_host=prefer_cdp)
        if not check_login(context, page, navigate=True, landing_url=CONTENT_UPLOAD_URL):
            print(
                f"未登录，请先运行（与本次相同的全局参数，如 --legacy-profile / --cdp-port）:\n"
                f"  {sys.executable} -m douyin_publisher.cli login",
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
                honor_no_pause=True,
            )
        else:
            print("已尝试自动发布，请在创作者后台确认状态。")
            if not manage_verify_disabled():
                w = max(0, int(getattr(args, "verify_manage_wait_sec", 300)))
                print(
                    f"作品管理核对：最长 {w} 秒内随机间隔进入管理页，按 Tab「已发布 → 审核中 → 未通过」观察（终态优先）…",
                    flush=True,
                )
                st = verify_after_publish_wait(page, args.title, wait_sec=w)
                print_verify_outcome(st)
                if st == WorkManageStatus.REJECTED:
                    print("退出码 1：审核失败（review_failed）。", file=sys.stderr)
                    _pause_before_close()
                    return 1
                if st == WorkManageStatus.NOT_FOUND:
                    print("退出码 1：未找到条目（not_found）。", file=sys.stderr)
                    _pause_before_close()
                    return 1
            _pause_before_close()
        return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="douyin_publisher", description="抖音创作者中心：登录与视频发布（Python + Playwright）")
    p.add_argument(
        "--legacy-profile",
        action="store_true",
        help="不用 CDP：由 Playwright 自起 Chromium，使用 --profile / ~/.douyin-py/profile",
    )
    p.add_argument(
        "--cdp-port",
        type=int,
        default=None,
        metavar="PORT",
        help="Chrome 远程调试端口，默认 7222（可用 DOUYIN_PY_CDP_PORT）",
    )
    p.add_argument(
        "--profile",
        type=str,
        default=None,
        help=(
            "legacy：Playwright profile 目录。CDP：若本工具负责拉起 Chrome，则为 Chrome 的 --user-data-dir"
            "（默认 ~/.douyin/chrome-profile）；若 7222 已监听则仅连接，不切换已运行实例的目录。"
        ),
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
    p_pub.add_argument(
        "--verify-manage",
        action="store_true",
        help="已默认随 --auto-publish 启用作品管理 Tab 核对，此开关可省略；设 DOUYIN_MANAGE_VERIFY=0 可跳过",
    )
    p_pub.add_argument(
        "--verify-manage-wait-sec",
        type=int,
        default=300,
        metavar="SEC",
        help="作品管理核对最长秒数（默认 300），期内立即首轮后随机间隔反复进入管理页观察；跳过请设 DOUYIN_MANAGE_VERIFY=0",
    )
    p_pub.set_defaults(_handler=_cmd_publish_video)

    p_verify = sub.add_parser(
        "verify-work",
        help="在时间窗口内反复打开作品管理，按标题在「已发布→审核中→未通过」中查找（手动发布后再验）",
    )
    p_verify.add_argument("--title", required=True, help="与发布时一致的标题（取前约 20 字匹配列表）")
    p_verify.add_argument(
        "--wait-sec",
        type=int,
        default=300,
        metavar="SEC",
        help="核对最长秒数（默认 300）：立即首轮，未命中则随机间隔再查；0 表示只查一轮",
    )
    p_verify.set_defaults(_handler=_cmd_verify_work)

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

    if args.command == "publish-video" and getattr(args, "verify_manage", False):
        if not getattr(args, "auto_publish", False):
            print("--verify-manage 必须配合 --auto-publish", file=sys.stderr)
            return 2

    handler = getattr(args, "_handler", None)
    if handler is None:
        parser.print_help()
        return 2
    return int(handler(args))


if __name__ == "__main__":
    raise SystemExit(main())
