"""拟人化节奏：随机等待与打字变化，降低固定间隔特征（非绕过风控承诺）。"""

from __future__ import annotations

import os
import random

from playwright.sync_api import Page


def human_mode_on() -> bool:
    """关闭：`DOUYIN_PY_HUMAN_MODE=off`（测试/CI 可关以提速）。"""
    v = os.environ.get("DOUYIN_PY_HUMAN_MODE", "on").strip().lower()
    return v not in ("0", "off", "false", "no", "fast")


def human_wait(page: Page, base_ms: int, *, spread: float = 0.38) -> None:
    """在 base 附近随机抖动；关闭人类模式时为固定 base_ms。"""
    if base_ms <= 0:
        return
    if not human_mode_on():
        page.wait_for_timeout(base_ms)
        return
    lo = max(1, int(base_ms * (1.0 - spread)))
    hi = max(lo, int(base_ms * (1.0 + spread)))
    page.wait_for_timeout(random.randint(lo, hi))


def human_poll_wait(page: Page, base_ms: int = 400) -> None:
    """轮询间隔略抖动，避免恒定 400ms 节拍。"""
    human_wait(page, base_ms, spread=0.42)


def typing_char_delay_ms() -> int:
    if not human_mode_on():
        return 18
    base = random.randint(11, 38)
    # 偶发「想一下」式长间隔，打破完全均匀的字节节奏
    if random.random() < 0.12:
        base += random.randint(45, 140)
    return min(base, 220)


def typing_title_char_delay_ms() -> int:
    """标题区更短、略快于简介，仍带抖动。"""
    if not human_mode_on():
        return 14
    base = random.randint(6, 28)
    if random.random() < 0.1:
        base += random.randint(35, 95)
    return min(base, 150)


def typing_chunk_chars() -> int:
    if not human_mode_on():
        return 72
    return random.randint(36, 92)


def typing_between_chunk_ms() -> int:
    if not human_mode_on():
        return 120
    return random.randint(85, 420)


def human_mouse_wander(page: Page) -> None:
    """点击前在视口内小幅移动指针，弱化「零轨迹直点」特征。"""
    if not human_mode_on():
        return
    try:
        vp = page.viewport_size
        if not vp or int(vp.get("width") or 0) < 120 or int(vp.get("height") or 0) < 120:
            return
        w, h = int(vp["width"]), int(vp["height"])
        cx, cy = w // 2, max(h // 3, 100)
        tx = max(32, min(w - 32, cx + random.randint(-w // 4, w // 4)))
        ty = max(72, min(h - 72, cy + random.randint(-h // 5, h // 5)))
        page.mouse.move(tx, ty, steps=random.randint(5, 14))
    except Exception:
        pass


def before_click_pause(page: Page) -> None:
    """点击前短停 + 微抖动，模拟视线移动。"""
    human_mouse_wander(page)
    if not human_mode_on():
        page.wait_for_timeout(45)
        return
    human_wait(page, random.randint(110, 340), spread=0.28)


def maybe_think_pause(page: Page, probability: float = 0.06) -> None:
    """小概率「想一下」，用于关键步骤前。"""
    if not human_mode_on() or random.random() >= probability:
        return
    human_wait(page, random.randint(650, 2400), spread=0.22)
