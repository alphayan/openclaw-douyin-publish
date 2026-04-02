"""Launch Playwright with a persistent user data directory, or attach to Chrome over CDP (7222)."""

from __future__ import annotations

import os
import platform
import shutil
import socket
import subprocess
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Generator

from playwright.sync_api import Browser, BrowserContext, Playwright, sync_playwright

from douyin_publisher.config import CREATOR_HOME_URL, cdp_profile_dir, profile_dir

_WIN_CREATE_NEW_PROCESS_GROUP = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
_WIN_DETACHED_PROCESS = getattr(subprocess, "DETACHED_PROCESS", 0x00000008)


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


def tcp_port_listening(port: int, host: str = "127.0.0.1", timeout_sec: float = 0.4) -> bool:
    """Return True if something accepts TCP connections on host:port."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.settimeout(timeout_sec)
        return sock.connect_ex((host, port)) == 0
    except OSError:
        return False
    finally:
        sock.close()


def _find_chrome_executable() -> str | None:
    chrome_bin = os.environ.get("CHROME_BIN", "").strip()
    if chrome_bin and Path(chrome_bin).is_file():
        return chrome_bin

    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        p = shutil.which(name)
        if p:
            return p

    if platform.system() == "Darwin":
        mac = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
        if mac.is_file():
            return str(mac)
        mac_c = Path("/Applications/Chromium.app/Contents/MacOS/Chromium")
        if mac_c.is_file():
            return str(mac_c)

    if platform.system() == "Windows":
        try:
            import winreg
        except ImportError:
            winreg = None  # type: ignore[assignment]
        if winreg is not None:
            for reg_path in (
                r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe",
            ):
                for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
                    try:
                        with winreg.OpenKey(hive, reg_path) as key:
                            val, _ = winreg.QueryValueEx(key, "")
                            if val and Path(val).is_file():
                                return str(val)
                    except OSError:
                        continue
        for env_var in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
            base = os.environ.get(env_var, "")
            if not base:
                continue
            # 使用正斜杠：Path 在 Windows 上同样合法，在 POSIX 上可避免反斜杠被视为单段文件名
            for rel in (
                "Google/Chrome/Application/chrome.exe",
                "Chromium/Application/chrome.exe",
            ):
                p = Path(base) / rel
                if p.is_file():
                    return str(p)

    return None


def _launch_chrome_with_cdp(port: int, user_data_dir: Path, start_url: str) -> None:
    user_data_dir.mkdir(parents=True, exist_ok=True)
    chrome = _find_chrome_executable()
    if not chrome:
        raise RuntimeError(
            "未找到 Chrome。请安装 Google Chrome 或设置环境变量 CHROME_BIN。"
        )
    system = platform.system()
    if system == "Darwin" and "Google Chrome.app" in chrome:
        subprocess.Popen(
            [
                "open",
                "-na",
                "Google Chrome",
                "--args",
                f"--remote-debugging-port={port}",
                f"--user-data-dir={user_data_dir}",
                "--no-first-run",
                "--no-default-browser-check",
                "--disable-dev-shm-usage",
                "--start-maximized",
                start_url,
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return
    if system == "Darwin" and "Chromium.app" in chrome:
        subprocess.Popen(
            [
                "open",
                "-na",
                "Chromium",
                "--args",
                f"--remote-debugging-port={port}",
                f"--user-data-dir={user_data_dir}",
                "--no-first-run",
                "--no-default-browser-check",
                "--disable-dev-shm-usage",
                "--start-maximized",
                start_url,
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return

    if system == "Windows":
        subprocess.Popen(
            [
                chrome,
                f"--remote-debugging-port={port}",
                f"--user-data-dir={user_data_dir}",
                "--no-first-run",
                "--no-default-browser-check",
                "--start-maximized",
                start_url,
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=_WIN_CREATE_NEW_PROCESS_GROUP | _WIN_DETACHED_PROCESS,
        )
        return

    subprocess.Popen(
        [
            chrome,
            f"--remote-debugging-port={port}",
            f"--user-data-dir={user_data_dir}",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-dev-shm-usage",
            "--start-maximized",
            start_url,
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def ensure_chrome_cdp_listening(
    port: int,
    user_data_dir: Path,
    *,
    start_url: str | None = None,
    wait_sec: int = 35,
) -> None:
    """若 port 未监听，则拉起带 remote-debugging-port 的 Chrome 并轮询直至可连。"""
    if tcp_port_listening(port):
        return
    url = start_url or CREATOR_HOME_URL
    _launch_chrome_with_cdp(port, user_data_dir, url)
    deadline = time.monotonic() + wait_sec
    while time.monotonic() < deadline:
        if tcp_port_listening(port):
            return
        time.sleep(1)
    raise RuntimeError(
        f"已尝试启动 Chrome，但 {wait_sec}s 内端口 {port} 仍未监听。"
        "请手动执行本机 launch-chrome 或检查端口占用。"
    )


def _cdp_default_context(browser: Browser) -> BrowserContext:
    if browser.contexts:
        return browser.contexts[0]
    return browser.new_context()


@contextmanager
def cdp_browser(
    port: int,
    user_data_dir_for_launch: Path | None = None,
) -> Generator[tuple[Playwright, BrowserContext], None, None]:
    """
    连接 127.0.0.1:port 上已存在的 Chrome CDP；若未监听则用 user_data_dir 拉起再连。
    退出时仅断开 Playwright，不关闭用户 Chrome 进程。
    """
    prof = user_data_dir_for_launch or cdp_profile_dir()
    ensure_chrome_cdp_listening(port, prof)
    pw = sync_playwright().start()
    browser = pw.chromium.connect_over_cdp(f"http://127.0.0.1:{port}")
    try:
        context = _cdp_default_context(browser)
        yield pw, context
    finally:
        try:
            browser.close()
        except Exception:
            pass
        try:
            pw.stop()
        except Exception:
            pass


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


def get_or_create_page(context: BrowserContext, *, prefer_creator_host: bool = False):
    """First page or new page. CDP 下优先复用已打开的创作者标签页。"""
    if prefer_creator_host:
        for pg in context.pages:
            try:
                u = pg.url or ""
                if "creator.douyin.com" in u:
                    return pg
            except Exception:
                continue
    if context.pages:
        return context.pages[0]
    return context.new_page()
