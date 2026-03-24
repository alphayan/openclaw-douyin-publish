"""Login detection and wait-for-login loop."""

from __future__ import annotations

import time
from typing import Iterable

from playwright.sync_api import BrowserContext, Page

from douyin_publisher.config import CREATOR_HOME_URL, DEFAULT_LOGIN_WAIT_TIMEOUT_SEC, DEFAULT_POLL_INTERVAL_SEC
from douyin_publisher.humanize import human_wait
from douyin_publisher.selectors import LOGGED_IN_SELECTORS, LOGGED_OUT_SELECTORS


def _douyin_cookies(context: BrowserContext) -> list[dict]:
    try:
        return context.cookies()
    except Exception:
        return []


def has_likely_douyin_auth_cookies(context: BrowserContext) -> bool:
    """Heuristic: Douyin session cookies present (DOM改版时辅助判断)."""
    cookies = _douyin_cookies(context)
    douyin = [c for c in cookies if "douyin" in (c.get("domain") or "")]

    def val(name: str) -> str:
        for c in douyin:
            if c.get("name") == name:
                return str(c.get("value") or "")
        return ""

    if len(val("sessionid")) >= 4:
        return True
    if len(val("sid_tt")) >= 4:
        return True
    if len(val("uid_tt")) >= 4 and len(val("sid_guard")) >= 4:
        return True
    return False


def _pages_for_probe(context: BrowserContext) -> list[Page]:
    pages = list(context.pages)
    creator = [p for p in pages if "creator.douyin.com" in (p.url or "")]
    return creator if creator else pages if pages else []


def _any_visible(page: Page, selectors: Iterable[str], timeout_ms: int = 600) -> bool:
    for sel in selectors:
        try:
            root = page.locator(sel)
            if root.count() == 0:
                continue
            if root.first.is_visible(timeout=timeout_ms):
                return True
        except Exception:
            continue
    return False


def detect_logged_in_on_page(page: Page) -> bool:
    if _any_visible(page, LOGGED_IN_SELECTORS):
        return True
    try:
        u = (page.url or "").lower()
        if "login" in u or "authorize" in u:
            return False
    except Exception:
        pass
    if _any_visible(page, LOGGED_OUT_SELECTORS):
        return False
    return False


def detect_logged_in(context: BrowserContext, page: Page | None = None) -> bool:
    """Scan creator tabs; fall back to cookie heuristic on creator URL."""
    targets = _pages_for_probe(context)
    if page is not None and page not in targets:
        targets = [page] + targets

    for p in targets:
        try:
            if detect_logged_in_on_page(p):
                return True
        except Exception:
            continue

    for p in targets:
        try:
            u = p.url or ""
            if "login" in u.lower() or "authorize" in u.lower():
                return False
        except Exception:
            pass

    for p in targets:
        try:
            if _any_visible(p, LOGGED_OUT_SELECTORS):
                return False
        except Exception:
            continue

    on_creator = False
    for p in targets:
        try:
            if "creator.douyin.com" in (p.url or ""):
                on_creator = True
                break
        except Exception:
            pass
    if on_creator and has_likely_douyin_auth_cookies(context):
        return True
    return False


def check_login(
    context: BrowserContext,
    page: Page,
    *,
    navigate: bool = True,
    landing_url: str | None = None,
) -> bool:
    """打开创作者站点某页（可选）并判断是否已登录。

    landing_url：navigate=True 时首次 goto 的地址，默认首页。发布视频流程可传
    CONTENT_UPLOAD_URL，与上传页入口合并为一次导航，避免先 home 再 upload 重复刷首页。
    """
    if navigate:
        target = (landing_url or "").strip() or CREATOR_HOME_URL
        page.goto(target, wait_until="domcontentloaded", timeout=60_000)
        human_wait(page, 1500, spread=0.28)
        try:
            page.wait_for_load_state("networkidle", timeout=20_000)
        except Exception:
            pass
    else:
        human_wait(page, 500, spread=0.35)
    return detect_logged_in(context, page)


def wait_for_login(
    context: BrowserContext,
    page: Page,
    timeout_sec: int = DEFAULT_LOGIN_WAIT_TIMEOUT_SEC,
    interval_sec: int = DEFAULT_POLL_INTERVAL_SEC,
) -> bool:
    """First poll navigates to home; later polls only check current page."""
    deadline = time.monotonic() + max(1, timeout_sec)
    first = True
    while time.monotonic() < deadline:
        ok = check_login(context, page, navigate=first)
        first = False
        if ok:
            return True
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        sleep_s = min(float(interval_sec), remaining)
        page.wait_for_timeout(int(sleep_s * 1000))
    return False


def open_creator_for_login(page: Page) -> None:
    """Navigate to creator home for manual QR login."""
    page.goto(CREATOR_HOME_URL, wait_until="domcontentloaded", timeout=60_000)
    human_wait(page, 1000, spread=0.3)
