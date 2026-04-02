"""Tests for Windows Chrome discovery and launch in browser.py."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

importlib.import_module("douyin_publisher.browser")
from unittest.mock import MagicMock, patch

import pytest

_WIN_CREATE_NEW_PROCESS_GROUP = 0x00000200
_WIN_DETACHED_PROCESS = 0x00000008


@pytest.fixture(autouse=True)
def _clear_chrome_bin(monkeypatch):
    monkeypatch.delenv("CHROME_BIN", raising=False)


def _make_winreg_mock(chrome_path: str | None = None):
    """Create a mock winreg module that returns chrome_path from App Paths query."""
    mock_winreg = MagicMock()
    mock_winreg.HKEY_LOCAL_MACHINE = 0x80000002
    mock_winreg.HKEY_CURRENT_USER = 0x80000001

    if chrome_path:
        mock_key = MagicMock()
        mock_key.__enter__ = MagicMock(return_value=mock_key)
        mock_key.__exit__ = MagicMock(return_value=False)
        mock_winreg.OpenKey.return_value = mock_key
        mock_winreg.QueryValueEx.return_value = (chrome_path, 1)
    else:
        mock_winreg.OpenKey.side_effect = OSError("not found")
    return mock_winreg


@patch("douyin_publisher.browser.platform.system", return_value="Windows")
@patch("douyin_publisher.browser.shutil.which", return_value=None)
def test_find_chrome_windows_registry(mock_which, mock_system, tmp_path):
    """Registry hit returns the registered path."""
    chrome_exe = tmp_path / "chrome.exe"
    chrome_exe.touch()

    mock_winreg = _make_winreg_mock(str(chrome_exe))
    with patch.dict(sys.modules, {"winreg": mock_winreg}):
        from douyin_publisher.browser import _find_chrome_executable

        result = _find_chrome_executable()

    assert result == str(chrome_exe)


@patch("douyin_publisher.browser.platform.system", return_value="Windows")
@patch("douyin_publisher.browser.shutil.which", return_value=None)
def test_find_chrome_windows_programfiles_fallback(mock_which, mock_system, tmp_path, monkeypatch):
    """When registry misses, fall back to PROGRAMFILES paths."""
    chrome_dir = tmp_path / "Google" / "Chrome" / "Application"
    chrome_dir.mkdir(parents=True)
    chrome_exe = chrome_dir / "chrome.exe"
    chrome_exe.touch()

    mock_winreg = _make_winreg_mock(None)
    monkeypatch.setenv("PROGRAMFILES", str(tmp_path))
    monkeypatch.delenv("PROGRAMFILES(X86)", raising=False)
    monkeypatch.delenv("LOCALAPPDATA", raising=False)

    with patch.dict(sys.modules, {"winreg": mock_winreg}):
        from douyin_publisher.browser import _find_chrome_executable

        result = _find_chrome_executable()

    assert result == str(chrome_exe)


@patch("douyin_publisher.browser.platform.system", return_value="Windows")
@patch("douyin_publisher.browser.shutil.which", return_value=None)
def test_find_chrome_windows_localappdata(mock_which, mock_system, tmp_path, monkeypatch):
    """LOCALAPPDATA fallback (user-level Chrome install)."""
    chrome_dir = tmp_path / "Google" / "Chrome" / "Application"
    chrome_dir.mkdir(parents=True)
    chrome_exe = chrome_dir / "chrome.exe"
    chrome_exe.touch()

    mock_winreg = _make_winreg_mock(None)
    monkeypatch.delenv("PROGRAMFILES", raising=False)
    monkeypatch.delenv("PROGRAMFILES(X86)", raising=False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))

    with patch.dict(sys.modules, {"winreg": mock_winreg}):
        from douyin_publisher.browser import _find_chrome_executable

        result = _find_chrome_executable()

    assert result == str(chrome_exe)


@patch("douyin_publisher.browser.platform.system", return_value="Windows")
@patch("douyin_publisher.browser.shutil.which", return_value=None)
def test_find_chrome_windows_none_when_missing(mock_which, mock_system, monkeypatch):
    """Returns None when Chrome is not found anywhere on Windows."""
    mock_winreg = _make_winreg_mock(None)
    monkeypatch.delenv("PROGRAMFILES", raising=False)
    monkeypatch.delenv("PROGRAMFILES(X86)", raising=False)
    monkeypatch.delenv("LOCALAPPDATA", raising=False)

    with patch.dict(sys.modules, {"winreg": mock_winreg}):
        from douyin_publisher.browser import _find_chrome_executable

        result = _find_chrome_executable()

    assert result is None


@patch("douyin_publisher.browser.platform.system", return_value="Windows")
@patch("douyin_publisher.browser._find_chrome_executable")
def test_launch_chrome_windows_creationflags(mock_find, mock_system, tmp_path):
    """Windows launch uses CREATE_NEW_PROCESS_GROUP | DETACHED_PROCESS."""
    mock_find.return_value = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
    user_dir = tmp_path / "profile"

    with patch("douyin_publisher.browser.subprocess.Popen") as mock_popen:
        from douyin_publisher.browser import _launch_chrome_with_cdp

        _launch_chrome_with_cdp(7222, user_dir, "https://example.com")

    mock_popen.assert_called_once()
    call_kwargs = mock_popen.call_args
    flags = call_kwargs.kwargs.get("creationflags") or (call_kwargs[1] or {}).get("creationflags", 0)
    assert flags & _WIN_CREATE_NEW_PROCESS_GROUP
    assert flags & _WIN_DETACHED_PROCESS
    cmd = call_kwargs.args[0] if call_kwargs.args else call_kwargs[0][0]
    assert "--disable-dev-shm-usage" not in cmd


@patch("douyin_publisher.browser.platform.system", return_value="Linux")
@patch("douyin_publisher.browser._find_chrome_executable")
def test_launch_chrome_linux_no_creationflags(mock_find, mock_system, tmp_path):
    """Linux launch does NOT set creationflags (Windows-only param)."""
    mock_find.return_value = "/usr/bin/google-chrome"
    user_dir = tmp_path / "profile"

    with patch("douyin_publisher.browser.subprocess.Popen") as mock_popen:
        from douyin_publisher.browser import _launch_chrome_with_cdp

        _launch_chrome_with_cdp(7222, user_dir, "https://example.com")

    mock_popen.assert_called_once()
    call_kwargs = mock_popen.call_args
    flags = call_kwargs.kwargs.get("creationflags", 0) if call_kwargs.kwargs else 0
    assert flags == 0
