<div align="center">

# 微信公众号文章保存

**中文** | [English](README.en.md)

把一篇公众号文章，一次存成三份：**单文件 HTML**、**A4 PDF**、**Markdown**。

纯 HTTP 抓取，不开浏览器，一篇 3～6 秒。排版按微信原文渲染，不走 Markdown 中转。

<sub>Python 3.9+ · Windows / macOS / Linux · 无需 API Key · 无登录态</sub>

[![Release](https://img.shields.io/github/v/release/SambooHe/Wechat-Articles-Save?color=0f766e)](https://github.com/SambooHe/Wechat-Articles-Save/releases/latest)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)


</div>

---

## 三份文件各干什么

<img src="docs/formats.png" width="760" alt="三种输出格式的用途对比">

| 格式 | 你会在什么时候用它 |
| --- | --- |
| `.html` | 发给别人、发到手机上、存进笔记软件——**一个文件就是全部**，图片都在里面，断网也能看 |
| `.pdf` | 转发、打印、归档。A4 版式，手机上随便哪个阅读器都能开 |
| `.md` | 喂给 AI 做摘要、进知识库、自己再编辑。纯文本，没有样式包袱 |

默认三份一起出，不逐次问你。只要 md 就加 `--no-html`，不要 PDF 就加 `--no-pdf`。

## 为什么不走「HTML → Markdown → HTML」

因为会**静默失真**。微信正文的排版几乎全靠内联 `style`——绿色代码块、彩色标题药丸、上标引用、`<br>` 硬换行、逐行引用链接。这些一旦经过 Markdown 中转全部丢失，而文件照样生成、大小也正常，你不翻页根本看不出来。

<img src="docs/fidelity.png" width="760" alt="走 Markdown 中转与用原始 DOM 渲染的差异">

所以本工具在抓取时另存一份 `content.html`（清洗后的原始正文 DOM），HTML / PDF 从这份渲染。**`content.html` 不要删**，删了就只能回落 Markdown，样式必然失真。

## 处理流程

<img src="docs/flow.png" width="700" alt="抓取、清洗、落盘、渲染的完整流程">

## 两种用法：独立程序 / AI 技能

同一个工具两种装法。**不装 AI agent 也能用**，它就是个普通程序。

### 方式一：装成独立程序

> **只想赶紧用？** 不想装 Python 环境，直接去 [Releases](https://github.com/SambooHe/Wechat-Articles-Save/releases/latest) 下 `wechat-save-gui.exe`，双击就能用。

#### 1. 一行安装

```bash
# 直接从 GitHub 装（推荐，装完就有 wechat-save 命令）
uv tool install git+https://github.com/SambooHe/Wechat-Articles-Save.git

# 或者
pipx install git+https://github.com/SambooHe/Wechat-Articles-Save.git

# 或者本地克隆后
git clone https://github.com/SambooHe/Wechat-Articles-Save.git
cd Wechat-Articles-Save && pip install -e .
```

#### 2. 图形界面：粘贴、点一下、完事

<img src="docs/gui.png?v=2" width="700" alt="图形界面：粘贴链接 → 开始保存 → 自动打开目录">

```bash
wechat-save gui        # 或 wechat-save-gui
```

粘链接 → 点「开始保存」→ 跑完自动打开输出目录。日志就在窗口里，出问题能直接看到。

#### 3. 命令行

```bash
wechat-save "https://mp.weixin.qq.com/s/xxxxxxxx"           # 存到 ~/微信文章存档
wechat-save "https://mp.weixin.qq.com/s/xxxxxxxx" ./存档     # 指定目录
wechat-save "https://mp.weixin.qq.com/s/xxxxxxxx" --no-pdf   # 只要 md + html
```

#### 4. 打成单文件 exe（给没装 Python 的人）

```bash
pip install "wechat-articles-save[exe]"    # 装 PyInstaller
python packaging/build_exe.py              # 在仓库根目录运行
```

产物在 `dist/`：

| 文件 | 大小 | 用途 |
| --- | --- | --- |
| `wechat-save-gui.exe` | 约 15 MB | 双击打开图形界面 |
| `wechat-save.exe` | 约 15 MB | 命令行 |

单文件、免安装、不需要 Python 环境，拷给别人就能用。

**PyInstaller 不能交叉编译**——出 Windows 的 exe 得在 Windows 上打，macOS / Linux 同理。想给三个平台都出包，就各打一次。

> 实测：Windows 上打包后 `wechat-save-gui.exe` 双击可用；`wechat-save.exe` 在 cmd 的 GBK 控制台下正常输出（emoji 会退化成 `?`，不影响功能）。

### 方式二：作为 AI 技能（WorkBuddy / Claude Code）

#### 1. 放进技能目录

```bash
git clone https://github.com/SambooHe/Wechat-Articles-Save.git \
  ~/.workbuddy-ai/skills/wechat-articles-save
```

Windows 上路径换成 `C:\Users\<你>\.workbuddy-ai\skills\wechat-articles-save`。

> 不放技能目录也能用。`scripts/` 下的四个文件是兼容入口，等价于 `wechat-save` 的四个子命令，老命令照旧能跑。

#### 2. 建独立虚拟环境

用 [uv](https://github.com/astral-sh/uv)（推荐，几秒装完）：

```bash
cd <skill>
uv venv .venv

# Windows
uv pip install --python .venv/Scripts/python.exe requests beautifulsoup4 markdownify markdown-it-py

# macOS / Linux
uv pip install --python .venv/bin/python requests beautifulsoup4 markdownify markdown-it-py
```

没有 uv 就用自带 venv：

```bash
python -m venv .venv
.venv/Scripts/python.exe -m pip install requests beautifulsoup4 markdownify markdown-it-py   # Windows
.venv/bin/python -m pip install requests beautifulsoup4 markdownify markdown-it-py           # macOS / Linux
```

#### 3. 确认有一个 Chromium 内核浏览器

PDF 靠它无头打印。Chrome / Edge / Chromium / Brave 任意一个即可，**脚本会自动探测三平台的常见安装位置和 PATH**，通常什么都不用配。

找不到、或装在非常规位置时，用环境变量指定：

```bash
# Windows（cmd）
set WX_PDF_BROWSER=C:\Program Files\Google\Chrome\Application\chrome.exe
# Windows（PowerShell）
$env:WX_PDF_BROWSER="C:\Program Files\Google\Chrome\Application\chrome.exe"
# macOS / Linux
export WX_PDF_BROWSER="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
```

没有浏览器也能用，加 `--no-pdf` 跳过打印，md 和 html 不受影响。

## 换到自己电脑上要改什么

**不用改代码。** 仓库里没有硬编码的绝对路径，也没有任何账号、密钥、Cookie。

| 你可能担心的 | 实际情况 |
| --- | --- |
| 绝对路径 | 全部用 `<skill>` 占位；脚本内部按 `__file__` 推算自己的位置 |
| 虚拟环境位置 | 自动识别 `.venv/Lib/site-packages`（Windows）与 `.venv/lib/python*/site-packages`（macOS / Linux） |
| 浏览器路径 | 三平台候选列表 + PATH 探测，可用 `WX_PDF_BROWSER` 覆盖 |
| 代理 | 不写死。走 `http_proxy` / `https_proxy` 环境变量，不设就直连 |
| 输出目录 | 图形界面默认 `~/微信文章存档`，命令行默认当前目录 `output/`，都能改 |
| 账号 / 密钥 | 一个都不需要。抓的是公开文章页，不登录 |
| Python 环境 | 装包或打 exe 都行；exe 完全不需要 Python |

## 命令细节

方式一装好后直接用 `wechat-save`。下面的 `$PY` 写法适用于「方式二」（克隆到本地、没装包）的情况：

```bash
# Windows
PY=".venv/Scripts/python.exe"
# macOS / Linux
PY=".venv/bin/python"
```

### 保存一篇文章（一条命令出齐三份）

```bash
"$PY" scripts/fetch_wx.py "https://mp.weixin.qq.com/s/xxxxxxxx" [输出目录]
```

- 省略输出目录时落到 `./output/`
- `--no-html` 只出 md；`--no-pdf` 出 md + html
- 退出码：0 成功，1 失败，2 参数或依赖有问题

跑完会自动自检，有问题打 `⚠` 行：

```
[  1.8s] 第 1 次请求 HTTP 200，4128306 字符，1.8s，正文=有
[  2.1s] ✅ 标题
[  2.1s]    公众号名 | 2026-12-09 20:14:00
[  2.1s]    正文 8421 字符，图片 12/12 张
[  4.3s]    HTML 1620KB（内嵌图 12）
[  6.1s]    PDF  2480KB
```

### 只补生成 HTML / PDF

历史文章、或手工改过 md 之后：

```bash
"$PY" scripts/md2html.py <md文件或文章目录> [--no-pdf]
```

给目录时转换该目录下所有 `.md`，一篇约 2 秒（含 PDF）。

### 体检已存档的文章（只读）

```bash
"$PY" scripts/verify.py <output 根目录或单篇目录>
```

逐篇检查：三份是否齐全、`content.html` 是否存在、HTML 是否走原始排版、有无 color-mix 残留、图片是否全内嵌、上标有没有丢、PDF 是不是空白。有问题退出码 1。

```
✅ 某篇文章标题
⚠ 另一篇文章
    - 缺 PDF
    - 有图片仍是远程链接（未内嵌）

通过 1/2
```

### 并入读者留言

```bash
"$PY" scripts/add_comments.py <文章目录> <评论txt> [--images=a.gif|b.jpg] [--dry-run]
```

在微信里把留言复制粘贴存成 txt，脚本整理成结构化留言（昵称 / 地区 / 时间 / 点赞 / 正文 / 作者回复 / 表情包），追加到 md 末尾的「## 读者留言」，并自动重生成 html + pdf。重复执行会替换旧章节，不会叠加。先加 `--dry-run` 看解析对不对。

解析靠「昵称 → 地区 → 时间 → [点赞] → 内容」这个三元组切分，微信复制出来就是这个结构，不要手工改格式。样例见 [`references/sample-comments.txt`](references/sample-comments.txt)。

## 产出结构

默认位置：图形界面存到 `~/微信文章存档`，命令行存到当前目录下 `output/`，都可以改。

```
output/
└── 文章标题/
    ├── 文章标题.html   ← 分享用（图片全内嵌）
    ├── 文章标题.pdf    ← 手机看 / 转发用
    ├── 文章标题.md     ← 归档用
    ├── content.html    ← 原始排版存档（HTML/PDF 的渲染源，勿删）
    └── images/
        ├── img_001.png
        └── img_002.jpg
```

## 关于评论区

**未登录拿不到。** 留言由 JS 异步加载，接口 `mp.weixin.qq.com/mp/appmsg_comment` 在无登录态时返回：

```json
{"base_resp":{"ret":-3,"errmsg":"no session","cookie_count":0}}
```

带 cookie jar 先访问文章页再请求，仍然 `no session`——服务器只种了 `rewardsn`，没有会话 cookie。

**只能拿到作者精选放出的留言**，未精选的在服务端就不下发，这不是技术问题。

所以本工具走「微信里复制 → `add_comments.py` 整理」这条路：零成本、可控、约 30 秒一篇。不建议抓包伪造登录态——PC 微信有证书校验，`uin` / `key` 有时效，维护成本高于收益。

## 常见问题

<details>
<summary><b>页面返回「未知错误」，只有 2KB 左右</b></summary>

微信的拦截页，不是网络故障。三个硬前提：桌面版 Chrome UA（含 `MicroMessenger` 的手机 UA 一律被拦）、`Referer: https://mp.weixin.qq.com/`、能连通 mp.weixin.qq.com。脚本已内置 3 个桌面 UA 轮换，三个都失败才报错。

</details>

<details>
<summary><b>PDF 没生成</b></summary>

找不到 Chromium 内核浏览器，或打印超时（90 秒）。按上面第 3 步设 `WX_PDF_BROWSER`，或加 `--no-pdf` 先要 md + html。

</details>

<details>
<summary><b>代码块变灰、上标丢了、「引用链接」挤成一段</b></summary>

`content.html` 缺失，HTML 回落到了 Markdown 渲染。别删这个文件；已经删了就重新抓一次。

</details>

<details>
<summary><b>图片没下载下来</b></summary>

微信懒加载占位图只有 179 字节，脚本按 < 500 字节判为占位图并跳过。真失败会打 `⚠ 图片 N 下载失败`，不影响正文和其他图片。

</details>

<details>
<summary><b>电脑上没有 Python，能用吗？</b></summary>

能。用 `packaging/build_exe.py` 打成单文件 exe（约 15 MB），拷到任何 Windows 机器上双击就能用，目标机器不需要装 Python。README 的「方式一 · 第 4 步」有完整命令。

</details>

<details>
<summary><b>能不能批量抓？</b></summary>

可以，一条命令一篇。文章页本身约 4MB（内联样式 + JS），这是速度下限，低于 3 秒不可能。

</details>

更多排查细节和实现原理见 [`references/troubleshooting.md`](references/troubleshooting.md)。

## 不适用范围

- 非 `mp.weixin.qq.com` 域名
- 需要登录态的私有文章
- 白名单转载文章

## 来源与致谢

抓取与 Markdown 转换部分源自 [**jackwener/wechat-article-to-markdown**](https://github.com/jackwener/wechat-article-to-markdown)（MIT），在其基础上重写了抓取层，并扩展了 HTML / PDF 输出、排版保真、存档体检与留言并入。

| 沿用的 | 本项目的改动 |
| --- | --- |
| 正文 DOM 解析思路、懒加载图修复、噪声节点移除 | 抓取方式从 Camoufox 改为 requests 直取，去掉浏览器依赖 |
| 图片扩展名推断与并发下载、链接替换 | 新增 `content.html` 原始排版存档，HTML/PDF 不再经 Markdown 中转 |
| markdownify 转换配置、Markdown 清理规则 | 新增单文件 HTML、A4 PDF、`verify.py`、`add_comments.py` |
| 输出目录与文件名规则、md 头部元信息格式 | 排版保真处理、跨平台改造、清除本机环境依赖 |

完整声明与上游 MIT 许可文本见 [NOTICE](NOTICE)。

## 文件说明

```
wechat_articles_save/          包本体（pip 安装的就是它）
  cli.py                       命令行入口：wechat-save
  gui.py                       图形界面：wechat-save-gui
  fetch.py                     抓取 + 出 md / html / pdf
  render.py                    从 md 或 content.html 补生成 html / pdf
  check.py                     存档体检（只读）
  comments.py                  读者留言结构化并入
packaging/                     打包成 exe 的启动器与构建脚本
scripts/                       兼容入口（等价于 wechat-save 的子命令）
SKILL.md                       技能说明（WorkBuddy / Claude Code 读取）
references/troubleshooting.md  故障排查与排版失真的坑
references/sample-comments.txt 留言解析样例（虚构数据）
docs/                          README 配图与界面截图
pyproject.toml                 包定义与命令注册
NOTICE                         第三方代码来源与上游 MIT 许可
```

## 说明

仅用于个人阅读与归档。请遵守微信公众平台服务条款与原作者版权，不要用于批量转载或再发布。抓取的是公开文章页，本项目不涉及任何登录凭据。

## License

MIT
