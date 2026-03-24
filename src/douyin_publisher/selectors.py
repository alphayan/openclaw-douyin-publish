"""Minimal selector lists aligned with creator upload UI (may drift on Douyin updates)."""

# Video tab on upload center
VIDEO_TAB_SELECTORS = [
    'role=tab[name="发布视频"]',
    'text="发布视频"',
    'button:has-text("发布视频")',
    'a:has-text("发布视频")',
    'div[class*="tab-item"]:has-text("发布视频")',
    '[role="tab"]:has-text("发布视频")',
]

# Signals that video upload UI is ready
VIDEO_READY_SELECTORS = [
    'input[type="file"][accept*="video"]',
    'input[type="file"][accept*=".mp4"]',
    'input[type="file"][accept*=".mov"]',
    'text="上传视频"',
    'text="添加视频"',
    'button:has-text("上传视频")',
]

VIDEO_TITLE_SELECTORS = [
    'input[placeholder*="填写作品标题"]',
    'input[placeholder*="添加作品标题"]',
    'input[placeholder*="标题"]',
]

DESCRIPTION_SELECTORS = [
    'textarea[placeholder*="简介"]',
    'textarea[placeholder*="描述"]',
    'textarea[placeholder*="说点"]',
    'textarea',
    '[contenteditable="true"][data-placeholder*="简介"]',
    '[contenteditable="true"][data-placeholder*="描述"]',
    '[contenteditable="true"][data-placeholder*="说点"]',
    '[contenteditable="true"]',
]

# Draft / interrupt modals
DRAFT_DISMISS_SELECTORS = [
    'button:has-text("放弃")',
    'text="放弃"',
    'button:has-text("暂不继续")',
    'button[aria-label="关闭"]',
]

GUIDE_SKIP_SELECTORS = [
    'button:has-text("继续")',
    'button:has-text("跳过")',
    'button:has-text("暂不")',
    '[aria-label="关闭"]',
]

# Login detection (logged-in hints)
LOGGED_IN_SELECTORS = [
    'text=退出登录',
    'text=账号设置',
    'text=切换账号',
    'text=发布视频',
    'text=发布图文',
    'text=内容管理',
    'text=作品管理',
]

LOGGED_OUT_SELECTORS = [
    'text=扫码登录',
    'text=请先登录',
    '[role="dialog"]:has-text("登录")',
]

# Publish button candidates (auto-publish)
PUBLISH_BUTTON_SELECTORS = [
    'button:has-text("确认发布")',
    'button:has-text("发布作品")',
    'button:has-text("立即发布")',
    '[role="dialog"] button:has-text("发布")',
    'button:has-text("发布")',
]

CONFIRM_DIALOG_SELECTORS = [
    '[role="dialog"] button:has-text("确认发布")',
    '[role="dialog"] button:has-text("发布")',
    '[role="dialog"] button:has-text("确认")',
    'button:has-text("确认发布")',
]
