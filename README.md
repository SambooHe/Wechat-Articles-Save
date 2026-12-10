# samboo-wechat-save

把一篇微信公众号文章（`mp.weixin.qq.com/s/...`）一次存成三份：**单文件 HTML**、**A4 PDF**、**Markdown**，配图一并下载。

纯 HTTP 抓取，不启动浏览器，一篇 3～6 秒。

## 三份文件各干什么

| 格式 | 用途 |
| --- | --- |
| `.html` | 单文件、图片 base64 内嵌、点击放大、深色模式——发微信、发邮件、拷到手机都能直接打开 |
| `.pdf` | A4 打印版——手机阅读、正式转发 |
| `.md` | 纯文本——喂 AI、进知识库、二次编辑 |

## 为什么不是简单的 HTML → Markdown

微信正文的排版**几乎全靠内联 `style`**：绿色斜体代码块、彩色标题药丸、上标引用标记、`<br>` 硬换行、逐行引用链接。一旦走 Markdown 中转，这些全部丢失——文件照样生成、大小也正常，不翻页看不出来。

所以抓取时另存一份 `content.html`（清洗后的原始正文 DOM），HTML/PDF 从这份渲染，不走 Markdown。`content.html` 不能删，删了就只能回落 md 渲染，样式必然失真。

脚本已自动处理的坑（详见 `references/troubleshooting.md`）：

- `color-mix()` 背景 → 转 `rgba()`，否则无头打印判为无效值变灰块
- `<sup>` / `<sub>` → 补 `convert_sup/sub`，否则 markdownify 直接丢标签
- `<br>` 硬换行 → 去尾空格之前先转，否则多行压成一段
- 行内代码跨行 → ≤40 字符加 `white-space:nowrap`，否则一个绿块被折成两段
- 1×1 透明占位图 → 丢弃，不留远程链接

## 安装

作为 WorkBuddy / Claude Code 技能使用，放到技能目录：

```bash
git clone https://github.com/<you>/samboo-wechat-save.git ~/.workbuddy-ai/skills/samboo-wechat-save
```

建独立 venv（推荐 `uv`）：

```bash
uv venv "<skill>/.venv"
uv pip install --python "<skill>/.venv/Scripts/python.exe" \
  requests beautifulsoup4 markdownify markdown-it-py
```

macOS / Linux 把 `.venv/Scripts/python.exe` 换成 `.venv/bin/python`。

PDF 由本机 Edge / Chrome 无头打印，不需要额外安装。

## 用法

**保存一篇文章**（一条命令出齐 md + html + pdf）：

```bash
"$PY" "<skill>/scripts/fetch_wx.py" "<微信文章URL>" [输出目录]
```

- 第二个参数省略时输出到 `<cwd>/output/`
- `--no-html` 只出 md；`--no-pdf` 出 md + html

**只补生成 HTML/PDF**（历史文章、或手工改过 md 之后）：

```bash
"$PY" "<skill>/scripts/md2html.py" <md文件或文章目录> [--no-pdf]
```

**体检已存档的文章**（只读，不改文件）：

```bash
"$PY" "<skill>/scripts/verify.py" <output 根目录或单篇目录>
```

逐篇检查三份齐全、`content.html` 存在、HTML 走的是原始排版、无 color-mix 残留、图片全内嵌、上标没丢、PDF 不是空白。有问题退出码 1。

**并入读者留言**：

```bash
"$PY" "<skill>/scripts/add_comments.py" <文章目录> <评论txt> [--images=a.gif|b.jpg] [--dry-run]
```

把微信里看到的留言复制粘贴存成 txt，脚本整理成结构化留言（昵称 / 地区 / 时间 / 点赞 / 正文 / 作者回复 / 表情包），追加到 md 末尾的「## 读者留言」章节，并自动重生成 html + pdf。重复执行会替换旧章节，不会叠加。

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

## 关于评论区（实测结论）

**未登录拿不到。** 留言由 JS 异步加载，接口在无登录态时返回 `{"base_resp":{"ret":-3,"errmsg":"no session"}}`。带 cookie jar 先访问文章页再请求仍然 `no session`——服务器只种了 `rewardsn`，没有会话 cookie。

**只能拿到作者精选放出的留言**，未精选的在服务端就不下发，这不是技术问题。

所以本项目走「微信里复制 → `add_comments.py` 整理」这条路，零成本、可控，约 30 秒/篇。不抓包伪造登录态：PC 微信有证书校验，`uin`/`key` 有时效，维护成本高于收益。

## 不适用范围

- 非 `mp.weixin.qq.com` 域名
- 需要登录态的私有文章
- 白名单转载文章

## 文件说明

```
SKILL.md                     技能说明（WorkBuddy / Claude Code 读取）
scripts/fetch_wx.py          抓取 + 出 md/html/pdf
scripts/md2html.py           从 md 或 content.html 补生成 html/pdf
scripts/verify.py            存档体检
scripts/add_comments.py      读者留言结构化并入
references/troubleshooting.md  故障排查与排版失真的坑
references/sample-comments.txt 留言解析样例
```

## 免责

仅用于个人阅读与归档。请遵守微信公众平台的服务条款与原作者版权，不要用于批量转载或再发布。
