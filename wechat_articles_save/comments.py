#!/usr/bin/env python
"""把微信评论区复制出来的文本，整理成结构化留言，并入文章存档。

背景：公众号留言由 JS 异步加载，接口 https://mp.weixin.qq.com/mp/appmsg_comment
未登录一律返回 {"ret":-3,"errmsg":"no session"}。非作者只能看到作者精选放出的
留言，官方 cgi-bin/comment/list 又只对自家公众号开放。所以评论区只能人工取，
本脚本负责把人工取到的文本整理干净并并入 md / html / pdf。

用法：
    wechat-save comments <文章目录> <评论txt> [--images=a.gif|b.jpg] [--dry-run]

    --dry-run       只打印解析预览，不写文件
    --images=...    表情包图片，用 | 分隔，按"动画表情"出现顺序对应；
                    会复制到文章 images/ 下并内嵌进 html

微信复制出来的典型结构（2026-12-09 实测）：

    昵称
    地区
    时间
    [点赞数]
    内容……

    作者昵称
    作者
    时间
    [点赞数]
    回复内容……

识别依据是「昵称 + 地区/作者 + 时间」三元组，据此切分留言。
"""

import re
import shutil
import sys
from pathlib import Path

MARK = "## 读者留言"

REGIONS = set("""
北京 上海 天津 重庆 河北 山西 辽宁 吉林 黑龙江 江苏 浙江 安徽 福建 江西
山东 河南 湖北 湖南 广东 海南 四川 贵州 云南 陕西 甘肃 青海 台湾
内蒙古 广西 西藏 宁夏 新疆 香港 澳门 中国香港 中国澳门 中国台湾
深圳 广州 杭州 南京 苏州 成都 武汉 西安 长沙 郑州 青岛 大连 厦门
宁波 无锡 佛山 东莞 合肥 福州 济南 沈阳 哈尔滨 长春 石家庄 太原
南昌 贵阳 昆明 南宁 兰州 银川 西宁 乌鲁木齐 呼和浩特 拉萨 海口 三亚
""".split())

TIME_RE = re.compile(
    r"^\d{4}[-/]\d{1,2}[-/]\d{1,2}.*$"
    r"|^\d{1,2}[-/月]\d{1,2}日?.*$"
    r"|^\d+\s*(秒|分钟|小时|天|周|个月)前$"
    r"|^(昨天|前天|刚刚)$"
)

NOISE_RE = re.compile(r"^(\d+条回复|首评|已无更多数据|展开|收起|查看更多|回复)$")
STICKER = "动画表情"


def is_region(s: str) -> bool:
    return s.strip() in REGIONS


def is_time(s: str) -> bool:
    return bool(TIME_RE.match(s.strip()))


def is_start(lines, i) -> bool:
    """i 处是否为一条留言的开头：昵称 + 地区/作者 + 时间。"""
    if i + 2 >= len(lines):
        return False
    mid = lines[i + 1].strip()
    return is_time(lines[i + 2]) and (is_region(mid) or mid == "作者")


def parse(raw: str):
    lines = [ln.strip() for ln in raw.replace("\r\n", "\n").split("\n")]
    lines = [ln for ln in lines if ln]

    comments, sticker_no = [], 0
    i = 0
    while i < len(lines):
        ln = lines[i]

        if NOISE_RE.match(ln):
            i += 1
            continue

        if is_start(lines, i):
            name = ln
            mid = lines[i + 1].strip()
            tm = lines[i + 2].strip()
            is_author = mid == "作者"
            j = i + 3
            likes = 0
            if j < len(lines) and re.fullmatch(r"\d{1,6}", lines[j]):
                likes = int(lines[j])
                j += 1

            body = []
            while j < len(lines) and not is_start(lines, j):
                if NOISE_RE.match(lines[j]):
                    j += 1
                    continue
                if lines[j] == STICKER:
                    sticker_no += 1
                    body.append(f"\x00STICKER{sticker_no}\x00")
                    j += 1
                    continue
                body.append(lines[j])
                j += 1

            item = {
                "name": name,
                "region": "" if is_author else mid,
                "time": tm,
                "likes": likes,
                "body": body,
                "is_author": is_author,
                "replies": [],
            }
            if is_author and comments:
                comments[-1]["replies"].append(item)
            else:
                comments.append(item)
            i = j
            continue

        if ln == STICKER:
            sticker_no += 1
            if comments:
                comments[-1]["body"].append(f"\x00STICKER{sticker_no}\x00")
            i += 1
            continue

        if comments:
            comments[-1]["body"].append(ln)
        i += 1

    return comments, sticker_no


def render(comments, note, img_map):
    out = [MARK, ""]
    if note:
        out += [f"> {note}", ""]
    out += [f"共 {len(comments)} 条。", ""]

    def emit_body(body, prefix=""):
        buf = []
        blank = ">" if prefix else ""
        for line in body:
            m = re.fullmatch(r"\x00STICKER(\d+)\x00", line)
            if m:
                n = int(m.group(1))
                img = f"{prefix}![]({img_map[n]})" if n in img_map else f"{prefix}[表情包]"
                buf += [blank, img, blank]
            else:
                buf.append(f"{prefix}{line}")
        return buf

    for idx, c in enumerate(comments, 1):
        meta = [c["name"]]
        if c["region"]:
            meta.append(c["region"])
        if c["time"]:
            meta.append(c["time"])
        head = f"**{idx}. {' · '.join(meta)}**"
        if c["likes"]:
            head += f" · 👍 {c['likes']}"
        out += [head, ""]
        out += emit_body(c["body"])
        out.append("")

        for r in c["replies"]:
            rmeta = [f"**{r['name']}**（作者）"]
            if r["time"]:
                rmeta.append(r["time"])
            line = " · ".join(rmeta)
            if r["likes"]:
                line += f" · 👍 {r['likes']}"
            out += [f"> {line}", ">"]
            out += emit_body(r["body"], prefix="> ")
            out += [""]

    return re.sub(r"\n{3,}", "\n\n\n", "\n".join(out)).rstrip() + "\n"


def main() -> int:
    raw_args = sys.argv[1:]
    flags = {a.split("=")[0] for a in raw_args if a.startswith("--")}
    dry = "--dry-run" in flags
    img_arg = ""
    for a in raw_args:
        if a.startswith("--images="):
            img_arg = a.split("=", 1)[1]

    args = [a for a in raw_args if not a.startswith("--")]
    if len(args) < 2:
        print(__doc__, file=sys.stderr)
        return 2

    art_dir = Path(args[0]).resolve()
    txt_path = Path(args[1]).resolve()
    if not art_dir.is_dir():
        print(f"不是目录：{art_dir}", file=sys.stderr)
        return 1
    if not txt_path.exists():
        print(f"找不到评论文件：{txt_path}", file=sys.stderr)
        return 1

    mds = [p for p in art_dir.glob("*.md") if p.name != "comments.md"]
    if not mds:
        print("目录里没有 .md", file=sys.stderr)
        return 1
    md_path = max(mds, key=lambda p: p.stat().st_size)

    comments, sticker_total = parse(txt_path.read_text(encoding="utf-8"))
    if not comments:
        print("没解析出任何留言，检查一下文本格式", file=sys.stderr)
        return 1

    img_paths = [Path(p).resolve() for p in img_arg.split("|") if p.strip()]
    img_map = {}
    if img_paths and not dry:
        (art_dir / "images").mkdir(parents=True, exist_ok=True)
        for n, p in enumerate(img_paths, 1):
            if not p.exists():
                print(f"⚠ 图片不存在，跳过：{p}", file=sys.stderr)
                continue
            name = f"comment_sticker_{n:02d}{p.suffix.lower()}"
            shutil.copy2(p, art_dir / "images" / name)
            img_map[n] = f"images/{name}"

    note = (
        f"以下为公众号页面公开可见的精选留言，整理时间 "
        f"{__import__('time').strftime('%Y-%m-%d %H:%M')}。"
    )
    section = render(comments, note, img_map)

    if dry:
        print(section)
        print(
            f"\n[统计] 留言 {len(comments)} 条，作者回复 "
            f"{sum(len(c['replies']) for c in comments)} 条，"
            f"表情包占位 {sticker_total} 处，提供图片 {len(img_paths)} 张"
        )
        return 0

    text = md_path.read_text(encoding="utf-8")
    if MARK in text:
        text = text.split(MARK)[0].rstrip() + "\n\n"
    md_path.write_text(text.rstrip() + "\n\n" + section, encoding="utf-8")

    print(f"✅ 已并入 {len(comments)} 条留言 → {md_path.name}")
    print(
        f"   作者回复 {sum(len(c['replies']) for c in comments)} 条，"
        f"表情包 {len(img_map)}/{sticker_total} 张"
    )

    try:
        # 注意：本模块里也有个 render() 函数（负责拼留言 markdown），
        # 导入渲染模块必须用别名，否则会把那个函数遮住。
        from . import render as renderer

        html_path, pdf_path, _e, _m = renderer.convert(md_path, want_pdf=True)
        print(f"   HTML {html_path.stat().st_size / 1024:.0f}KB")
        if pdf_path:
            print(f"   PDF  {pdf_path.stat().st_size / 1024:.0f}KB")
    except Exception as e:  # noqa: BLE001
        print(f"   ⚠ HTML/PDF 重生成失败：{type(e).__name__}: {e}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
