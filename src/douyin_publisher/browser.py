"""Launch Playwright with a persistent user data directory (login survives restarts)."""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Generator

from playwright.sync_api import BrowserContext, Playwright, sync_playwright

from douyin_publisher.config import profile_dir


def create_persistent_context(pw: Playwright, user_data_dir: Path) -> BrowserContext:
    """
    Launch Chromium persistent context (same options as CLI).

    Does not create ``user_data_dir``; the caller must ensure it exists
    (e.g. ``user_data_dir.mkdir(parents=True, exist_ok=True)``).
    """
    common = dict(
        user_data_dir=str(user_data_dir),
        headless=False,
        viewport={"width": 1440, "height": 960},
        args=[
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-dev-shm-usage",
        ],
    )
    try:
        return pw.chromium.launch_persistent_context(
            **common,
            channel="chrome",
        )
    except Exception:
        return pw.chromium.launch_persistent_context(**common)


@contextmanager
def persistent_browser(
    user_data_dir: Path | None = None,
) -> Generator[tuple[Playwright, BrowserContext], None, None]:
    """
    Yields (playwright, context). Caller must not close context before exiting block
    if they want normal cleanup; on failure you may choose to leave browser open by
    not using this context manager (CLI handles that separately).
    """
    path = user_data_dir or profile_dir()
    path.mkdir(parents=True, exist_ok=True)
    pw = sync_playwright().start()
    context = create_persistent_context(pw, path)
    try:
        yield pw, context
    finally:
        try:
            context.close()
        except Exception:
            pass
        try:
            pw.stop()
        except Exception:
            pass


def get_or_create_page(context: BrowserContext):
    """First page or new page."""
    if context.pages:
        return context.pages[0]
    return context.new_page()
