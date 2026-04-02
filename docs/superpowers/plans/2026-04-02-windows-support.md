# Windows 平台适配 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 使 douyin-publisher-py 在 Windows 上正式可用——Chrome 能被发现和启动、进程正确分离、元数据和文档覆盖 Windows。

**Architecture:** 在 `browser.py` 的现有平台分支中增加 Windows 条件（Chrome 注册表/路径探测、`CREATE_NEW_PROCESS_GROUP | DETACHED_PROCESS` 进程分离）。更新 `SKILL.md` 元数据和 `README.md` 文档。不引入新模块。

**Tech Stack:** Python 3.10+, Playwright, `winreg`（标准库, Windows-only）, `subprocess` creationflags

**Spec:** `docs/superpowers/specs/2026-04-02-windows-support-design.md`

---

## File Structure

| 文件 | 动作 | 职责 |
|------|------|------|
| `src/douyin_publisher/browser.py` | 修改 | 增加 Windows Chrome 查找和启动逻辑 |
| `tests/test_browser_windows.py` | 新建 | Windows 平台逻辑的单元测试（mock `platform.system`） |
| `SKILL.md` | 修改 | `os` 列表加 `windows` |
| `README.md` | 修改 | 增加 Windows 安装和命令文档 |

---

### Task 1: 前置重构 — 将 `import shutil` 提至模块顶层

**Files:**
- Modify: `src/douyin_publisher/browser.py:1-15` (imports) and `:61` (function-local import)

**原因：** 当前 `import shutil` 在 `_find_chrome_executable()` 函数体内（第 61 行），导致测试时 `@patch("douyin_publisher.browser.shutil.which")` 无法拦截。将其提到模块顶层。

- [ ] **Step 1: 将 `import shutil` 从函数内移到 `browser.py` 顶部 import 区**

在 `browser.py` 顶部 `import socket` 之后加 `import shutil`，然后删除 `_find_chrome_executable()` 内的 `import shutil` 行。

- [ ] **Step 2: 运行现有测试确认无回归**

Run: `PYTHONPATH=src pytest tests/ -v --ignore=tests/e2e`
Expected: 全部 PASS

- [ ] **Step 3: 提交**

```bash
git add src/douyin_publisher/browser.py
git commit -m "refactor: move shutil import to module level in browser.py"
```

---

### Task 2: Windows Chrome 查找 — 测试

**Files:**
- Create: `tests/test_browser_windows.py`

- [ ] **Step 4: 编写 `_find_chrome_executable()` Windows 分支的 failing test**

在 `tests/test_browser_windows.py` 中编写测试。测试思路：mock `platform.system` 返回 `"Windows"`，mock `shutil.which`（现在是模块级属性，可被 patch）、mock `winreg` 和 `os.environ`，验证各查找路径的优先级。

```python
"""Tests for Windows Chrome discovery and launch in browser.py."""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest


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
```

- [ ] **Step 5: 运行测试确认 fail**

Run: `PYTHONPATH=src pytest tests/test_browser_windows.py -v`
Expected: FAIL — 当前代码无 Windows 分支，mock `platform.system` 为 `"Windows"` 后跳过 macOS 路径，直接返回 None（注册表路径测试将 fail）。

---

### Task 3: Windows Chrome 查找 — 实现

**Files:**
- Modify: `src/douyin_publisher/browser.py:57-73` (`_find_chrome_executable`)

- [ ] **Step 6: 在 `_find_chrome_executable()` 中增加 Windows 分支**

当前函数结构：

```
def _find_chrome_executable() -> str | None:
    # 1. CHROME_BIN env
    # 2. shutil.which() for linux names
    # 3. macOS .app paths
    return None
```

在 `macOS .app` 检查之后、`return None` 之前插入：

```python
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
            for rel in (
                r"Google\Chrome\Application\chrome.exe",
                r"Chromium\Application\chrome.exe",
            ):
                p = Path(base) / rel
                if p.is_file():
                    return str(p)
```

- [ ] **Step 7: 运行测试确认 pass**

Run: `PYTHONPATH=src pytest tests/test_browser_windows.py -v`
Expected: 全部 PASS

- [ ] **Step 8: 提交**

```bash
git add src/douyin_publisher/browser.py tests/test_browser_windows.py
git commit -m "feat: add Windows Chrome discovery via registry and common paths"
```

---

### Task 4: Windows Chrome 启动 — 测试与实现

**Files:**
- Modify: `src/douyin_publisher/browser.py:76-136` (`_launch_chrome_with_cdp`)
- Modify: `tests/test_browser_windows.py`

- [ ] **Step 9: 在 `tests/test_browser_windows.py` 增加启动测试**

注意：`subprocess.CREATE_NEW_PROCESS_GROUP`（`0x200`）和 `subprocess.DETACHED_PROCESS`（`0x8`）仅在 Windows 的 `subprocess` 模块上存在。测试中用整型常量做断言，避免在 Unix 上 `AttributeError`。

```python
_WIN_CREATE_NEW_PROCESS_GROUP = 0x00000200
_WIN_DETACHED_PROCESS = 0x00000008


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
    flags = call_kwargs.kwargs.get("creationflags") or call_kwargs[1].get("creationflags", 0)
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
```

- [ ] **Step 10: 运行测试确认 fail**

Run: `PYTHONPATH=src pytest tests/test_browser_windows.py::test_launch_chrome_windows_creationflags -v`
Expected: FAIL — 当前无 Windows 分支

- [ ] **Step 11: 在 `_launch_chrome_with_cdp()` 中增加 Windows 分支**

在两个 `if system == "Darwin"` 分支之后、通用 Linux `subprocess.Popen` 之前插入。

注意：使用 `getattr` 取 `creationflags` 常量，使代码在非 Windows 环境上不会因 `AttributeError` 而无法 import 模块（尽管分支仅在 `system == "Windows"` 时进入，但测试 mock `platform.system` 后仍会执行到这里）。

先在 `browser.py` 模块级（import 区下方）定义：

```python
_WIN_CREATE_NEW_PROCESS_GROUP = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200)
_WIN_DETACHED_PROCESS = getattr(subprocess, "DETACHED_PROCESS", 0x00000008)
```

然后在 `_launch_chrome_with_cdp()` 中插入：

```python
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
```

- [ ] **Step 12: 运行全部 Windows 测试确认 pass**

Run: `PYTHONPATH=src pytest tests/test_browser_windows.py -v`
Expected: 全部 PASS

- [ ] **Step 13: 运行原有测试确认无回归**

Run: `PYTHONPATH=src pytest tests/ -v --ignore=tests/e2e`
Expected: 全部 PASS（原有测试不受影响）

- [ ] **Step 14: 提交**

```bash
git add src/douyin_publisher/browser.py tests/test_browser_windows.py
git commit -m "feat: add Windows Chrome launch with process detachment"
```

---

### Task 5: SKILL.md 元数据更新

**Files:**
- Modify: `SKILL.md:7-9`

- [ ] **Step 15: 在 `SKILL.md` 的 `os` 列表加入 `windows`**

将：

```yaml
    os:
      - darwin
      - linux
```

改为：

```yaml
    os:
      - darwin
      - linux
      - windows
```

- [ ] **Step 16: 运行 skill contract 测试确认不破坏**

Run: `PYTHONPATH=src pytest tests/test_skill_contract.py -v`
Expected: PASS

- [ ] **Step 17: 提交**

```bash
git add SKILL.md
git commit -m "feat: add windows to SKILL.md supported OS list"
```

---

### Task 6: README.md Windows 文档

**Files:**
- Modify: `README.md`

- [ ] **Step 18: 在「快速开始」安装步骤后增加 Windows PowerShell 折叠段**

在现有 bash 代码块（`source .venv/bin/activate` 等）之后、「单机验证」行之前，插入：

````markdown
<details>
<summary>Windows (PowerShell)</summary>

```powershell
cd C:\path\to\douyin
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
playwright install chromium
```

验证：`python -m douyin_publisher.cli check-login`

</details>
````

- [ ] **Step 19: 在「常用命令」段落后增加 Windows 命令对照折叠段**

在 `douyin-publish-py check-login` 代码块之后、`- \`login\`` 说明行之前，插入：

````markdown
<details>
<summary>Windows (PowerShell) 命令对照</summary>

```powershell
python -m douyin_publisher.cli check-login
python -m douyin_publisher.cli publish-video `
  --video "C:\绝对路径\video.mp4" --title "标题" --description "简介"

# 无人值守
$env:DOUYIN_PY_NO_PAUSE="1"
python -m douyin_publisher.cli publish-video `
  --video "C:\绝对路径\video.mp4" --title "标题" --description "简介" --auto-publish
```

</details>
````

- [ ] **Step 20: 在环境变量表格前增加 Windows 提示**

在 `## 环境变量` 标题之后、表格之前，插入一行：

```markdown
> **Windows PowerShell** 设置环境变量：`$env:VAR="值"`；CMD 下：`set VAR=值`。
```

- [ ] **Step 21: 提交**

```bash
git add README.md
git commit -m "docs: add Windows installation and usage instructions to README"
```

---

### Task 7: 最终验证

- [ ] **Step 22: 运行全部测试**

Run: `PYTHONPATH=src pytest tests/ -v --ignore=tests/e2e`
Expected: 全部 PASS

- [ ] **Step 23: 检查 lint（如有 linter 配置）**

Run: `PYTHONPATH=src python -m py_compile src/douyin_publisher/browser.py`
Expected: 无报错

- [ ] **Step 24: 最终整理提交（如有遗漏）**

```bash
git status
# 确认无未提交改动
```
