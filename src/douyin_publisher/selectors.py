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

# 必须有其一出现在 DOM 中，才认为「视频上传区」真正就绪（勿含「发布视频」文案——会与顶部 Tab 误匹配）
VIDEO_FILE_INPUT_SELECTORS = [
    'input[type="file"][accept*="video"]',
    'input[type="file"][accept*=".mp4"]',
    'input[type="file"][accept*=".mov"]',
]

# 辅助：部分改版下 file input 挂载较慢，这些可作为「仍在加载」的旁证，不能单独作为就绪条件
VIDEO_READY_FALLBACK_SELECTORS = [
    'text="上传视频"',
    'text="添加视频"',
    'button:has-text("上传视频")',
]

# 兼容旧名：就绪检测应以 VIDEO_FILE_INPUT_SELECTORS 为准；勿把 Tab 文案当就绪
VIDEO_READY_SELECTORS = VIDEO_FILE_INPUT_SELECTORS + VIDEO_READY_FALLBACK_SELECTORS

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

# Publish button candidates (auto-publish) — 由具体到泛化；勿把裸「发布」放最前，易点到 Tab/侧栏
# 编辑页底部条见 video_publish._click_post_editor_bar_exact_publish（class 含 fixed-/primary-）
PUBLISH_PRIORITY_SELECTORS = [
    'button:has-text("确认发布")',
    'button:has-text("发布作品")',
    'button:has-text("立即发布")',
    'button.semi-button-primary:has-text("发布")',
    'button[class*="semi-button-primary"]:has-text("发布")',
    'button[class*="button-primary"]:has-text("发布")',
    '[class*="footer"] button:has-text("发布")',
    '[class*="Footer"] button:has-text("发布")',
    '[class*="toolbar"] button:has-text("发布")',
    '[class*="Toolbar"] button:has-text("发布")',
    '[class*="submit"] button:has-text("发布")',
    '[class*="Submit"] button:has-text("发布")',
    '[role="dialog"] button:has-text("发布")',
]

# 兼容旧名：完整列表（点击逻辑应优先用 PUBLISH_PRIORITY_SELECTORS + 底部主按钮启发式）
PUBLISH_BUTTON_SELECTORS = PUBLISH_PRIORITY_SELECTORS + ['button:has-text("发布")']

CONFIRM_DIALOG_SELECTORS = [
    '[role="dialog"] button:has-text("确认发布")',
    '[role="dialog"] button:has-text("发布")',
    '[role="dialog"] button:has-text("确认")',
    'button:has-text("确认发布")',
]
