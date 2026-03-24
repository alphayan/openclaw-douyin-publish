"""Video upload page navigation, file upload, title/description, optional publish click."""

from __future__ import annotations

import time
from pathlib import Path

from playwright.sync_api import Page

from douyin_publisher.config import (
    CONTENT_UPLOAD_URL,
    CREATOR_HOME_URL,
    PUBLISH_RESULT_TIMEOUT_MS,
    TITLE_WAIT_TIMEOUT_MS,
    UPLOAD_PAGE_READY_TIMEOUT_MS,
)
from douyin_publisher.selectors import (
    CONFIRM_DIALOG_SELECTORS,
    DESCRIPTION_SELECTORS,
    DRAFT_DISMISS_SELECTORS,
    GUIDE_SKIP_SELECTORS,
    PUBLISH_BUTTON_SELECTORS,
    VIDEO_READY_SELECTORS,
    VIDEO_TAB_SELECTORS,
    VIDEO_TITLE_SELECTORS,
)


def _click_first_available(page: Page, selectors: list[str], timeout_ms: int = 5000) -> bool:
    for sel in selectors:
        try:
            root = page.locator(sel)
            if root.count() == 0:
                continue
            root.first.click(timeout=timeout_ms)
            return True
        except Exception:
            continue
    return False


def _any_visible(page: Page, selectors: list[str], timeout_per: int = 1200) -> bool:
    for sel in selectors:
        try:
            root = page.locator(sel)
            if root.count() == 0:
                continue
            if root.first.is_visible(timeout=timeout_per):
                return True
        except Exception:
            continue
    return False


def _wait_for_any_visible(page: Page, selectors: list[str], timeout_ms: int) -> bool:
    deadline = time.monotonic() + timeout_ms / 1000.0
    while time.monotonic() < deadline:
        if _any_visible(page, selectors, 400):
            return True
        page.wait_for_timeout(400)
    return False


def _is_video_publish_page(page: Page) -> bool:
    if _any_visible(
        page,
        [
            'input[type="file"][accept*="video"]',
            'input[type="file"][accept*=".mp4"]',
            'input[type="file"][accept*=".mov"]',
        ],
        800,
    ):
        return True
    return _any_visible(
        page,
        [
            'text="上传视频"',
            'text="添加视频"',
            'text="发布视频"',
            'text="选择封面"',
            'text="添加音乐"',
            'text="填写作品标题"',
            'button:has-text("上传视频")',
        ],
        800,
    )


def _set_input_files_video(page: Page, video_path: Path) -> bool:
    path_str = str(video_path.resolve())
    inputs = page.locator('input[type="file"]')
    count = inputs.count()
    for i in range(count):
        loc = inputs.nth(i)
        try:
            accept = (loc.get_attribute("accept") or "").lower()
            if not accept or "video" in accept or ".mp4" in accept or ".mov" in accept:
                loc.set_input_files(path_str)
                return True
        except Exception:
            continue
    for i in range(count):
        try:
            inputs.nth(i).set_input_files(path_str)
            return True
        except Exception:
            continue
    return False


def _fill_input_or_textarea(page: Page, selectors: list[str], value: str) -> bool:
    for sel in selectors:
        try:
            root = page.locator(sel)
            if root.count() == 0:
                continue
            loc = root.first
            loc.wait_for(state="visible", timeout=5000)
            loc.click(timeout=3000, force=True)
            loc.fill(value, timeout=5000, force=True)
            return True
        except Exception:
            continue
    return False


def _fill_contenteditable(page: Page, loc, value: str) -> bool:
    try:
        loc.click(force=True, timeout=5000)
        page.wait_for_timeout(200)
        mod = "Meta+A" if __import__("sys").platform == "darwin" else "Control+A"
        page.keyboard.press(mod)
        page.keyboard.press("Backspace")
        chunk = 120
        for i in range(0, len(value), chunk):
            part = value[i : i + chunk]
            loc.press_sequentially(part, timeout=min(120_000, max(15_000, len(part) * 100)), delay=4)
            page.wait_for_timeout(40)
        return True
    except Exception:
        return False


def _fill_description(page: Page, value: str) -> bool:
    for sel in DESCRIPTION_SELECTORS:
        try:
            root = page.locator(sel)
            if root.count() == 0:
                continue
            loc = root.first
            tag = loc.evaluate("el => el.tagName.toLowerCase()")
            editable = loc.evaluate("el => el.getAttribute('contenteditable') === 'true'")
            if tag in ("input", "textarea"):
                loc.wait_for(state="visible", timeout=5000)
                loc.click(timeout=3000, force=True)
                loc.fill(value, timeout=5000, force=True)
                return True
            if editable:
                if _fill_contenteditable(page, loc, value):
                    return True
        except Exception:
            continue
    return False


def open_video_publish_page(page: Page) -> None:
    """Navigate to upload center and switch to 发布视频 tab."""
    if _is_video_publish_page(page):
        return

    if "/content/upload" not in (page.url or ""):
        page.goto(CREATOR_HOME_URL, wait_until="domcontentloaded", timeout=60_000)
        page.wait_for_timeout(3000)
        page.goto(CONTENT_UPLOAD_URL, wait_until="domcontentloaded", timeout=60_000)
        page.wait_for_timeout(2000)
        cur = page.url or ""
        if "creator-micro/home" in cur or "creator-micro/login" in cur:
            raise RuntimeError(
                "访问上传页被重定向，可能未登录或风控。请先运行 login 完成登录。"
            )
    else:
        page.wait_for_timeout(1500)

    _click_first_available(page, DRAFT_DISMISS_SELECTORS, 3000)
    page.wait_for_timeout(500)

    clicked = False
    for _ in range(3):
        if _click_first_available(page, VIDEO_TAB_SELECTORS, 8000):
            clicked = True
            break
        page.wait_for_timeout(1500)

    if not clicked:
        if not _wait_for_any_visible(page, VIDEO_READY_SELECTORS, UPLOAD_PAGE_READY_TIMEOUT_MS):
            _click_first_available(page, GUIDE_SKIP_SELECTORS, 5000)
            page.wait_for_timeout(2000)
            if not _wait_for_any_visible(page, VIDEO_READY_SELECTORS, 15_000):
                raise RuntimeError("视频发布页未就绪（找不到上传控件）")
    else:
        page.wait_for_timeout(800)
        if not _wait_for_any_visible(page, VIDEO_READY_SELECTORS, UPLOAD_PAGE_READY_TIMEOUT_MS):
            _click_first_available(page, GUIDE_SKIP_SELECTORS, 5000)
            page.wait_for_timeout(2000)
            if not _wait_for_any_visible(page, VIDEO_READY_SELECTORS, 15_000):
                raise RuntimeError("视频发布页未就绪")


def publish_video(
    page: Page,
    video_path: Path,
    title: str,
    description: str,
    *,
    fill_only: bool = True,
) -> None:
    """Upload video, fill title (max 30 chars) and description (max 1000). Optionally click publish."""
    path = Path(video_path)
    if not path.is_file():
        raise FileNotFoundError(f"视频文件不存在: {path}")

    title_s = (title or "").strip()[:30]
    desc_s = (description or "").strip()[:1000]
    if not title_s:
        raise ValueError("标题不能为空")
    if not desc_s:
        raise ValueError("简介不能为空")

    open_video_publish_page(page)

    if not _set_input_files_video(page, path):
        raise RuntimeError("未找到视频上传控件")

    if not _wait_for_any_visible(page, VIDEO_TITLE_SELECTORS, TITLE_WAIT_TIMEOUT_MS):
        page.wait_for_timeout(1500)

    if not _fill_input_or_textarea(page, VIDEO_TITLE_SELECTORS, title_s):
        raise RuntimeError(f"标题填写失败，当前 URL: {page.url}")

    if not _fill_description(page, desc_s):
        # best-effort second pass with generic textarea
        if not _fill_input_or_textarea(page, ["textarea", '[contenteditable="true"]'], desc_s):
            raise RuntimeError("简介填写失败")

    if fill_only:
        return

    _click_publish_with_confirm(page)


def _click_publish_with_confirm(page: Page) -> None:
    _wait_for_any_visible(page, PUBLISH_BUTTON_SELECTORS, 15_000)
    if not _click_publish_candidate(page):
        raise RuntimeError("未找到或无法点击发布按钮")

    page.wait_for_timeout(1000)
    _click_first_available(page, CONFIRM_DIALOG_SELECTORS, 5000)
    page.wait_for_timeout(800)

    if not _wait_publish_signal(page, PUBLISH_RESULT_TIMEOUT_MS):
        raise RuntimeError("已点击发布，但未检测到完成信号（请人工确认页面状态）")


def _click_publish_candidate(page: Page) -> bool:
    for sel in PUBLISH_BUTTON_SELECTORS:
        loc = page.locator(sel)
        try:
            n = min(loc.count(), 3)
        except Exception:
            continue
        for i in range(n):
            cand = loc.nth(i)
            try:
                if not cand.is_visible(timeout=1200):
                    continue
                if not cand.is_enabled():
                    continue
                cand.scroll_into_view_if_needed()
                try:
                    cand.click(timeout=1800, trial=True)
                except Exception:
                    pass
                cand.click(timeout=4000)
                return True
            except Exception:
                handle = cand.element_handle()
                if handle:
                    try:
                        handle.evaluate("el => el.click()")
                        return True
                    except Exception:
                        pass
    return False


def _wait_publish_signal(page: Page, timeout_ms: int) -> bool:
    success_sels = [
        'text=/发布成功|发布完成|提交成功|审核中|已提交/',
        'text="作品管理"',
        'a:has-text("作品管理")',
    ]
    deadline = time.monotonic() + timeout_ms / 1000.0
    while time.monotonic() < deadline:
        url = page.url or ""
        if "/content/upload" not in url:
            for sel in success_sels:
                try:
                    r = page.locator(sel)
                    if r.count() and r.first.is_visible(timeout=400):
                        return True
                except Exception:
                    continue
            return False
        for sel in success_sels:
            try:
                r = page.locator(sel)
                if r.count() and r.first.is_visible(timeout=400):
                    return True
            except Exception:
                continue
        page.wait_for_timeout(1000)
    return False
