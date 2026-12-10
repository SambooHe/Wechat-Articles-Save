#!/usr/bin/env python
"""微信公众号文章保存 —— 抓取（纯 HTTP，不启动浏览器）。

用法：
    wechat-save "<微信文章URL>" [输出目录]
    python -m wechat_articles_save.fetch "<微信文章URL>" [输出目录]

说明：
  - 直接 GET 页面（桌面版 Chrome UA），校验 #js_content 后解析
  - 一次产出三份：md + html（图片内嵌）+ pdf
  - 常态 3~6 秒完成；退出码 0 成功，1 失败（失败时不写半成品）

为什么不用浏览器（Playwright / Camoufox 之类）：
  实测浏览器 8 秒才起得来，且 new_page() 可能永久挂起（100 秒硬超时仍未返回），
  没有超时保护就会卡死整条链路。而 requests 带桌面 UA 直取 4MB 页面只需 1~5 秒。
  微信拦的是 UA 和 Referer，不是浏览器指纹，指纹浏览器对本场景无价值。

来源：正文解析、图片下载与 Markdown 清理部分改编自
  jackwener/wechat-article-to-markdown (MIT)，Copyright (c) jackwener。
  许可文本与改动清单见仓库根目录 NOTICE。
"""

import copy
import os
import re
import sys
import time
import threading
from concurrent.futures import ThreadPoolExecutor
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


# 依赖解析：优先技能自带 .venv（不依赖调用方用哪个解释器启动）
for _sp in venv_site_dirs(SKILL_DIR):
    sys.path.insert(0, str(_sp))

T0 = time.time()


def log(msg):
    print(f"[{time.time() - T0:5.1f}s] {msg}", flush=True)


try:
    import requests
    from bs4 import BeautifulSoup
    import markdownify
except Exception as e:  # noqa: BLE001
    print(f"依赖导入失败：{e}", file=sys.stderr)
    print("请用技能自带解释器运行：", file=sys.stderr)
    print(f"  {python_hint(SKILL_DIR)}", file=sys.stderr)
    sys.exit(2)


UA_POOL = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36 Edg/128.0.0.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36",
]

BAD_MARKERS = ("未知错误", "环境异常", "该内容已被发布者删除", "此内容因违规无法查看")


def fetch_html(url: str) -> str:
    """直取页面 HTML，多 UA 重试。返回含 #js_content 的 HTML。"""
    last = ""
    for i, ua in enumerate(UA_POOL, 1):
        t = time.time()
        try:
            r = requests.get(
                url,
                headers={
                    "User-Agent": ua,
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
                    "Accept-Language": "zh-CN,zh;q=0.9",
                    "Referer": "https://mp.weixin.qq.com/",
                    "Upgrade-Insecure-Requests": "1",
                },
                timeout=(8, 30),
            )
        except Exception as e:  # noqa: BLE001
            last = f"{type(e).__name__}: {e}"
            log(f"第 {i} 次请求异常（{time.time()-t:.1f}s）：{last}")
            continue

        html = r.text
        cost = time.time() - t
        ok = len(html) > 10000 and "js_content" in html
        log(f"第 {i} 次请求 HTTP {r.status_code}，{len(html)} 字符，{cost:.1f}s，正文={'有' if ok else '无'}")
        if ok:
            return html

        for m in BAD_MARKERS:
            if m in html:
                last = f"页面返回“{m}”（{len(html)} 字符）"
                break
        else:
            last = f"未取到正文（{len(html)} 字符，HTTP {r.status_code}）"

    raise RuntimeError(last)


def process_content(soup):
    """修复懒加载图片、去噪、收集图片 URL。"""
    content_el = soup.select_one("#js_content")
    if not content_el:
        return "", []

    for img in content_el.find_all("img"):
        data_src = img.get("data-src")
        if data_src:
            img["src"] = data_src

    for sel in ("script", "style", ".qr_code_pc", ".reward_area", ".js_ad_link"):
        for tag in content_el.select(sel):
            tag.decompose()

    img_urls, seen = [], set()
    for img in content_el.find_all("img", src=True):
        src = img["src"]
        if src not in seen:
            seen.add(src)
            img_urls.append(src)

    return str(content_el), img_urls


# ---------------------------------------------------------------- 原始 HTML 存档
# 微信正文的排版几乎全靠内联 style（绿色代码块、彩色标题、上标、<br> 换行）。
# 一旦走 Markdown 中转，这些样式全部丢失，所以 HTML/PDF 直接从原始 DOM 出，
# Markdown 只作纯文本归档。

COLOR_MIX_RE = re.compile(
    r"color-mix\(\s*in\s+srgb\s*,\s*#([0-9a-fA-F]{6})\s+([\d.]+)%\s*,\s*transparent\s*\)",
    re.I,
)

# 深色正文色 → 主题变量，深色模式下才不会黑字黑底
DARK_TEXT = {"#3f3f3f", "#1f2328", "#333333", "#333", "#000000", "#000",
             "rgb(63, 63, 63)", "rgb(0, 0, 0)", "rgba(0, 0, 0, 1)",
             "rgba(0, 0, 0, 0.9)"}
# 品牌绿 → 主题变量（浅色 #009874，深色自动提亮）
GREEN_TEXT = {"#009874", "rgb(0, 152, 116)"}

DROP_ATTRS = {"data-src", "data-ratio", "data-w", "data-type", "data-imgfileid",
              "data-aistatus", "data-pm-slice", "nodeleaf", "leaf", "class", "id"}


def _hex_to_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _fix_color_mix(val: str) -> str:
    """color-mix(in srgb, #009874 8%, transparent) → rgba(0,152,116,.08)。

    Edge/Chrome 111 起才支持 color-mix，无头打印和旧版浏览器会直接判为无效值
    （表现为灰底或无色块），所以统一换成 rgba。
    """
    def repl(m):
        r, g, b = _hex_to_rgb(m.group(1))
        p = float(m.group(2)) / 100
        return f"rgba({r}, {g}, {b}, {p:.3f})"

    return COLOR_MIX_RE.sub(repl, val)


def _rewrite_style(style: str) -> str:
    """逐条声明重写：color-mix 转 rgba，正文色/品牌绿换主题变量。"""
    out = []
    for decl in style.split(";"):
        decl = decl.strip()
        if not decl:
            continue
        if ":" not in decl:
            out.append(decl)
            continue
        prop, val = decl.split(":", 1)
        prop = prop.strip().lower()
        val = _fix_color_mix(val.strip())
        if prop == "color":
            key = re.sub(r"\s+", " ", val).strip().lower()
            if key in DARK_TEXT:
                val = "var(--wx-fg)"
            elif key in GREEN_TEXT:
                val = "var(--wx-green)"
        out.append(f"{prop}: {val}")
    return "; ".join(out)


def build_content_html(content_el, img_map, junk=None) -> str:
    """把正文 DOM 清洗成可直接渲染的 HTML：图片指向本地、样式规范化。"""
    el = copy.deepcopy(content_el)
    junk = junk or set()

    for tag in el.select("mp-style-type"):
        tag.unwrap()

    for img in el.find_all("img"):
        src = img.get("src", "")
        if src in junk:  # 1×1 透明占位图，直接丢掉
            img.decompose()
            continue
        img["src"] = img_map.get(src, src)
        if img.get("alt"):
            img["alt"] = img["alt"].strip()

    for t in el.find_all(True):
        for a in list(t.attrs):
            if a in DROP_ATTRS:
                del t.attrs[a]
        st = t.get("style")
        if st:
            new = _rewrite_style(st)
            if new:
                t["style"] = new
            else:
                del t.attrs["style"]

    # 微信常用 0 号字占位段做间距，纯属噪音
    for p in el.find_all("p"):
        if re.search(r"font-size:\s*0(px)?", p.get("style", "")) and not p.get_text(strip=True):
            p.decompose()

    # 行内代码块不要跨行断开（否则一个绿色色块被切成两个），过长的除外
    for cd in el.find_all("code"):
        if len(cd.get_text(strip=True)) <= 40:
            st = cd.get("style", "")
            cd["style"] = (st + "; white-space: nowrap").lstrip("; ")

    return el.decode_contents()


def to_markdown(content_html: str) -> str:
    class WXConverter(markdownify.MarkdownConverter):
        """补上微信正文常用但 markdownify 不认的标签：上标、下标、图注。"""

        def convert_sup(self, el, text, parent_tags=None):
            return f"<sup>{text}</sup>" if text.strip() else ""

        def convert_sub(self, el, text, parent_tags=None):
            return f"<sub>{text}</sub>" if text.strip() else ""

        def convert_figcaption(self, el, text, parent_tags=None):
            return f"\n\n*{text.strip()}*\n\n" if text.strip() else ""

    md = WXConverter(
        heading_style="ATX",
        bullets="-",
        convert=["p", "h1", "h2", "h3", "h4", "h5", "h6",
                 "strong", "em", "a", "img", "ul", "ol", "li",
                 "blockquote", "br", "hr", "table", "thead",
                 "tbody", "tr", "th", "td", "pre", "code",
                 "sup", "sub", "figcaption"],
    ).convert(content_html)

    md = md.replace("\u00a0", " ")
    # 行尾两个空格是 markdownify 的硬换行标记，必须在去尾空格之前换成 <br>，
    # 否则「引用链接」那种一行一条的排版会被压成一整段。
    md = re.sub(r"[ \t]{2,}\n", "<br>\n", md)
    md = re.sub(r"\n{4,}", "\n\n\n", md)
    md = re.sub(r"[ \t]+$", "", md, flags=re.MULTILINE)
    return md


def tidy(md: str) -> str:
    """清理微信排版残留：单格表格还原成引用块、参考资料标题降级、图片独占一行。"""
    def _table(m):
        body = m.group(1).strip().replace("\u3000", " ")
        parts = [s.strip() for s in re.split(r"(?<=。）)\s{2,}", body) if s.strip()]
        return "\n".join("> " + s for s in parts)

    # 先救回 markdownify 的硬换行（行尾两个空格），否则下面的去尾空格会把它吃掉，
    # 表现为「引用链接」六行被压成一段。
    md = re.sub(r"[ \t]{2,}\n", "<br>\n", md)
    md = re.sub(r"^\|\s*\|\s*\n\|\s*-+\s*\|\s*\n\|\s*(.+?)\s*\|\s*$", _table, md, flags=re.M)
    md = re.sub(r"^# (\d+)\.", r"\1.", md, flags=re.M)
    md = re.sub(r"^#\s*$\n?", "", md, flags=re.M)
    md = re.sub(r"(?<!\n)(!\[[^\]]*\]\([^)]*\))", r"\n\n\1\n\n", md)
    # 引用块后面紧跟正文时补空行
    md = re.sub(r"(\n> [^\n]*)\n(?=[^\n>])", r"\1\n\n", md)
    md = re.sub(r"\n{4,}", "\n\n\n", md)
    return md


def download_images(img_urls, img_dir: Path):
    """并发下载图片，返回 ({remote: local_relative}, {占位图 remote})。"""
    if not img_urls:
        return {}, set()

    img_dir.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    session.headers.update({
        "User-Agent": UA_POOL[0],
        "Referer": "https://mp.weixin.qq.com/",
    })
    lock = threading.Lock()
    result = {}
    junk = set()  # 1×1 透明占位图 / 埋点像素，正文里本来就不该显示

    def one(item):
        idx, url = item
        full = "https:" + url if url.startswith("//") else url
        m = re.search(r"wx_fmt=(\w+)", full) or re.search(r"\.(\w{3,4})(?:\?|$)", full)
        ext = m.group(1) if m else "png"
        name = f"img_{idx:03d}.{ext}"
        for _ in range(2):
            try:
                resp = session.get(full, timeout=(6, 20))
                resp.raise_for_status()
                if len(resp.content) < 500:
                    with lock:
                        junk.add(url)
                    return False
                (img_dir / name).write_bytes(resp.content)
                with lock:
                    result[url] = f"images/{name}"
                return True
            except Exception:  # noqa: BLE001
                continue
        log(f"  ⚠ 图片 {idx} 下载失败，保留远程链接")
        return False

    with ThreadPoolExecutor(max_workers=6) as pool:
        list(pool.map(one, enumerate(img_urls, 1)))
    return result, junk


def self_check(html_path: Path, content_raw: str, missing, pdf_path,
               want_pdf: bool = True) -> list:
    """产出后自检：样式、图片、上标、PDF 四项。返回问题清单，空表示通过。"""
    warns = []
    html = html_path.read_text(encoding="utf-8")

    if "color-mix(" in html:
        warns.append("HTML 里仍有 color-mix()，PDF 会打成灰块")
    if missing:
        warns.append(f"{len(missing)} 张图片未内嵌，仍是远程链接（离线打不开）")

    n_raw, n_html = content_raw.count("<sup"), html.count("<sup")
    if n_html < n_raw:
        warns.append(f"上标丢了 {n_raw - n_html} 处")

    if pdf_path is None:
        if want_pdf:  # 主动 --no-pdf 不算问题
            warns.append("PDF 没生成")
    elif pdf_path.stat().st_size < 20_000:
        warns.append(f"PDF 只有 {pdf_path.stat().st_size // 1024}KB，可能空白")

    return warns


def build_meta(soup, html, url):
    title_el = soup.select_one("#activity-name")
    name_el = soup.select_one("#js_name")
    title = title_el.get_text(strip=True) if title_el else ""
    author = name_el.get_text(strip=True) if name_el else ""

    ts = re.search(r'var ct = "(\d{10})"', html) or re.search(r'"(\d{10})"\s*\|\|\s*""', html)
    if not ts:
        ts = re.search(r'createTime\s*=\s*"(\d{10})"', html)
    if ts:
        publish = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(int(ts.group(1))))
    else:
        m = re.search(r'id="publish_time"[^>]*>([^<]+)<', html)
        publish = m.group(1).strip() if m else ""

    return {"title": title, "author": author, "publish_time": publish, "source_url": url}


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__, file=sys.stderr)
        return 2

    flags = {a for a in sys.argv[1:] if a.startswith("--")}
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        print(__doc__, file=sys.stderr)
        return 2

    url = args[0].strip()
    if not url.startswith("https://mp.weixin.qq.com/"):
        print("❌ 请输入有效的微信文章 URL (https://mp.weixin.qq.com/...)", file=sys.stderr)
        return 1

    dest = Path(args[1]).resolve() if len(args) > 1 else Path.cwd() / "output"

    try:
        html = fetch_html(url)
    except Exception as e:  # noqa: BLE001
        print(f"❌ 直取失败：{e}", file=sys.stderr)
        print("   排查顺序见 references/troubleshooting.md", file=sys.stderr)
        return 1

    soup = BeautifulSoup(html, "html.parser")
    meta = build_meta(soup, html, url)
    if not meta["title"]:
        print("❌ 未提取到标题，页面可能不是文章页", file=sys.stderr)
        return 1

    content_html, img_urls = process_content(soup)
    if not content_html:
        print("❌ 未提取到正文", file=sys.stderr)
        return 1

    safe_title = re.sub(r'[/\\?%*:|"<>]', "_", meta["title"])[:80].strip()
    article_dir = dest / safe_title
    article_dir.mkdir(parents=True, exist_ok=True)
    img_map, junk = download_images(img_urls, article_dir / "images")

    # 原始排版存档：HTML/PDF 从这份出，样式与微信原文一致
    content_raw = build_content_html(soup.select_one("#js_content"), img_map, junk)
    (article_dir / "content.html").write_text(content_raw, encoding="utf-8")

    md = to_markdown(content_html)
    for remote, local in img_map.items():
        md = md.replace(f"]({remote})", f"]({local})")
    for remote in junk:  # 占位图不留在正文里
        md = re.sub(r"!\[[^\]]*\]\(" + re.escape(remote) + r"\)", "", md)
    md = tidy(md)

    head = [f"# {meta['title']}", ""]
    if meta["author"]:
        head.append(f"> 公众号: {meta['author']}")
    if meta["publish_time"]:
        head.append(f"> 发布时间: {meta['publish_time']}")
    head.append(f"> 原文链接: {url}")
    head.extend(["", "---", ""])

    article_dir.mkdir(parents=True, exist_ok=True)
    md_path = article_dir / f"{safe_title}.md"
    md_path.write_text("\n".join(head) + md, encoding="utf-8")

    log(f"✅ {meta['title']}")
    log(f"   {meta['author']} | {meta['publish_time']}")
    log(f"   正文 {len(md)} 字符，图片 {len(img_map)}/{len(img_urls)} 张"
        + (f"（跳过占位图 {len(junk)}）" if junk else ""))
    log(f"   输出 {md_path}")

    if "--no-html" not in flags:
        want_pdf = "--no-pdf" not in flags
        try:
            from . import render

            html_path, pdf_path, embedded, missing = render.convert(
                md_path, want_pdf=want_pdf
            )
            log(f"   HTML {html_path.stat().st_size / 1024:.0f}KB（内嵌图 {embedded}）")
            if pdf_path:
                log(f"   PDF  {pdf_path.stat().st_size / 1024:.0f}KB")
            elif want_pdf:
                log("   ⚠ PDF 未生成：未找到 Edge/Chrome，或打印超时（html/md 不受影响）")
            for w in self_check(html_path, content_raw, missing, pdf_path, want_pdf):
                log(f"   ⚠ {w}")
        except Exception as e:  # noqa: BLE001
            log(f"   ⚠ HTML/PDF 生成失败：{type(e).__name__}: {e}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
