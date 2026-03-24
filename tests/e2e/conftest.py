"""Douyin E2E: env gates, session browser, optional trace and failure screenshots."""

from __future__ import annotations

import os
import re
import sys
from pathlib import Path

import pytest
from playwright.sync_api import sync_playwright

from douyin_publisher.browser import create_persistent_context, get_or_create_page
from douyin_publisher.config import DEFAULT_LOGIN_WAIT_TIMEOUT_SEC, DEFAULT_POLL_INTERVAL_SEC
from douyin_publisher.login import check_login, open_creator_for_login, wait_for_login


def pytest_runtest_setup(item: pytest.Item) -> None:
    if not item.get_closest_marker("e2e_douyin"):
        return
    if os.environ.get("DOUYIN_E2E") != "1":
        pytest.skip("Set DOUYIN_E2E=1 to run Douyin E2E")
    if not os.environ.get("DOUYIN_PY_NO_PAUSE"):
        pytest.skip("Set DOUYIN_PY_NO_PAUSE=1 for non-interactive E2E")
    if not os.environ.get("DOUYIN_E2E_PROFILE_DIR"):
        pytest.skip("Set DOUYIN_E2E_PROFILE_DIR to an isolated user-data directory")
    name = getattr(item, "name", "")
    # Optional CLI subprocess smoke (no Playwright session).
    if name == "test_e2e_cli_check_login_smoke":
        if os.environ.get("DOUYIN_E2E_CLI_SMOKE") != "1":
            pytest.skip("Set DOUYIN_E2E_CLI_SMOKE=1 to run CLI check-login subprocess smoke")
        return

    # Skip upload E2E before session-scoped browser starts (avoid useless login + launch).
    if name == "test_e2e_publish_video_fill_only":
        if not os.environ.get("DOUYIN_E2E_VIDEO", "").strip():
            pytest.skip("Set DOUYIN_E2E_VIDEO to a small mp4 path for upload E2E")
        return

    if name == "test_e2e_publish_auto_publish":
        if os.environ.get("DOUYIN_E2E_AUTO_PUBLISH") != "1":
            pytest.skip(
                "Set DOUYIN_E2E_AUTO_PUBLISH=1 (小号 + 专用 profile) for auto-publish E2E"
            )
        if not os.environ.get("DOUYIN_E2E_VIDEO", "").strip():
            pytest.skip("Set DOUYIN_E2E_VIDEO to a small mp4 path for auto-publish E2E")
        return


def _safe_nodeid(nodeid: str) -> str:
    return re.sub(r"[^\w\-.]+", "_", nodeid)[:200]


@pytest.fixture(scope="session")
def douyin_e2e_session() -> dict:
    """One persistent context per session; login per DOUYIN_E2E_LOGIN_MODE."""
    profile = Path(os.environ["DOUYIN_E2E_PROFILE_DIR"]).expanduser().resolve()
    profile.mkdir(parents=True, exist_ok=True)

    mode = (os.environ.get("DOUYIN_E2E_LOGIN_MODE") or "saved").strip().lower()
    if mode not in ("saved", "interactive"):
        pytest.fail(
            f"Invalid DOUYIN_E2E_LOGIN_MODE={mode!r}; use 'saved' or 'interactive'"
        )

    timeout_sec = int(
        os.environ.get(
            "DOUYIN_E2E_LOGIN_TIMEOUT_SEC", str(DEFAULT_LOGIN_WAIT_TIMEOUT_SEC)
        )
    )

    artifacts_dir = os.environ.get("DOUYIN_E2E_ARTIFACTS_DIR", "").strip()
    trace_on = os.environ.get("DOUYIN_E2E_TRACE") == "1"
    art_path = Path(artifacts_dir) if artifacts_dir else None
    if trace_on and art_path is not None:
        art_path.mkdir(parents=True, exist_ok=True)

    pw = sync_playwright().start()
    context = create_persistent_context(pw, profile)
    if trace_on and art_path is not None:
        context.tracing.start(screenshots=True, snapshots=True)

    page = get_or_create_page(context)
    try:
        if mode == "saved":
            if not check_login(context, page, navigate=True):
                pytest.fail(
                    "未登录。请先对 DOUYIN_E2E_PROFILE_DIR 执行（E2E 为独立 Playwright profile，需 legacy）: "
                    f"{sys.executable} -m douyin_publisher.cli --legacy-profile login --profile {profile}"
                )
        else:
            open_creator_for_login(page)
            if not wait_for_login(
                context,
                page,
                timeout_sec=timeout_sec,
                interval_sec=DEFAULT_POLL_INTERVAL_SEC,
            ):
                pytest.fail("等待登录超时（interactive 模式）")

        yield {"playwright": pw, "context": context, "page": page}
    finally:
        if trace_on and art_path is not None:
            try:
                context.tracing.stop(path=str(art_path / "e2e-trace.zip"))
            except Exception:
                pass
        try:
            context.close()
        except Exception:
            pass
        try:
            pw.stop()
        except Exception:
            pass


@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo) -> None:
    outcome = yield
    rep = outcome.get_result()
    if rep.when != "call" or rep.passed:
        return
    if not item.get_closest_marker("e2e_douyin"):
        return
    raw_dir = os.environ.get("DOUYIN_E2E_ARTIFACTS_DIR", "").strip()
    if not raw_dir:
        return
    funcargs = getattr(item, "funcargs", None) or {}
    sess = funcargs.get("douyin_e2e_session")
    if not sess or "page" not in sess:
        return
    page = sess["page"]
    art_path = Path(raw_dir)
    art_path.mkdir(parents=True, exist_ok=True)
    try:
        png = art_path / f"{_safe_nodeid(item.nodeid)}.png"
        page.screenshot(path=str(png), full_page=True)
    except Exception:
        pass
