"""作品管理页：在时间窗口内反复进入管理页，按 Tab「已发布 → 审核中 → 未通过」匹配标题（终态优先）。"""

from __future__ import annotations

import math
import os
import random
import re
import time
from enum import Enum

from playwright.sync_api import Page

from douyin_publisher.config import CONTENT_MANAGE_URL
from douyin_publisher.humanize import human_wait


def manage_verify_disabled() -> bool:
    """与快手 KUAISHOU_MANAGE_VERIFY 对齐：设为 0/false/off/skip 时跳过自动发布后的作品管理核对。"""
    v = (os.environ.get("DOUYIN_MANAGE_VERIFY") or "").strip().lower()
    return v in ("0", "false", "no", "off", "skip")


class WorkManageStatus(str, Enum):
    """在作品管理列表中识别到的状态（按 Tab 语义）。"""

    IN_REVIEW = "in_review"  # 审核中（单轮核对或 --wait-sec 0 时可直接返回）
    PUBLISHED = "published"  # 已发布
    REJECTED = "rejected"  # 未通过
    NOT_FOUND = "not_found"
    # 时间窗口内曾出现在「审核中」但超时仍未在「已发布」出现（对齐快手 pending_timeout）
    REVIEW_PENDING_TIMEOUT = "review_pending_timeout"


# 与站内 Tab 文案一致。检测顺序：**已发布 → 审核中 → 未通过**（终态优先，避免已过审仍被判成「仅审核中」）
_MANAGE_TAB_SEQUENCE: list[tuple[str, WorkManageStatus]] = [
    ("已发布", WorkManageStatus.PUBLISHED),
    ("审核中", WorkManageStatus.IN_REVIEW),
    ("未通过", WorkManageStatus.REJECTED),
]


def _title_needle(title: str) -> str:
    t = (title or "").strip()
    if len(t) <= 20:
        return t
    return t[:20]


def _manage_poll_interval_bounds() -> tuple[float, float]:
    """两轮完整核对之间的随机等待区间（秒），可环境变量覆盖。"""
    try:
        lo = float((os.environ.get("DOUYIN_MANAGE_VERIFY_POLL_MIN_SEC") or "5").strip() or "5")
    except ValueError:
        lo = 5.0
    try:
        hi = float((os.environ.get("DOUYIN_MANAGE_VERIFY_POLL_MAX_SEC") or "22").strip() or "22")
    except ValueError:
        hi = 22.0
    lo = max(1.0, lo)
    hi = max(lo, hi)
    return lo, hi


def wait_seconds_chunked(page: Page, total_sec: int) -> None:
    """长等待拆段，避免单次 wait 过长无响应；拟人模式下每段带抖动。"""
    if total_sec <= 0:
        return
    end = time.monotonic() + float(total_sec)
    while time.monotonic() < end:
        remain = end - time.monotonic()
        if remain <= 0:
            break
        chunk_ms = int(min(remain, 60.0) * 1000)
        if chunk_ms < 1:
            break
        human_wait(page, chunk_ms, spread=0.12)


def _click_tab_by_label(page: Page, label: str, timeout_ms: int = 8000) -> bool:
    """点击作品管理横向 Tab（兼容多种 DOM）。"""
    try:
        tab = page.get_by_role("tab", name=label)
        if tab.count() and tab.first.is_visible(timeout=2000):
            tab.first.click(timeout=timeout_ms)
            return True
    except Exception:
        pass
    try:
        tab = page.get_by_role("tab", name=re.compile(rf"^\s*{re.escape(label)}\s*$"))
        if tab.count() and tab.first.is_visible(timeout=2000):
            tab.first.click(timeout=timeout_ms)
            return True
    except Exception:
        pass
    selectors = [
        f'[role="tab"]:has-text("{label}")',
        f'button:has-text("{label}")',
        f'div[role="tab"]:has-text("{label}")',
        f'span:has-text("{label}")',
    ]
    for sel in selectors:
        try:
            loc = page.locator(sel).first
            if loc.count() == 0:
                continue
            if loc.is_visible(timeout=1500):
                loc.click(timeout=timeout_ms)
                return True
        except Exception:
            continue
    try:
        page.get_by_text(label, exact=True).first.click(timeout=timeout_ms)
        return True
    except Exception:
        return False


def _list_shows_title(page: Page, needle: str) -> bool:
    if not needle:
        return False
    try:
        # 列表内标题常为部分匹配；避免过短误匹配
        if len(needle) < 4:
            pat = re.compile(re.escape(needle))
        else:
            pat = re.compile(re.escape(needle[: min(len(needle), 18)]))
        loc = page.get_by_text(pat)
        n = loc.count()
        if n == 0:
            return False
        for i in range(min(n, 12)):
            try:
                if loc.nth(i).is_visible(timeout=800):
                    return True
            except Exception:
                continue
    except Exception:
        pass
    return False


def verify_title_in_manage_tabs(page: Page, title: str) -> WorkManageStatus:
    """
    当前须在已登录创作者账号。打开作品管理，依次进入「已发布 → 审核中 → 未通过」，
    查找标题子串是否出现在列表可见区域。
    """
    needle = _title_needle(title)
    page.goto(CONTENT_MANAGE_URL, wait_until="domcontentloaded", timeout=90_000)
    human_wait(page, 2200, spread=0.25)
    try:
        page.wait_for_load_state("networkidle", timeout=25_000)
    except Exception:
        pass
    human_wait(page, 900, spread=0.3)

    for tab_label, status in _MANAGE_TAB_SEQUENCE:
        if not _click_tab_by_label(page, tab_label):
            continue
        human_wait(page, 1600, spread=0.28)
        if _list_shows_title(page, needle):
            return status
    return WorkManageStatus.NOT_FOUND


def verify_after_publish_wait(
    page: Page,
    title: str,
    *,
    wait_sec: int = 300,
) -> WorkManageStatus:
    """在 wait_sec 秒窗口内反复核对：立刻第一轮，未命中则随机间隔后再进入管理页切换 Tab 观察。

    每轮内顺序固定为「已发布 → 审核中 → 未通过」（终态优先）。
    若在「审核中」命中：**不立即返回**（对齐快手在「待发布」继续轮询），直至出现在「已发布」、
    「未通过」，或窗口耗尽（曾出现过「审核中」则返回 REVIEW_PENDING_TIMEOUT）。

    wait_sec=0 时只执行一轮（仍可立刻得到「审核中」）。
    """
    window = max(0, int(wait_sec))
    if window == 0:
        return verify_title_in_manage_tabs(page, title)

    deadline = time.monotonic() + float(window)
    lo, hi = _manage_poll_interval_bounds()
    ever_in_review = False
    while True:
        st = verify_title_in_manage_tabs(page, title)
        if st == WorkManageStatus.REJECTED:
            return st
        if st == WorkManageStatus.PUBLISHED:
            return st
        if st == WorkManageStatus.IN_REVIEW:
            if not ever_in_review:
                print(
                    "ℹ️ 作品当前在「审核中」：窗口内继续轮询，直至出现在「已发布」或超时（对齐快手待发布后持续核对）。",
                    flush=True,
                )
            ever_in_review = True

        if time.monotonic() >= deadline:
            if ever_in_review:
                return WorkManageStatus.REVIEW_PENDING_TIMEOUT
            return WorkManageStatus.NOT_FOUND

        remain = deadline - time.monotonic()
        if remain <= 0:
            if ever_in_review:
                return WorkManageStatus.REVIEW_PENDING_TIMEOUT
            return WorkManageStatus.NOT_FOUND
        pause = min(remain, random.uniform(lo, hi))
        wait_seconds_chunked(page, max(1, int(math.ceil(pause))))


def status_message(st: WorkManageStatus) -> str:
    """给人读的说明（与下方 notify 语义一致）。"""
    return {
        WorkManageStatus.IN_REVIEW: (
            "作品管理「审核中」中有该条：视为**点击发布成功**，稿件已进入审核（尚未终态上线）。"
        ),
        WorkManageStatus.PUBLISHED: (
            "作品管理「已发布」中有该条：审核已完成且**发布成功**，可**通知成功**。"
        ),
        WorkManageStatus.REJECTED: (
            "作品管理「未通过」中有该条：**审核未通过**，应**通知失败**。"
        ),
        WorkManageStatus.NOT_FOUND: (
            "在「已发布 / 审核中 / 未通过」均未匹配到该标题（可能未入库、标题截断或页面改版）。"
        ),
        WorkManageStatus.REVIEW_PENDING_TIMEOUT: (
            "超时前作品仍在「审核中」或未在期限内出现在「已发布」；请稍后在创作者中心查看（对齐快手待发布超时语义）。"
        ),
    }[st]


def notify_token(st: WorkManageStatus) -> str:
    """供自动化解析的一行：`DOUYIN_VERIFY_NOTIFY=<token>`。"""
    return {
        WorkManageStatus.IN_REVIEW: "submit_ok",
        WorkManageStatus.PUBLISHED: "publish_ok",
        WorkManageStatus.REJECTED: "review_failed",
        WorkManageStatus.NOT_FOUND: "not_found",
        WorkManageStatus.REVIEW_PENDING_TIMEOUT: "pending_timeout",
    }[st]


def print_verify_outcome(st: WorkManageStatus) -> None:
    """打印人类说明 + 机器可解析行。"""
    print(status_message(st), flush=True)
    print(f"DOUYIN_VERIFY_NOTIFY={notify_token(st)}", flush=True)
