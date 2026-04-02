# Windows 平台适配设计

**日期：** 2026-04-02
**状态：** 已批准，待实施

## 背景

douyin-publisher-py 当前仅支持 macOS 和 Linux（`SKILL.md` 元数据 `os: [darwin, linux]`）。Windows 上存在以下不兼容点：

1. **Chrome 查找**：`_find_chrome_executable()` 仅搜索 macOS 路径和 Linux 二进制名，缺少 Windows 注册表和常见安装目录探测。
2. **Chrome 启动**：`_launch_chrome_with_cdp()` 仅对 macOS 做了 `open -na` 特化，Windows 下需要 `CREATE_NEW_PROCESS_GROUP | DETACHED_PROCESS` 使 Chrome 进程脱离 Python 进程树。
3. **元数据与文档**：`SKILL.md` 的 `os` 列表和 `README.md` 的命令示例均未覆盖 Windows。

其余模块已天然兼容：`pathlib` 处理路径分隔、`video_publish.py` 的 `Meta+A` / `Control+A` 已按 `sys.platform` 分支、`config.py` 的 `Path.home()` 在 Windows 上返回 `C:\Users\<user>`。

## 决策摘要

| 问题 | 决定 |
|------|------|
| 适配深度 | 正式支持：代码 + 文档 + 元数据全部覆盖 |
| Chrome 查找 | `CHROME_BIN` 优先 → 注册表 → 常见安装路径 fallback |
| 进程分离 | `CREATE_NEW_PROCESS_GROUP \| DETACHED_PROCESS` |
| Windows CI | 暂不添加 |

## 方案

就地修补 `browser.py`（方案 A）——在现有平台分支中增加 Windows 条件，不引入新模块。

## 改动明细

### 1. `src/douyin_publisher/browser.py` — Chrome 查找

在 `_find_chrome_executable()` 中，macOS 路径检查之后、`return None` 之前，增加 Windows 分支：

```python
if platform.system() == "Windows":
    import winreg
    # 注册表：Chrome 安装器标准注册位置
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

    # fallback：常见安装目录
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

**要点：**
- `winreg` 是 Python 标准库（仅 Windows 可用），`import` 放在条件内部。
- `LOCALAPPDATA` 覆盖用户级安装（非管理员安装 Chrome 的默认位置）。
- 现有 `shutil.which()` 调用保留，Windows 上通常找不到但无害。

### 2. `src/douyin_publisher/browser.py` — Chrome 启动

在 `_launch_chrome_with_cdp()` 中，macOS 分支之后、通用 Linux fallback 之前，增加 Windows 分支：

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
        creationflags=(
            subprocess.CREATE_NEW_PROCESS_GROUP
            | subprocess.DETACHED_PROCESS
        ),
    )
    return
```

**要点：**
- `CREATE_NEW_PROCESS_GROUP | DETACHED_PROCESS` 使 Chrome 脱离 Python 进程树，Python 退出后 Chrome 继续运行。
- 不加 `--disable-dev-shm-usage`（Linux `/dev/shm` 参数，Windows 无意义）。
- `creationflags` 是 `subprocess.Popen` 的 Windows-only 参数，不影响其他平台。

### 3. `SKILL.md` 元数据

```yaml
os:
  - darwin
  - linux
  - windows
```

SKILL.md 命令示例保持 Unix 语法（面向 Agent 消费）。

### 4. `README.md` 文档补充

**快速开始**：现有 Unix 代码块下方增加折叠的 PowerShell 段落：

```markdown
<details>
<summary>Windows (PowerShell)</summary>

  cd C:\path\to\openclaw-douyin-publish
  python -m venv .venv
  .\.venv\Scripts\Activate.ps1
  pip install -e ".[dev]"
  playwright install chromium

验证：python -m douyin_publisher.cli check-login

</details>
```

**常用命令**：增加折叠的 Windows 命令对照。

**环境变量表格**：表头增加备注 `Windows PowerShell 设置：$env:VAR="值"`。

设计原则：
- 用 `<details>` 折叠，不干扰 macOS/Linux 用户阅读。
- 使用 PowerShell（Windows 10+ 默认终端）。
- 用 `python` 而非 `python3`（Windows Python 安装器默认注册为 `python`）。

## 不需要改动的文件

| 文件 | 原因 |
|------|------|
| `config.py` | `pathlib.Path.home()` 和路径拼接天然跨平台 |
| `video_publish.py` | `sys.platform == "darwin"` 判断 Meta/Control 已正确 |
| `humanize.py` | 纯数值逻辑，无平台依赖 |
| `login.py` | 纯 Playwright API，无平台依赖 |
| `selectors.py` | 纯字符串常量 |
| `works_manage.py` | 纯 Playwright API，无平台依赖 |
| `cli.py` | `argparse` + `pathlib`，天然跨平台 |

## 测试策略

- 现有单元测试应在 Windows 上原样通过（不含 E2E）。
- Windows CI 暂不添加，后续根据需要再引入 `windows-latest` matrix。
- 手动验证：Windows 机器上 `pip install -e .` → `python -m douyin_publisher.cli check-login` 通过即可。
