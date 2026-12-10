---
name: wechat-articles-save
description: 保存微信公众号文章（mp.weixin.qq.com）为三份可长期留存的文件——单文件 HTML（图片内嵌、点击放大、可跨设备分享）、PDF（A4 打印版）、Markdown（归档/喂 AI），配图同时下载到 images/。HTML/PDF 按微信原始排版渲染（绿色代码块、彩色标题、上标引用、逐行引用链接都保真），不走 Markdown 中转。当用户给出公众号文章链接并要求保存文章、存档、转 Markdown、提取正文、下载配图，或要求"要能分享/发到手机上的版本"时使用。关键词：微信文章、公众号、保存文章、文章存档、转 markdown、html、pdf、单文件、分享、排版、样式、保真。
version: "1.3.0"
author: SambooHe
agent_created: true
---

# 微信公众号文章保存

把一篇公众号文章存成三份，一次到位，不需要二次处理。纯 HTTP 抓取，不启动浏览器，3～6 秒一篇。

## 固定约定：每篇都出三份，不用问

Markdown 只适合本机阅读，分享和跨设备要单文件。因此默认一次产出：

| 格式 | 用途 |
| --- | --- |
| `.html` | 单文件、图片 base64 内嵌、点击放大、深色模式——发微信、发邮件、拷到手机都能直接打开 |
| `.pdf` | A4 打印版——手机阅读、正式转发 |
| `.md` | 纯文本——喂 AI、进知识库、二次编辑 |

不省略、不逐次征求确认。只有用户明确说"只要 md"或"不用 PDF"时才用 `--no-html` / `--no-pdf` 关掉。

## 何时使用

- 给了 `mp.weixin.qq.com/s/...` 链接，要保存 / 存档 / 转 Markdown
- 要把文章喂给 AI 做摘要、进知识库
- 要批量保存文章配图
- 要一份能发到手机或转给别人的版本

不适用：非 `mp.weixin.qq.com` 域名；需要登录态的私有文章、白名单转载文章。

## 环境

技能自带独立 venv，不依赖其他工具：

```
<skill>/.venv/Scripts/python.exe      # Windows
<skill>/.venv/bin/python             # macOS / Linux
```

`<skill>` 指本技能所在目录，例如 `~/.workbuddy-ai/skills/wechat-articles-save`。

依赖：requests、beautifulsoup4、markdownify、markdown-it-py。换机器时重建：

```bash
uv venv "<skill>/.venv"
# Windows
uv pip install --python "<skill>/.venv/Scripts/python.exe" requests beautifulsoup4 markdownify markdown-it-py
# macOS / Linux
uv pip install --python "<skill>/.venv/bin/python" requests beautifulsoup4 markdownify markdown-it-py
```

PDF 由本机 Edge/Chrome 无头打印，无需额外安装。

已经 `pip install` 过这个包的话，直接用 `wechat-save` 命令，效果完全一样，不用管 venv：

```bash
wechat-save "<微信文章URL>" [输出目录]
wechat-save gui        # 图形界面
```

## 怎么跑

**保存一篇文章**：

```bash
PY="<skill>/.venv/Scripts/python.exe"
"$PY" "<skill>/scripts/fetch_wx.py" "<微信文章URL>" [输出目录]
```

`scripts/` 下四个文件都是兼容入口，等价于 `wechat-save` 的四个子命令；真正的实现在
`wechat_articles_save/` 包里。两种调用方式结果一致，按手头方便选。

- 第二个参数省略时输出到 `<cwd>/output/`
- 一条命令出齐 md + html + pdf
- 参数：`--no-html` 只出 md；`--no-pdf` 出 md+html

**只补生成 HTML/PDF**（历史文章、或手工改过 md 之后）：

```bash
"$PY" "<skill>/scripts/md2html.py" <md文件或文章目录> [--no-pdf]
```

给目录时转换该目录下所有 `.md`，一篇约 2 秒（含 PDF）。

**体检已存档的文章**（只读，不改文件）：

```bash
"$PY" "<skill>/scripts/verify.py" <output 根目录或单篇目录>
```

**并入读者留言**（评论区需人工取，见下节）：

```bash
"$PY" "<skill>/scripts/add_comments.py" <文章目录> <评论txt> [--images=a.gif|b.jpg] [--dry-run]
```

把微信里看到的留言复制粘贴存成 txt，脚本整理成结构化留言（昵称 / 地区 / 时间 / 点赞 /
正文 / 作者回复 / 表情包），追加到 md 末尾的「## 读者留言」章节，并自动重生成 html + pdf。
重复执行会替换旧章节，不会叠加。`--dry-run` 只打印预览，用来核对解析是否正确。

微信复制出来的真实结构是「昵称 → 地区 → 时间 → [点赞数] → 内容」，作者回复则是
「昵称 → 作者 → 时间 → [点赞数] → 内容」。脚本靠这个三元组切分，不要手工改格式。

表情包在文本里只留下「动画表情」三个字，图片需要另外提供：按出现顺序用 `|` 分隔传给
`--images`，脚本会复制到 `images/comment_sticker_NN.*` 并内嵌进 html。

真实粘贴样例见 `references/sample-comments.txt`（8 条留言、4 条作者回复、3 处表情包），
解析结果不符合预期时拿它对照。

## 关于评论区（2026-12-09 实测）

**未登录拿不到。** 留言由 JS 异步加载，接口
`https://mp.weixin.qq.com/mp/appmsg_comment?action=getcomment&__biz=...&appmsgid=...&comment_id=...`
在无登录态时返回：

```json
{"base_resp":{"ret":-3,"errmsg":"no session","cookie_count":0}}
```

带 cookie jar 先访问文章页再请求，仍然 `no session`——服务器只种了 `rewardsn`，没有会话 cookie。

**只能拿到作者精选放出的留言。** 未精选的留言在服务端就不下发，任何手段都取不到，这不是技术问题。

三条路对比：

| 路径 | 适用 | 成本 | 结论 |
| --- | --- | --- | --- |
| 微信里复制 → `add_comments.py` 整理 | 别人的号 | 约 30 秒/篇 | **推荐**，零成本、可控 |
| 官方 `cgi-bin/comment/list` | 仅自己的号 | 需企业认证 + `msg_data_id` | 对别人的号完全用不了 |
| 第三方数据接口 | 公开文章 | 付费 API Key | 预算敏感，不考虑 |

不要尝试抓包伪造登录态：PC 微信有证书校验，`uin`/`key` 有时效，维护成本高于收益。

## 排版保真（已逐项验收）

微信正文的排版**几乎全靠内联 `style`**：绿色斜体代码块、彩色标题药丸、上标引用标记、
`<br>` 硬换行、逐行引用链接。**一旦走 Markdown 中转，这些全部丢失**——文件照样生成、
大小也正常，不翻页看不出来。所以：

- 抓取时另存一份 `content.html`（清洗后的原始正文 DOM），**HTML/PDF 从这份渲染**，
  不走 Markdown。没有 `content.html` 的老文章才回落到 md 渲染。
- Markdown 只作纯文本归档，上标写成 `<sup>[1]</sup>`，换行写成 `<br>`。
- `content.html` 不能删：删了就只能走 Markdown，样式必然失真。

脚本已自动处理，不需要人工干预：

| 项 | 处理 |
| --- | --- |
| `color-mix()` 背景 | 转 `rgba()`，否则无头打印判为无效值 → 灰块 |
| 深灰正文色 / 品牌绿 | 换 `var(--wx-fg)` / `var(--wx-green)`，深色模式可读 |
| `<sup>` `<sub>` | 补 `convert_sup/sub`，否则 markdownify 直接丢标签 |
| `<br>` 硬换行 | 去尾空格之前先转 `<br>`，否则多行压成一段 |
| 行内代码跨行 | ≤40 字符加 `white-space:nowrap`，否则一个绿块被折成两个 |
| 1×1 透明占位图 | 直接丢弃，不留远程链接 |
| `data-*` / `class` / `id` | 清掉，只留 `style` 和图片 `src` |

**每次产出后自动自检**（`fetch_wx.py` 末尾打印，有问题是 `⚠` 行）：color-mix 残留、
图片未内嵌、上标丢失、PDF 缺失或过小。

**人工抽检**（改完必看这几处）：把 PDF 转图，翻到有代码块和
"引用链接"的页，确认四件事——绿色代码块是浅绿底不是灰底、代码块没被拆成两段、
`[1]`~`[6]` 是上标、引用链接一条一行。

```bash
"$PY" -c "import pymupdf;d=pymupdf.open(r'<pdf>');[d[i].get_pixmap(dpi=110).save(rf'p{i}.png') for i in range(d.page_count)]"
```

深色模式：把 HTML 里的 `@media (prefers-color-scheme: dark)` 换成 `@media all`
再截图，确认没有深色字压深色底。

**批量体检**（重做历史文章、或怀疑某一篇有问题时）：

```bash
"$PY" "<skill>/scripts/verify.py" <output 根目录或单篇目录>
```

只读不改，逐篇检查三份齐全、`content.html` 存在、HTML 走的是原始排版、无 color-mix
残留、图片全内嵌、上标没丢、PDF 不是空白。有问题退出码 1。

## 产出结构

```
output/
└── <文章标题>/
    ├── <文章标题>.html   ← 分享用
    ├── <文章标题>.pdf    ← 手机看/转发用
    ├── <文章标题>.md     ← 归档用
    ├── content.html      ← 原始排版存档（HTML/PDF 的渲染源，勿删）
    └── images/
        ├── img_001.png
        └── ...
```

## 工作流程

1. 校验 URL 形如 `https://mp.weixin.qq.com/s/...`，不是就先要正确链接。
2. 确定输出目录。用户没说就放工作区 `output/` 下。
3. 执行 `fetch_wx.py`，一条命令出齐三份。
4. 看末尾自检：出现 `⚠` 行就照着上面「排版保真」排查，不要跳过不提。
5. 核对三份是否都在、大小是否合理。缺 PDF 通常是找不到浏览器，要如实说明。
6. 回报：标题、公众号名、发布时间、字符数、图片张数、HTML/PDF 大小。
7. `present_files` 优先给 `.html`（预览面板可直接看），再给 `.pdf`；md 与 images 只说明位置。

## 故障排查

抓取失败、页面返回"未知错误"、PDF 没生成、图片缺失——先读 `references/troubleshooting.md`。
里面记了 HTTP 直取的三条硬前提、性能基线、为什么不能用浏览器方案，以及排版失真的
六个坑与对应改法。

## 铁律

1. **每篇默认三份（md + html + pdf），不省略、不询问。**
2. 正文必须来自实际抓取结果。抓取失败就报失败，绝不根据标题推测或补写内容。
3. 三份里任何一份没生成成功，都要在回报里明说，不能让用户以为齐了。
4. 不为了"跑通"而降低抓取标准（例如拿手机 UA 硬撞、跳过图片下载）。
5. **样式对不上微信原文，先查 `content.html` 有没有生成**。删了它或回落到 md 渲染，
   绿色代码块、上标、逐行引用链接必然全丢。
6. 自检 `⚠` 不能静默带过——要么修掉，要么在回报里写清楚哪里不对。

## 来源

抓取与 Markdown 转换部分源自 [jackwener/wechat-article-to-markdown](https://github.com/jackwener/wechat-article-to-markdown)（MIT）。
本项目重写了抓取层（Camoufox → requests 直取），并新增 `content.html` 原始排版存档、单文件 HTML、A4 PDF、
存档体检与留言并入。完整声明与上游许可文本见仓库根目录 `NOTICE`。
