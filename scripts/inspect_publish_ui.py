#!/usr/bin/env python3
"""连接本机 Chrome CDP，导出含「发布」的按钮信息，供调整选择器。

用法:
  DOUYIN_PY_CDP_PORT=7222 python3 scripts/inspect_publish_ui.py
  # 可选: 打开上传页再跑
  DOUYIN_PY_CDP_PORT=7222 python3 scripts/inspect_publish_ui.py --goto-upload
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

# 包根: .../douyin-publisher-py
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from douyin_publisher.browser import cdp_browser  # noqa: E402
from douyin_publisher.config import CONTENT_UPLOAD_URL, cdp_port_from_env, cdp_profile_dir  # noqa: E402
from douyin_publisher.browser import get_or_create_page  # noqa: E402


DUMP_JS = """
() => {
  const rows = [];
  document.querySelectorAll("button, [role='button']").forEach((el) => {
    const t = (el.innerText || "").replace(/\\s+/g, " ").trim();
    if (!t.includes("发布")) return;
    const r = el.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) return;
    rows.push({
      tag: el.tagName,
      text: t.slice(0, 100),
      className: (el.className && String(el.className).slice(0, 240)) || "",
      id: el.id || "",
      ariaLabel: el.getAttribute("aria-label") || "",
      role: el.getAttribute("role") || "",
      disabled: el.disabled === true,
      rect: { top: r.top, bottom: r.bottom, left: r.left, w: r.width, h: r.height },
    });
  });
  rows.sort((a, b) => a.rect.top - b.rect.top);
  return rows;
}
"""

# 所有短文案 button（主发布常为「发布」两字）
ALL_SHORT_BUTTONS_JS = """
() => {
  const out = [];
  document.querySelectorAll("button").forEach((el) => {
    const t = (el.innerText || "").replace(/\\s+/g, " ").trim();
    if (!t || t.length > 24) return;
    const r = el.getBoundingClientRect();
    if (r.width < 2 || r.height < 2) return;
    out.push({
      text: t,
      className: (el.className && String(el.className).slice(0, 240)) || "",
      rect: { top: r.top, bottom: r.bottom, w: r.width, h: r.height },
    });
  });
  out.sort((a, b) => a.rect.bottom - b.rect.bottom);
  return out;
}
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--goto-upload", action="store_true", help="导航到内容上传页再采集")
    ap.add_argument("--wait-ms", type=int, default=8000, help="goto-upload 后等待毫秒（等编辑器挂载）")
    ap.add_argument("--all-short-buttons", action="store_true", help="列出文案≤24 的 button（找「发布」）")
    ap.add_argument("--port", type=int, default=None)
    args = ap.parse_args()
    port = args.port if args.port is not None else cdp_port_from_env()
    prof = cdp_profile_dir()

    out_path = os.environ.get("DOUYIN_PY_INSPECT_OUT", "").strip()
    try:
        with cdp_browser(port, prof) as (_pw, context):
            page = get_or_create_page(context, prefer_creator_host=True)
            if args.goto_upload:
                page.goto(CONTENT_UPLOAD_URL, wait_until="domcontentloaded", timeout=60_000)
                page.wait_for_timeout(max(0, args.wait_ms))
            data = page.evaluate(DUMP_JS)
            payload = {
                "url": page.url,
                "viewport": page.viewport_size,
                "buttons_with_发布": data,
            }
            if args.all_short_buttons:
                payload["short_buttons_bottom_first"] = page.evaluate(ALL_SHORT_BUTTONS_JS)
            text = json.dumps(payload, ensure_ascii=False, indent=2)
            if out_path:
                Path(out_path).write_text(text, encoding="utf-8")
                print(f"Wrote {out_path}", file=sys.stderr)
            print(text)
        return 0
    except Exception as e:
        print(f"inspect_publish_ui failed: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
