#!/usr/bin/env python
"""微信公众号文章保存 —— 存档体检。

用法：
    <skill>/.venv/Scripts/python.exe verify.py <文章目录或 output 根目录>   # Windows
    <skill>/.venv/bin/python verify.py <文章目录或 output 根目录>           # macOS / Linux

逐个检查每篇文章目录是否三份齐全、排版是否失真（color-mix 残留、图片未内嵌、
上标丢失、PDF 过小）。只读，不改任何文件。有问题时退出码 1。

为什么需要：微信的排版全靠内联 style，任何一个环节回退到 Markdown 渲染都会
静默丢样式——文件照样生成，大小也正常，肉眼不翻页看不出来。
"""

import re
import sys
from pathlib import Path

MIN_HTML_KB = 60
MIN_PDF_KB = 20


def check_dir(d: Path) -> list:
    """返回问题清单；空列表 = 通过。"""
    probs = []
    mds = [p for p in d.glob("*.md") if p.name != "comments.md"]
    if not mds:
        return ["没有 .md"]
    # 只查正文那一份：目录里可能还有手工放进去的其他文档
    same = [p for p in mds if p.stem == d.name]
    mds = same or [max(mds, key=lambda p: p.stat().st_size)]

    raw_path = d / "content.html"
    raw = raw_path.read_text(encoding="utf-8") if raw_path.exists() else ""

    if not raw:
        probs.append("缺 content.html（HTML/PDF 会走 Markdown，样式必丢）")
    elif len(raw) < 200:
        probs.append("content.html 过小，可能抓取失败")

    for md in mds:
        html_path = md.with_suffix(".html")
        pdf_path = md.with_suffix(".pdf")

        if not html_path.exists():
            probs.append("缺 HTML")
            continue
        html = html_path.read_text(encoding="utf-8")

        if html_path.stat().st_size // 1024 < MIN_HTML_KB:
            probs.append(f"HTML 仅 {html_path.stat().st_size // 1024}KB，疑似残缺")
        if "color-mix(" in html:
            probs.append("HTML 残留 color-mix()，PDF 会变灰")
        if re.search(r'<img[^>]+src="https?://', html):
            probs.append("有图片仍是远程链接（未内嵌）")
        if raw and html.count("<sup") < raw.count("<sup"):
            probs.append("上标丢失")
        if raw and 'class="wx-raw"' not in html:
            probs.append("HTML 没用原始排版渲染")

        if not pdf_path.exists():
            probs.append("缺 PDF")
        elif pdf_path.stat().st_size // 1024 < MIN_PDF_KB:
            probs.append(f"PDF 仅 {pdf_path.stat().st_size // 1024}KB，疑似空白")

    return probs


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__, file=sys.stderr)
        return 2

    root = Path(sys.argv[1]).resolve()
    if not root.exists():
        print(f"路径不存在：{root}", file=sys.stderr)
        return 2

    dirs = [root] if (root / "content.html").exists() or list(root.glob("*.md")) else \
        sorted(p for p in root.iterdir() if p.is_dir())

    bad = 0
    for d in dirs:
        probs = check_dir(d)
        if probs:
            bad += 1
            print(f"⚠ {d.name}")
            for p in probs:
                print(f"    - {p}")
        else:
            print(f"✅ {d.name}")

    print(f"\n通过 {len(dirs) - bad}/{len(dirs)}")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
