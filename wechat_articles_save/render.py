#!/usr/bin/env python
"""微信公众号文章保存 —— Markdown 转单文件 HTML（图片 base64 内嵌）+ PDF。

用法：
    wechat-save render <md文件或目录> [--no-pdf]
    python -m wechat_articles_save.render <md文件或目录> [--no-pdf]

  - 输入目录时，转换该目录下所有 .md（不递归）
  - HTML 与 md 同目录同名，图片全部内嵌，单个 .html 文件即可跨设备查看/分享
  - HTML 支持点击放大、深色模式、手机/平板/桌面自适应
  - PDF 用本机 Edge/Chrome 无头打印，找不到浏览器则跳过并提示
"""

import base64
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent


def venv_site_dirs(skill_dir: Path):
    """技能自带 .venv 的 site-packages 候选路径（Windows 与 POSIX 结构不同）。"""
    v = skill_dir / ".venv"
    cands = [v / "Lib" / "site-packages"]                 # Windows
    cands += sorted(v.glob("lib/python*/site-packages"))  # macOS / Linux
    return [d for d in cands if d.exists()]


def python_hint(skill_dir: Path) -> str:
    """提示该用哪个解释器：优先仓库自带 .venv，装成包时退回当前解释器。"""
    v = skill_dir / ".venv"
    exe = v / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    return str(exe) if exe.exists() else sys.executable


for _sp in venv_site_dirs(SKILL_DIR):
    sys.path.insert(0, str(_sp))

try:
    import markdown_it
except ImportError:  # 交给调用方判断，不要在 import 阶段退出进程
    markdown_it = None

HINT = (
    "缺少 markdown-it-py，请用技能自带解释器运行：\n"
    f"  {python_hint(SKILL_DIR)}"
)

# PDF 打印需要本机 Chromium 内核浏览器。按平台列出常见安装位置；
# 也可以用环境变量 WX_PDF_BROWSER 直接指定可执行文件路径。
BROWSER_CANDIDATES = {
    "nt": [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe",
    ],
    "posix": [
        # macOS
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
        # Linux
        "/usr/bin/google-chrome",
        "/usr/bin/google-chrome-stable",
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
        "/usr/bin/microsoft-edge",
        "/snap/bin/chromium",
    ],
}

# PATH 里可能出现的可执行文件名
BROWSER_NAMES = (
    "msedge", "chrome", "google-chrome", "google-chrome-stable",
    "chromium", "chromium-browser", "microsoft-edge", "brave-browser",
)

# add_comments.py 追加的留言章节标记，原始 DOM 里没有，需要单独渲染
COMMENTS_MARK = "## 读者留言"

HEAD_RE = re.compile(
    r"^#\s+(?P<title>.+?)\s*\n+"
    r"(?P<meta>(?:^>\s*.+\n)+)"
    r"\s*---\s*\n",
    re.M,
)

CSS = """
:root{
  --fg:#1f2328; --bg:#ffffff; --muted:#6b7280; --line:#e5e7eb;
  --accent:#0f766e; --quote-bg:rgba(15,118,110,.06); --th-bg:rgba(0,0,0,.035);
  --code-bg:#f6f8fa;
  /* 微信原文配色：--wx-fg 跟随深色模式，--wx-green 深色下自动提亮 */
  --wx-fg:#1f2328; --wx-green:#009874;
}
@media (prefers-color-scheme: dark){
  :root{
    --fg:#e6e6e6; --bg:#15171a; --muted:#9aa0a6; --line:#2c3036;
    --accent:#3ddad7; --quote-bg:rgba(61,218,215,.08); --th-bg:rgba(255,255,255,.05);
    --code-bg:#1e2126;
    --wx-fg:#e3e5e8; --wx-green:#3ddad7;
  }
}
*{box-sizing:border-box;}
html{-webkit-text-size-adjust:100%;}
body{
  margin:0; background:var(--bg); color:var(--fg);
  font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC",
    "Hiragino Sans GB","Microsoft YaHei","Source Han Sans SC",sans-serif;
  font-size:16px; line-height:1.8;
  text-rendering:optimizeLegibility;
}
.wrap{max-width:730px; margin:0 auto; padding:40px 22px 90px;}
header.doc{border-bottom:1px solid var(--line); padding-bottom:18px; margin-bottom:30px;}
header.doc h1{font-size:23px; line-height:1.45; margin:0 0 14px; letter-spacing:.2px;}
.meta{font-size:13px; color:var(--muted); line-height:1.9;}
.meta span{display:inline-block; margin-right:16px;}
.meta a{color:var(--accent); text-decoration:none; word-break:break-all;}
.body h1{
  font-size:19px; line-height:1.5; margin:38px 0 14px; padding-left:11px;
  border-left:4px solid var(--accent); font-weight:700;
}
.body h2{font-size:17px; margin:30px 0 12px; font-weight:700;}
.body h3{font-size:16px; margin:24px 0 10px; font-weight:700;}
.body p{margin:0 0 17px; text-align:justify; word-break:break-word;}
.body sup{font-size:.72em; vertical-align:super; line-height:0;}
.body sub{font-size:.72em; vertical-align:sub; line-height:0;}
.body figcaption{font-size:13px; color:var(--muted); text-align:center; margin:8px 0 0; line-height:1.6;}
.body strong{font-weight:700;}
.body a{color:var(--accent); text-decoration:none; border-bottom:1px solid rgba(15,118,110,.35);}
.body ul,.body ol{margin:0 0 17px; padding-left:26px;}
.body li{margin:6px 0;}
.body blockquote{
  margin:20px 0; padding:14px 18px; background:var(--quote-bg);
  border-left:3px solid var(--accent); border-radius:5px;
}
.body blockquote p{margin:0 0 10px; color:var(--fg);}
.body blockquote p:last-child{margin:0;}
.body img{
  max-width:100%; height:auto; display:block; margin:22px auto;
  border-radius:6px; border:none;
}
/* 原始排版存档（content.html）：正文样式全部来自微信内联 style，
   这里只做兜底，不去抢内联样式的活。 */
.body .wx-raw{font-size:16px; line-height:1.75; text-align:left; word-break:break-word;}
.body .wx-raw p{text-align:left;}
.body .wx-raw h1,.body .wx-raw h2,.body .wx-raw h3,
.body .wx-raw h4,.body .wx-raw h5,.body .wx-raw h6{
  border-left:0; padding-left:0; margin-left:auto; margin-right:auto;
}
.body .wx-raw figure{margin:1.5em 8px;}
.body .wx-raw section{margin:0;}
.body .wx-raw code{font-size:90%;}
.body .wx-extra{margin-top:44px; padding-top:22px; border-top:1px solid var(--line);}
.body table{
  width:100%; border-collapse:collapse; margin:22px 0; font-size:14px;
  display:block; overflow-x:auto; -webkit-overflow-scrolling:touch;
}
.body th,.body td{border:1px solid var(--line); padding:9px 12px; text-align:left; vertical-align:top;}
.body th{background:var(--th-bg); font-weight:600; white-space:nowrap;}
.body code{
  background:var(--code-bg); padding:2px 6px; border-radius:4px;
  font-size:.88em; font-family:"Cascadia Mono",Consolas,Monaco,monospace;
}
.body pre{background:var(--code-bg); padding:15px 17px; border-radius:7px; overflow-x:auto; margin:20px 0;}
.body pre code{padding:0; background:none; font-size:13px; line-height:1.6;}
.body hr{border:none; border-top:1px solid var(--line); margin:34px 0;}
#lightbox{
  position:fixed; inset:0; z-index:99; background:rgba(0,0,0,.93);
  overflow:auto; padding:16px; cursor:zoom-out;
  -webkit-overflow-scrolling:touch;
}
#lightbox[hidden]{display:none;}
#lightbox img{
  display:block; margin:0 auto; max-width:none; width:auto; height:auto;
  border:none; border-radius:0; background:#fff;
}
.body img{cursor:zoom-in;}
footer.doc{margin-top:56px; padding-top:16px; border-top:1px solid var(--line);
  font-size:12px; color:var(--muted); line-height:1.8;}
@media print{
  body{font-size:10.5pt; line-height:1.75;}
  .wrap{max-width:none; padding:0;}
  header.doc{margin-bottom:18px;}
  .body img{page-break-inside:avoid; break-inside:avoid; max-height:88vh; object-fit:contain;}
  .body h1,.body h2,.body h3{page-break-after:avoid; break-after:avoid;}
  .body table{display:table; width:100%; font-size:9pt;}
  .body blockquote{page-break-inside:avoid;}
  footer.doc{display:none;}
}
"""

TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>{title}</title>
<style>{css}</style>
</head>
<body>
<div class="wrap">
{header}
<article class="body">
{body}
</article>
<footer class="doc">{footer}</footer>
</div>
<div id="lightbox" hidden><img id="lbimg" alt=""></div>
<script>
(function(){{
  var lb=document.getElementById('lightbox'), lbimg=document.getElementById('lbimg');
  document.querySelectorAll('.body img').forEach(function(img){{
    img.addEventListener('click',function(){{
      lbimg.src=img.src; lb.hidden=false; lb.scrollTop=0; lb.scrollLeft=0;
    }});
  }});
  lb.addEventListener('click',function(){{ lb.hidden=true; lbimg.removeAttribute('src'); }});
  document.addEventListener('keydown',function(e){{
    if(e.key==='Escape'){{ lb.hidden=true; lbimg.removeAttribute('src'); }}
  }});
}})();
</script>
</body>
</html>
"""


def split_head(text: str):
    """剥离 md 头部（标题/公众号/时间/原文链接），返回 (title, meta_dict, body)。"""
    m = HEAD_RE.search(text)
    if not m:
        first = text.lstrip().splitlines()[0] if text.strip() else ""
        title = first.lstrip("# ").strip()
        return title, {}, text
    meta = {}
    for line in m.group("meta").splitlines():
        line = line.lstrip("> ").strip()
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    return m.group("title").strip(), meta, text[m.end():]


def inline_images(html: str, base_dir: Path):
    """把本地图片替换为 data URI。返回 (html, 内嵌数, 缺失列表)。"""
    embedded, missing = 0, []

    def repl(m):
        nonlocal embedded
        tag, src = m.group(1), m.group(2)
        if src.startswith(("data:", "http://", "https://")):
            return m.group(0)
        path = (base_dir / src).resolve()
        if not path.exists():
            missing.append(src)
            return m.group(0)
        mime = mimetypes.guess_type(path.name)[0] or "image/png"
        b64 = base64.b64encode(path.read_bytes()).decode("ascii")
        embedded += 1
        return f'<img{tag}src="data:{mime};base64,{b64}"'

    html = re.sub(r"<img([^>]*?)src=\"([^\"]+)\"", repl, html)
    return html, embedded, missing


def convert(md_path: Path, want_pdf: bool = True):
    if markdown_it is None:
        raise RuntimeError(HINT.replace("\n", " "))
    text = md_path.read_text(encoding="utf-8")
    title, meta, body_md = split_head(text)

    # 优先用抓取时留下的原始排版存档：微信的绿色代码块、上标、<br> 换行都靠内联样式，
    # 走 Markdown 中转会全部丢掉。没有 content.html 的老文章才回落到 md 渲染。
    raw_path = md_path.parent / "content.html"
    md_renderer = markdown_it.MarkdownIt("commonmark").enable("table").enable("strikethrough")
    if raw_path.exists() and raw_path.stat().st_size > 200:
        body_html = f'<div class="wx-raw">{raw_path.read_text(encoding="utf-8")}</div>'
        # 读者留言是后期追加在 md 末尾的，不在原始 DOM 里，要单独补渲染
        extra = ""
        if COMMENTS_MARK in body_md:
            extra = body_md[body_md.index(COMMENTS_MARK):]
        if extra.strip():
            body_html += f'<div class="wx-extra">{md_renderer.render(extra)}</div>'
    else:
        body_html = md_renderer.render(body_md)

    body_html, embedded, missing = inline_images(body_html, md_path.parent)

    bits = []
    if meta.get("公众号"):
        bits.append(f'<span>公众号：{meta["公众号"]}</span>')
    if meta.get("发布时间"):
        bits.append(f'<span>发布时间：{meta["发布时间"]}</span>')
    if meta.get("原文链接"):
        bits.append(f'<span>原文：<a href="{meta["原文链接"]}">{meta["原文链接"]}</a></span>')

    header = (
        '<header class="doc">'
        f"<h1>{title}</h1>"
        f'<div class="meta">{"".join(bits)}</div>'
        "</header>"
    )
    footer = (
        f"本文由原文存档生成，正文与图片均内嵌于本文件，可离线阅读。"
        f"生成时间：{time.strftime('%Y-%m-%d %H:%M')}"
    )

    html = TEMPLATE.format(title=title, css=CSS, header=header, body=body_html, footer=footer)
    html_path = md_path.with_suffix(".html")
    html_path.write_text(html, encoding="utf-8")

    pdf_path = None
    if want_pdf:
        pdf_path = make_pdf(html_path)
    return html_path, pdf_path, embedded, missing


def find_browser():
    """找可用的 Chromium 内核浏览器。WX_PDF_BROWSER 优先。"""
    env = os.environ.get("WX_PDF_BROWSER", "").strip().strip('"')
    if env:
        return env if Path(env).exists() or shutil.which(env) else None

    key = "nt" if os.name == "nt" else "posix"
    for b in BROWSER_CANDIDATES[key]:
        if Path(b).exists():
            return b
    for name in BROWSER_NAMES:
        p = shutil.which(name)
        if p:
            return p
    return None


def make_pdf(html_path: Path):
    exe = find_browser()
    if not exe:
        return None
    pdf_path = html_path.with_suffix(".pdf")
    if pdf_path.exists():
        try:
            pdf_path.unlink()
        except OSError:
            pass

    with tempfile.TemporaryDirectory(prefix="wxpdf_") as tmp:
        base = [
            exe,
            "--disable-gpu",
            "--no-first-run",
            "--no-pdf-header-footer",
            "--disable-extensions",
            f"--user-data-dir={tmp}",
            f"--print-to-pdf={pdf_path}",
            html_path.as_uri(),
        ]
        # 新版 Chrome/Edge 用 --headless=new；老版本只认 --headless
        for mode in ("--headless=new", "--headless"):
            try:
                subprocess.run([base[0], mode, *base[1:]], timeout=90, capture_output=True)
            except subprocess.TimeoutExpired:
                return None
            if pdf_path.exists() and pdf_path.stat().st_size > 1000:
                return pdf_path
    return None


def main() -> int:
    if markdown_it is None:
        print(HINT, file=sys.stderr)
        return 2
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = {a for a in sys.argv[1:] if a.startswith("--")}
    if not args:
        print(__doc__, file=sys.stderr)
        return 2

    target = Path(args[0]).resolve()
    want_pdf = "--no-pdf" not in flags

    if target.is_dir():
        mds = sorted(p for p in target.glob("*.md"))
    elif target.suffix.lower() == ".md":
        mds = [target]
    else:
        print("请给 .md 文件或包含 .md 的目录", file=sys.stderr)
        return 2

    if not mds:
        print("没有找到 .md 文件", file=sys.stderr)
        return 1

    ok = 0
    for p in mds:
        t0 = time.time()
        try:
            html_path, pdf_path, embedded, missing = convert(p, want_pdf)
        except Exception as e:  # noqa: BLE001
            print(f"❌ {p.name}: {type(e).__name__}: {e}", file=sys.stderr)
            continue
        ok += 1
        size = html_path.stat().st_size / 1024
        line = f"✅ {html_path.name}  {size:.0f}KB  内嵌图 {embedded}"
        if pdf_path:
            line += f"  PDF {pdf_path.stat().st_size / 1024:.0f}KB"
        elif want_pdf:
            line += "  （未生成 PDF：找不到浏览器）"
        if missing:
            line += f"  缺图 {len(missing)}"
        print(f"{line}  {time.time()-t0:.1f}s")

    print(f"\n完成 {ok}/{len(mds)}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
