"""Video upload page navigation, file upload, title/description, optional publish click."""

from __future__ import annotations

import random
import re
import sys
import time
from pathlib import Path

from playwright.sync_api import Locator, Page

from douyin_publisher.config import (
    CONTENT_UPLOAD_URL,
    PUBLISH_RESULT_TIMEOUT_MS,
    TITLE_WAIT_TIMEOUT_MS,
    UPLOAD_PAGE_READY_TIMEOUT_MS,
)
from douyin_publisher.humanize import (
    before_click_pause,
    human_mode_on,
    human_poll_wait,
    human_wait,
    maybe_think_pause,
    typing_between_chunk_ms,
    typing_char_delay_ms,
    typing_chunk_chars,
    typing_title_char_delay_ms,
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

# 简介同步与冷却上限（拟人化抖动见 humanize 模块）
_DESC_DOM_SYNC_TIMEOUT_MS = 48_000
_DESC_POST_SYNC_COOLDOWN_CAP_MS = 3600


def strip_hashtags_from_description(text: str) -> str:
    """去掉简介中的 #话题，只保留正文，避免 AI 误填话题及站内话题联想挡发布按钮。

    规则：删除半角/全角 ``#`` 后可选空白再接话题词（字母数字下划线、中文、点、连字符）。
    """
    t = (text or "").replace("\uff03", "#")
    t = re.sub(r"#[ \t]*[\w\u4e00-\u9fff.-]+", "", t)
    t = re.sub(r"(?m)\s*#\s*$", "", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    lines = []
    for ln in t.splitlines():
        ln = re.sub(r" {2,}", " ", ln.rstrip())
        lines.append(ln)
    return "\n".join(lines).strip()


def _click_first_available(page: Page, selectors: list[str], timeout_ms: int = 5000) -> bool:
    for sel in selectors:
        try:
            root = page.locator(sel)
            if root.count() == 0:
                continue
            before_click_pause(page)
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
        human_poll_wait(page, 400)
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
        human_poll_wait(page, 400)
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
        human_wait(page, 450, spread=0.35)


def _dismiss_topic_hashtag_popover(page: Page) -> None:
    """多个 # 话题输入后常弹出 Semi 联想列表，盖住底部「发布」；Escape + 失焦收起。"""
    for _ in range(4):
        try:
            page.keyboard.press("Escape")
        except Exception:
            break
        human_wait(page, 240, spread=0.32)
    _dismiss_semi_overlays(page)
    try:
        page.locator("body").click(position={"x": 32, "y": 120}, timeout=2000)
    except Exception:
        pass
    human_wait(page, 220, spread=0.35)
    try:
        page.keyboard.press("Escape")
    except Exception:
        pass
    human_wait(page, 180, spread=0.38)


def _stabilize_video_upload_panel(page: Page) -> None:
    """多次尝试：关遮罩、点「发布视频」Tab、点上传区，促使 file input 挂载。"""
    for _ in range(5):
        _dismiss_semi_overlays(page)
        _click_first_available(page, VIDEO_TAB_SELECTORS, 4000)
        human_wait(page, 600, spread=0.35)
        _click_first_available(page, VIDEO_READY_FALLBACK_SELECTORS, 3000)
        human_wait(page, 800, spread=0.32)
        if _any_video_file_input_in_dom(page):
            return
        _click_first_available(page, GUIDE_SKIP_SELECTORS, 2500)
        human_wait(page, 1000, spread=0.28)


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
            loc.scroll_into_view_if_needed(timeout=3000)
            before_click_pause(page)
            loc.click(timeout=3000, force=True)
            human_wait(page, 160, spread=0.42)
            loc.fill(value, timeout=5000, force=True)
            human_wait(page, 120, spread=0.4)
            return True
        except Exception:
            continue
    return False


def _human_type_into_field(
    page: Page,
    loc: Locator,
    value: str,
    *,
    title_like: bool,
) -> bool:
    """全选清空后 press_sequentially；title_like 时用更短的随机 burst（标题栏）。"""
    try:
        before_click_pause(page)
        loc.scroll_into_view_if_needed(timeout=3000)
        loc.click(force=True, timeout=5000)
        human_wait(page, 160 if title_like else 260, spread=0.38)
        mod = "Meta+A" if sys.platform == "darwin" else "Control+A"
        page.keyboard.press(mod)
        page.keyboard.press("Backspace")
        human_wait(page, 180, spread=0.4)
        i = 0
        n_val = len(value)
        while i < n_val:
            if title_like:
                remaining = n_val - i
                n = min(max(1, random.randint(2, 8)), remaining)
                delay = typing_title_char_delay_ms()
            else:
                n = typing_chunk_chars()
                n = min(n, n_val - i)
                delay = typing_char_delay_ms()
            part = value[i : i + n]
            loc.press_sequentially(
                part,
                timeout=min(180_000, max(20_000, len(part) * (delay + 10) * 3)),
                delay=delay,
            )
            i += n
            if i < n_val:
                between = (
                    random.randint(40, 220)
                    if title_like
                    else typing_between_chunk_ms()
                )
                human_wait(page, between, spread=0.3 if title_like else 0.28)
        human_wait(page, 220 if title_like else 320, spread=0.35)
        if "#" in value:
            for _ in range(3):
                try:
                    page.keyboard.press("Escape")
                except Exception:
                    break
                human_wait(page, 160, spread=0.35)
        return True
    except Exception:
        return False


def _fill_title_on_page(page: Page, title_s: str) -> bool:
    """标题：拟人模式下逐段输入，减少瞬时 fill；否则保持 fill。"""
    for sel in VIDEO_TITLE_SELECTORS:
        try:
            root = page.locator(sel)
            if root.count() == 0:
                continue
            loc = root.first
            loc.wait_for(state="visible", timeout=5000)
            loc.scroll_into_view_if_needed(timeout=3000)
            if human_mode_on():
                if _human_type_into_field(page, loc, title_s, title_like=True):
                    human_wait(page, 120, spread=0.38)
                    return True
            else:
                before_click_pause(page)
                loc.click(timeout=3000, force=True)
                human_wait(page, 160, spread=0.42)
                loc.fill(title_s, timeout=5000, force=True)
                human_wait(page, 120, spread=0.4)
                return True
        except Exception:
            continue
    return False


def _norm_compact(s: str) -> str:
    return "".join((s or "").split())


def _description_dom_matches_expected(got_raw: str, expected: str) -> bool:
    """简介是否已大致写入 DOM（去空白比较，容忍站点微调空格/换行）。"""
    exp = _norm_compact(expected)
    got = _norm_compact(got_raw or "")
    if not exp:
        return True
    if not got:
        return False
    if exp in got:
        return True
    if got in exp and len(got) >= len(exp) * 0.92:
        return True
    head = min(28, len(exp))
    if head and exp[:head] not in got:
        return False
    return len(got) >= max(head, int(len(exp) * 0.84))


def _first_visible_description_locator(page: Page) -> Locator | None:
    for sel in DESCRIPTION_SELECTORS:
        try:
            root = page.locator(sel)
            if root.count() == 0:
                continue
            loc = root.first
            if loc.is_visible(timeout=600):
                return loc
        except Exception:
            continue
    return None


def _read_description_text_from_locator(loc: Locator) -> str:
    try:
        return str(
            loc.evaluate(
                "el => (el.innerText || el.textContent || el.value || '').trim()",
            )
            or "",
        )
    except Exception:
        return ""


def _wait_description_synced_to_dom(page: Page, expected: str, timeout_ms: int) -> bool:
    deadline = time.monotonic() + timeout_ms / 1000.0
    while time.monotonic() < deadline:
        loc = _first_visible_description_locator(page)
        if loc is not None:
            got = _read_description_text_from_locator(loc)
            if _description_dom_matches_expected(got, expected):
                return True
        human_poll_wait(page, 420)
    return False


def _human_blur_description(page: Page) -> None:
    """失焦促使 React 等提交 state，并模拟人手切回标题区。"""
    loc = _first_visible_description_locator(page)
    if loc is not None:
        try:
            loc.press("Tab")
        except Exception:
            try:
                loc.evaluate("el => { el.blur(); }")
            except Exception:
                pass
    human_wait(page, 380, spread=0.32)
    for sel in VIDEO_TITLE_SELECTORS:
        try:
            root = page.locator(sel)
            if root.count() == 0:
                continue
            tloc = root.first
            if tloc.is_visible(timeout=800):
                before_click_pause(page)
                tloc.click(timeout=3000, force=True)
                human_wait(page, 280, spread=0.35)
                return
        except Exception:
            continue
    try:
        before_click_pause(page)
        page.locator("body").click(position={"x": 24, "y": 160}, timeout=2500)
    except Exception:
        pass
    human_wait(page, 200, spread=0.4)


def _human_settle_after_description(page: Page, desc_s: str) -> None:
    """简介填完后：失焦 → 轮询 DOM 已同步 → 再静候，避免未输完就点发布。"""
    _human_blur_description(page)
    if not _wait_description_synced_to_dom(page, desc_s, _DESC_DOM_SYNC_TIMEOUT_MS):
        raise RuntimeError(
            "简介在超时内未完全同步到页面（可能仍在输入或风控），请人工确认后重试",
        )
    cool = 520 + min(len(desc_s) * 5, _DESC_POST_SYNC_COOLDOWN_CAP_MS)
    human_wait(page, cool, spread=0.22)
    # 单个 #话题（如文末 #RSS）也会弹联想层挡发布按钮，不能只判断「多个 #」
    if "#" in desc_s:
        _dismiss_topic_hashtag_popover(page)


def _fill_contenteditable(page: Page, loc, value: str) -> bool:
    return _human_type_into_field(page, loc, value, title_like=False)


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
                loc.scroll_into_view_if_needed(timeout=3000)
                if human_mode_on():
                    if _human_type_into_field(page, loc, value, title_like=False):
                        human_wait(page, 130, spread=0.38)
                        return True
                    continue
                before_click_pause(page)
                loc.click(timeout=3000, force=True)
                human_wait(page, 150, spread=0.4)
                loc.fill(value, timeout=5000, force=True)
                human_wait(page, 130, spread=0.38)
                if "#" in value:
                    for _ in range(3):
                        try:
                            loc.press("Escape")
                        except Exception:
                            try:
                                page.keyboard.press("Escape")
                            except Exception:
                                break
                        human_wait(page, 160, spread=0.35)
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
        # 直接进上传中心，避免先刷 home 再跳转（与 check_login(..., landing_url=CONTENT_UPLOAD_URL) 配合只加载一次）
        page.goto(CONTENT_UPLOAD_URL, wait_until="domcontentloaded", timeout=60_000)
        human_wait(page, 2500, spread=0.28)
        cur = page.url or ""
        if "creator-micro/home" in cur or "creator-micro/login" in cur:
            raise RuntimeError(
                "访问上传页被重定向，可能未登录或风控。请先运行 login 完成登录。"
            )
    else:
        human_wait(page, 1500, spread=0.28)

    _click_first_available(page, DRAFT_DISMISS_SELECTORS, 3000)
    human_wait(page, 500, spread=0.4)

    for _ in range(3):
        if _click_first_available(page, VIDEO_TAB_SELECTORS, 8000):
            break
        human_wait(page, 1500, spread=0.3)

    human_wait(page, 1000, spread=0.28)

    if not _wait_until_video_file_input_in_dom(page, UPLOAD_PAGE_READY_TIMEOUT_MS):
        _stabilize_video_upload_panel(page)

    if not _wait_until_video_file_input_in_dom(page, 20_000):
        _click_first_available(page, GUIDE_SKIP_SELECTORS, 5000)
        human_wait(page, 2000, spread=0.28)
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
    desc_s = strip_hashtags_from_description(description or "")[:1000]
    if not title_s:
        raise ValueError("标题不能为空")
    if not desc_s:
        raise ValueError("简介不能为空（去掉 #话题 后无正文，请检查 --description）")

    open_video_publish_page(page)

    if not _set_input_files_video(page, path):
        raise RuntimeError("未找到视频上传控件")

    if not _wait_for_any_visible(page, VIDEO_TITLE_SELECTORS, TITLE_WAIT_TIMEOUT_MS):
        human_wait(page, 1500, spread=0.28)

    if not _fill_title_on_page(page, title_s):
        raise RuntimeError(f"标题填写失败，当前 URL: {page.url}")

    human_wait(page, 380, spread=0.35)

    if not _fill_description(page, desc_s):
        # best-effort second pass with generic textarea
        if not _fill_input_or_textarea(page, ["textarea", '[contenteditable="true"]'], desc_s):
            raise RuntimeError("简介填写失败")

    _human_settle_after_description(page, desc_s)

    if fill_only:
        return

    _click_publish_with_confirm(page)


def _click_publish_with_confirm(page: Page) -> None:
    maybe_think_pause(page, probability=0.08)
    _dismiss_topic_hashtag_popover(page)
    _wait_for_any_visible(page, PUBLISH_BUTTON_SELECTORS, 15_000)
    if not _click_publish_candidate(page):
        raise RuntimeError("未找到或无法点击发布按钮")

    human_wait(page, 1000, spread=0.3)
    _click_first_available(page, CONFIRM_DIALOG_SELECTORS, 5000)
    human_wait(page, 800, spread=0.32)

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


def _try_click_locator_bottom_prefer(page: Page, loc: Locator, max_n: int = 16) -> bool:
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
        before_click_pause(page)
        cand.scroll_into_view_if_needed()
        cand.click(timeout=5000)
        return True
    except Exception:
        handle = cand.element_handle()
        if handle:
            try:
                before_click_pause(page)
                handle.evaluate("el => el.click()")
                return True
            except Exception:
                pass
    return False


def _try_click_selector_bottom_prefer(page: Page, sel: str, max_n: int = 16) -> bool:
    """同一选择器命中多个时，优先点视觉上最靠下的（主发布区多在底部）。"""
    return _try_click_locator_bottom_prefer(page, page.locator(sel), max_n=max_n)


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
        if _try_click_locator_bottom_prefer(page, loc, max_n=10):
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
        if _try_click_locator_bottom_prefer(page, loc, max_n=12):
            return True
    for pat in ("button.semi-button-primary", "button[class*='semi-button-primary']"):
        loc = page.locator(pat).filter(has_text=exact)
        if _try_click_locator_bottom_prefer(page, loc, max_n=12):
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
        before_click_pause(page)
        cand.scroll_into_view_if_needed()
        cand.click(timeout=5000)
        return True
    except Exception:
        handle = cand.element_handle()
        if handle:
            try:
                before_click_pause(page)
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
        page,
        page.locator("button").filter(has_text=exact),
        max_n=32,
    ):
        return True
    return False


def _url_suggests_publish_submitted(url: str) -> bool:
    """发布后常跳转到作品/内容管理；避免「已离开上传页但 toast 未出」被瞬时判败。"""
    u = url or ""
    if "/creator-micro/login" in u:
        return False
    markers = (
        "/content/manage",
        "/content/works",
        "/creator-micro/content/manage",
        "/creator-micro/content/works",
    )
    return any(m in u for m in markers)


def _wait_publish_signal(page: Page, timeout_ms: int) -> bool:
    success_sels = [
        'text=/发布成功|发布完成|提交成功|审核中|已提交|上传成功|已发布/',
        'text="作品管理"',
        'a:has-text("作品管理")',
    ]
    deadline = time.monotonic() + timeout_ms / 1000.0
    while time.monotonic() < deadline:
        url = page.url or ""
        for sel in success_sels:
            try:
                r = page.locator(sel)
                if r.count() and r.first.is_visible(timeout=800):
                    return True
            except Exception:
                continue
        # 旧逻辑在「已离开 /content/upload」时若未立刻匹配文案就 return False，导致实际上已发布仍抛错、CLI 退出码 1。
        if "/content/upload" not in url and _url_suggests_publish_submitted(url):
            return True
        human_wait(page, 1000, spread=0.22)
    return False
