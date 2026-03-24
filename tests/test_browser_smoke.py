"""
Playwright 浏览器自动化冒烟测试（不访问抖音，无需登录）。

验证本机已安装浏览器内核：首次请执行 `playwright install chromium`。
"""

from __future__ import annotations

import pytest
from playwright.sync_api import sync_playwright


@pytest.mark.browser
def test_playwright_headless_navigation() -> None:
    """启动 Chromium（无头）、打开页面、断言可见内容。"""
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        try:
            page = browser.new_page()
            page.goto("https://example.com", wait_until="domcontentloaded", timeout=30_000)
            assert "Example" in page.title()
            h1 = page.locator("h1").first
            assert h1.is_visible(timeout=5000)
            text = h1.inner_text()
            assert "Example" in text
        finally:
            browser.close()


@pytest.mark.browser
def test_persistent_context_opens_page(tmp_path) -> None:
    """与 CLI 相同：launch_persistent_context 能启动并导航（无头 + 临时 profile）。"""
    user_data = tmp_path / "pw-profile"
    user_data.mkdir()
    with sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            str(user_data),
            headless=True,
            viewport={"width": 1280, "height": 720},
        )
        try:
            page = context.pages[0] if context.pages else context.new_page()
            page.goto("https://example.com", wait_until="domcontentloaded", timeout=30_000)
            assert page.locator("h1").first.is_visible(timeout=5000)
        finally:
            context.close()
