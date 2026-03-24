"""Video upload page navigation, file upload, title/description, optional publish click."""

from __future__ import annotations

import re
import time
from pathlib import Path

from playwright.sync_api import Locator, Page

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
    PUBLISH_PRIORITY_SELECTORS,
    VIDEO_FILE_INPUT_SELECTORS,
    VIDEO_READY_FALLBACK_SELECTORS,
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


def _any_video_file_input_in_dom(page: Page) -> bool:
    """file input 常为隐藏元素，不能用 is_visible；只要在 DOM 且 accept 像视频即可。"""
    for sel in VIDEO_FILE_INPUT_SELECTORS:
        try:
            if page.locator(sel).count() > 0:
                return True
        except Exception:
            continue
    try:
        inputs = page.locator('input[type="file"]')
        n = inputs.count()
        for i in range(n):
            loc = inputs.nth(i)
            try:
                acc = (loc.get_attribute("accept") or "").lower()
            except Exception:
                continue
            if not acc or "video" in acc or ".mp4" in acc or ".mov" in acc:
                return True
    except Exception:
        pass
    return False


def _wait_until_video_file_input_in_dom(page: Page, timeout_ms: int) -> bool:
    deadline = time.monotonic() + timeout_ms / 1000.0
    while time.monotonic() < deadline:
        if _any_video_file_input_in_dom(page):
            return True
        page.wait_for_timeout(400)
    return False


def _is_video_publish_page(page: Page) -> bool:
    """仅在已出现视频用 file input 时认为已在发布页（避免 Tab「发布视频」误报）。"""
    return _any_video_file_input_in_dom(page)


def _dismiss_semi_overlays(page: Page) -> None:
    """关闭 Semi 侧栏遮罩，避免挡住点击。"""
    for _ in range(4):
        try:
            mask = page.locator(".semi-sidesheet-mask").first
            if mask.count() == 0 or not mask.is_visible(timeout=400):
                return
        except Exception:
            return
        try:
            page.keyboard.press("Escape")
        except Exception:
            break
        page.wait_for_timeout(450)


def _stabilize_video_upload_panel(page: Page) -> None:
    """多次尝试：关遮罩、点「发布视频」Tab、点上传区，促使 file input 挂载。"""
    for _ in range(5):
        _dismiss_semi_overlays(page)
        _click_first_available(page, VIDEO_TAB_SELECTORS, 4000)
        page.wait_for_timeout(600)
        _click_first_available(page, VIDEO_READY_FALLBACK_SELECTORS, 3000)
        page.wait_for_timeout(800)
        if _any_video_file_input_in_dom(page):
            return
        _click_first_available(page, GUIDE_SKIP_SELECTORS, 2500)
        page.wait_for_timeout(1000)


def _set_input_files_video(page: Page, video_path: Path) -> bool:
    path_str = str(video_path.resolve())
    timeout_ms = 60_000

    # 勿用「发布视频」作 XPath 锚点，易与顶部 Tab 混淆
    for label in ("上传视频", "添加视频"):
        for depth in (1, 2, 3, 4):
            xpath = (
                f'xpath=//*[contains(normalize-space(.), "{label}")]'
                f"/ancestor::div[{depth}]//input[@type=\"file\"]"
            )
            try:
                loc = page.locator(xpath).first
                if loc.count() == 0:
                    continue
                loc.set_input_files(path_str, timeout=timeout_ms)
                return True
            except Exception:
                continue

    inputs = page.locator('input[type="file"]')
    count = inputs.count()
    for i in range(count):
        loc = inputs.nth(i)
        try:
            accept = (loc.get_attribute("accept") or "").lower()
            if not accept or "video" in accept or ".mp4" in accept or ".mov" in accept:
                loc.set_input_files(path_str, timeout=timeout_ms)
                return True
        except Exception:
            continue
    for i in range(count):
        try:
            inputs.nth(i).set_input_files(path_str, timeout=timeout_ms)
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

    for _ in range(3):
        if _click_first_available(page, VIDEO_TAB_SELECTORS, 8000):
            break
        page.wait_for_timeout(1500)

    page.wait_for_timeout(1000)

    if not _wait_until_video_file_input_in_dom(page, UPLOAD_PAGE_READY_TIMEOUT_MS):
        _stabilize_video_upload_panel(page)

    if not _wait_until_video_file_input_in_dom(page, 20_000):
        _click_first_available(page, GUIDE_SKIP_SELECTORS, 5000)
        page.wait_for_timeout(2000)
        _stabilize_video_upload_panel(page)

    if not _wait_until_video_file_input_in_dom(page, UPLOAD_PAGE_READY_TIMEOUT_MS):
        raise RuntimeError("视频发布页未就绪（DOM 内无视频 file input，请确认已切到「发布视频」）")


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


def _skip_publish_misclick(inner: str) -> bool:
    """:has-text('发布') 会子串匹配「高清发布」等，点击前排除。"""
    t = "".join((inner or "").split())
    if "高清" in t:
        return True
    if t in ("发布视频", "发布图文", "发布文章", "发布全景视频", "高清发布"):
        return True
    return False


def _try_click_locator_bottom_prefer(loc: Locator, max_n: int = 16) -> bool:
    """对已有 Locator（如 filter 后的）按垂直位置选最靠下的可点元素。"""
    try:
        n = min(loc.count(), max_n)
    except Exception:
        return False
    best_i = -1
    best_bottom = -1.0
    for i in range(n):
        cand = loc.nth(i)
        try:
            if not cand.is_visible(timeout=900):
                continue
            if not cand.is_enabled():
                continue
            raw = cand.inner_text(timeout=500) or ""
            if _skip_publish_misclick(raw):
                continue
            box = cand.bounding_box()
            if not box:
                continue
            if box["y"] < 64:
                continue
            bottom = box["y"] + box["height"]
            if bottom > best_bottom:
                best_bottom = bottom
                best_i = i
        except Exception:
            continue
    if best_i < 0:
        return False
    cand = loc.nth(best_i)
    try:
        cand.scroll_into_view_if_needed()
        cand.click(timeout=5000)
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


def _try_click_selector_bottom_prefer(page: Page, sel: str, max_n: int = 16) -> bool:
    """同一选择器命中多个时，优先点视觉上最靠下的（主发布区多在底部）。"""
    return _try_click_locator_bottom_prefer(page.locator(sel), max_n=max_n)


def _click_post_editor_bar_exact_publish(page: Page) -> bool:
    """
    视频发布编辑页（如 /content/post/video）：底部固定条「发布」。
    CDP 实测 class 含 ``button-*``、``primary-*``、``fixed-*``（CSS Modules 哈希会变，用子串）。
    """
    exact = re.compile(r"^\s*发布\s*$")
    for pat in (
        'button[class*="fixed-"]',
        'button[class*="primary-"][class*="fixed-"]',
        'button[class*="button-"][class*="primary-"][class*="fixed-"]',
    ):
        loc = page.locator(pat).filter(has_text=exact)
        if _try_click_locator_bottom_prefer(loc, max_n=10):
            return True
    return False


def _click_douyin_master_exact_publish(page: Page) -> bool:
    """
    抖音创作者 micro 前端：主色主按钮 class 含 douyin-creator-master-button-primary，
    最终发布常为文案恰好「发布」（与侧栏「高清发布」区分）。
    """
    exact = re.compile(r"^\s*发布\s*$")
    for pat in (
        "button.douyin-creator-master-button-primary",
        "button[class*='douyin-creator-master-button-primary']",
        "button[class*='douyin-creator-master-button']",
    ):
        loc = page.locator(pat).filter(has_text=exact)
        if _try_click_locator_bottom_prefer(loc, max_n=12):
            return True
    for pat in ("button.semi-button-primary", "button[class*='semi-button-primary']"):
        loc = page.locator(pat).filter(has_text=exact)
        if _try_click_locator_bottom_prefer(loc, max_n=12):
            return True
    return False


def _click_bottom_most_exact_publish(page: Page) -> bool:
    """兜底：所有可见 button 中文案去空白后恰好为「发布」的，取最靠下的再点。"""
    loc = page.locator("button:has-text('发布')")
    try:
        n = min(loc.count(), 48)
    except Exception:
        return False
    best_i = -1
    best_bottom = -1.0
    for i in range(n):
        cand = loc.nth(i)
        try:
            if not cand.is_visible(timeout=500):
                continue
            if not cand.is_enabled():
                continue
            raw = cand.inner_text(timeout=600) or ""
            if _skip_publish_misclick(raw):
                continue
            compact = "".join(raw.split())
            if compact != "发布":
                continue
            box = cand.bounding_box()
            if not box or box["y"] < 64:
                continue
            bottom = box["y"] + box["height"]
            if bottom > best_bottom:
                best_bottom = bottom
                best_i = i
        except Exception:
            continue
    if best_i < 0:
        return False
    cand = loc.nth(best_i)
    try:
        cand.scroll_into_view_if_needed()
        cand.click(timeout=5000)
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


def _click_publish_candidate(page: Page) -> bool:
    if _click_post_editor_bar_exact_publish(page):
        return True
    if _click_douyin_master_exact_publish(page):
        return True
    for sel in PUBLISH_PRIORITY_SELECTORS:
        if _try_click_selector_bottom_prefer(page, sel):
            return True
    if _click_bottom_most_exact_publish(page):
        return True
    exact = re.compile(r"^\s*发布\s*$")
    if _try_click_locator_bottom_prefer(
        page.locator("button").filter(has_text=exact),
        max_n=32,
    ):
        return True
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
