"""Build the static GitHub Pages sample site into ``docs/``.

The demo reuses the real web console assets (``calsync/web``) unchanged and adds
``scripts/demo/mock-api.js`` in front of ``app.js``. The mock intercepts every
``/api/*`` request and answers with synthetic in-memory sample data, so the site
is fully static and can be served by GitHub Pages from ``main`` / ``docs``.

Run after changing anything under ``calsync/web`` or ``scripts/demo``::

    .venv\\Scripts\\python.exe scripts\\build-demo.py
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "calsync" / "web"
MOCK = ROOT / "scripts" / "demo" / "mock-api.js"
OUT = ROOT / "docs"

STATIC_FILES = ("styles.css", "app.js", "favicon.svg")

DEMO_BADGE = (
    '<div id="demo-badge" style="position:fixed;right:16px;bottom:16px;z-index:9999;'
    "pointer-events:none;display:flex;align-items:center;gap:8px;padding:8px 13px;"
    "border-radius:999px;background:#0f766e;color:#fff;"
    "font:600 12px/1.2 system-ui,-apple-system,'Segoe UI','Microsoft YaHei',sans-serif;"
    'box-shadow:0 6px 18px rgba(15,118,110,.28)">'
    '<span style="width:8px;height:8px;border-radius:50%;background:#7de6d1"></span>'
    "样本网站 · 合成示例数据</div>"
)


def build_index_html(source: str) -> str:
    html = source
    replacements = {
        "/static/favicon.svg": "./favicon.svg",
        "/static/styles.css": "./styles.css",
        "/static/app.js": "./app.js",
    }
    for old, new in replacements.items():
        if old not in html:
            raise SystemExit(f"index.html: expected asset reference not found: {old}")
        html = html.replace(old, new)

    mock_tag = '<script src="./mock-api.js"></script>\n  <script src="./app.js"></script>'
    if '<script src="./app.js"></script>' not in html:
        raise SystemExit("index.html: app.js script tag not found after path rewrite")
    html = html.replace('<script src="./app.js"></script>', mock_tag, 1)

    html = html.replace(
        '<span id="footer-right">Web 控制台默认仅监听本机回环地址</span>',
        '<span id="footer-right">GitHub Pages 样本站 · 合成示例数据，刷新后恢复初始状态</span>',
    )
    html = html.replace(
        "<title>CalSync · 日程同步台</title>",
        "<title>CalSync · 日程同步台（样本网站）</title>",
    )
    if "</body>" not in html:
        raise SystemExit("index.html: </body> not found")
    html = html.replace("</body>", f"  {DEMO_BADGE}\n</body>", 1)
    return html


def main() -> int:
    if not MOCK.is_file():
        print(f"mock-api.js not found: {MOCK}", file=sys.stderr)
        return 1
    OUT.mkdir(parents=True, exist_ok=True)
    for name in STATIC_FILES:
        shutil.copyfile(WEB / name, OUT / name)
    shutil.copyfile(MOCK, OUT / "mock-api.js")
    (OUT / "index.html").write_text(
        build_index_html((WEB / "index.html").read_text(encoding="utf-8")),
        encoding="utf-8", newline="\n",
    )
    # Tell GitHub Pages to serve the files as-is (skip Jekyll processing).
    (OUT / ".nojekyll").write_text("", encoding="utf-8")
    print(f"Demo built into {OUT}")
    for f in sorted(OUT.iterdir()):
        if f.is_file():
            print(f"  {f.name:16s} {f.stat().st_size:>8d} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
