<div align="center">

# WeChat Articles Save

[中文](README.md) | **English**

Save a WeChat Official Account article as three durable files in one shot: **single-file HTML**, **A4 PDF**, and **Markdown**.

Pure HTTP fetching — no browser, no login. About 3–6 seconds per article. Layout is rendered from the original DOM, never round-tripped through Markdown.

<sub>Python 3.9+ · Windows / macOS / Linux · No API key · No login</sub>

[![Release](https://img.shields.io/github/v/release/SambooHe/Wechat-Articles-Save?color=0f766e)](https://github.com/SambooHe/Wechat-Articles-Save/releases/latest)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)


</div>

---

## What you get

<img src="docs/formats.png" width="760" alt="Three output formats and what they are for">

| Format | When you'd use it |
| --- | --- |
| `.html` | Send it to someone, push it to your phone, drop it in a notes app — **one file is the whole thing**, images included, works offline |
| `.pdf` | Forward it, print it, archive it. A4 layout, opens in any phone reader |
| `.md` | Feed it to an AI, ingest into a knowledge base, edit it yourself. Plain text, no styling baggage |

All three are produced by default. Add `--no-html` for Markdown only, or `--no-pdf` to skip printing.

## Why not "HTML → Markdown → HTML"

Because it **fails silently**. WeChat article layout lives almost entirely in inline `style` attributes — green code blocks, colored heading pills, superscript citations, `<br>` hard breaks, one-link-per-line reference lists. All of it is lost in a Markdown round-trip, while the file still gets written at a plausible size. You won't notice unless you scroll.

<img src="docs/fidelity.png" width="760" alt="Markdown round-trip versus rendering the original DOM">

So the tool saves a `content.html` alongside (the cleaned original body DOM) and renders HTML/PDF from it. **Don't delete `content.html`** — without it, rendering falls back to Markdown and the styling is gone.

## Pipeline

<img src="docs/flow.png" width="700" alt="Fetch, clean, write, render">

## Two ways to use it: standalone program or AI skill

Same tool, two install paths. **It works without any AI agent** — it's just a program.

### Option A: as a standalone program

> **Just want it working?** Skip the Python setup and grab `wechat-save-gui.exe` from [Releases](https://github.com/SambooHe/Wechat-Articles-Save/releases/latest) — double-click and go.

#### 1. One-line install

```bash
# Straight from GitHub (gives you the wechat-save command)
uv tool install git+https://github.com/SambooHe/Wechat-Articles-Save.git

# or
pipx install git+https://github.com/SambooHe/Wechat-Articles-Save.git

# or clone and install editable
git clone https://github.com/SambooHe/Wechat-Articles-Save.git
cd Wechat-Articles-Save && pip install -e .
```

#### 2. GUI: paste, click, done

<img src="docs/gui.png?v=2" width="700" alt="GUI: paste a link, hit save, the output folder opens">

```bash
wechat-save gui        # or: wechat-save-gui
```

Paste the link → click **开始保存** (Save) → the output folder opens when it finishes. The log pane shows everything, so failures are visible instead of mysterious.

#### 3. Command line

```bash
wechat-save "https://mp.weixin.qq.com/s/xxxxxxxx"           # saves to ~/微信文章存档
wechat-save "https://mp.weixin.qq.com/s/xxxxxxxx" ./archive  # custom folder
wechat-save "https://mp.weixin.qq.com/s/xxxxxxxx" --no-pdf   # md + html only
```

#### 4. Build a single-file executable (for machines without Python)

```bash
pip install "wechat-articles-save[exe]"    # installs PyInstaller
python packaging/build_exe.py              # run from the repo root
```

Output lands in `dist/`:

| File | Size | Purpose |
| --- | --- | --- |
| `wechat-save-gui.exe` | ~15 MB | Double-click for the GUI |
| `wechat-save.exe` | ~15 MB | Command line |

Single file, no install, no Python required on the target machine — copy it to anyone.

**PyInstaller cannot cross-compile.** A Windows exe must be built on Windows; macOS and Linux likewise. Build once per platform you care about.

> Verified: on Windows the packaged GUI launches on double-click, and `wechat-save.exe` runs correctly in a GBK console (emoji degrade to `?`, functionality unaffected).

### Option B: as an AI skill (WorkBuddy / Claude Code)

#### 1. Drop it into your skills directory

```bash
git clone https://github.com/SambooHe/Wechat-Articles-Save.git \
  ~/.workbuddy-ai/skills/wechat-articles-save
```

On Windows that's `C:\Users\<you>\.workbuddy-ai\skills\wechat-articles-save`.

> You don't have to put it in a skills directory. The four files under `scripts/` are compatibility shims equivalent to the `wechat-save` subcommands, so the older invocation style keeps working.

#### 2. Create a virtual environment

Using [uv](https://github.com/astral-sh/uv) (recommended, takes seconds):

```bash
cd <skill>
uv venv .venv

# Windows
uv pip install --python .venv/Scripts/python.exe requests beautifulsoup4 markdownify markdown-it-py

# macOS / Linux
uv pip install --python .venv/bin/python requests beautifulsoup4 markdownify markdown-it-py
```

Without uv, use the stdlib:

```bash
python -m venv .venv
.venv/Scripts/python.exe -m pip install requests beautifulsoup4 markdownify markdown-it-py   # Windows
.venv/bin/python -m pip install requests beautifulsoup4 markdownify markdown-it-py           # macOS / Linux
```

#### 3. Make sure a Chromium-based browser exists

PDF output is produced by headless printing. Any of Chrome / Edge / Chromium / Brave works, and **the tool auto-detects the usual install locations on all three platforms plus `PATH`** — usually nothing to configure.

If yours lives somewhere unusual, point at it explicitly:

```bash
# Windows (cmd)
set WX_PDF_BROWSER=C:\Program Files\Google\Chrome\Application\chrome.exe
# Windows (PowerShell)
$env:WX_PDF_BROWSER="C:\Program Files\Google\Chrome\Application\chrome.exe"
# macOS / Linux
export WX_PDF_BROWSER="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
```

No browser at all? Add `--no-pdf`; Markdown and HTML are unaffected.

## What you need to change on your machine

**Nothing in the code.** There are no hardcoded absolute paths, no accounts, no keys, no cookies.

| Worry | Reality |
| --- | --- |
| Absolute paths | All written as `<skill>`; scripts derive their own location from `__file__` |
| Virtualenv location | Auto-detects `.venv/Lib/site-packages` (Windows) and `.venv/lib/python*/site-packages` (macOS / Linux) |
| Browser path | Candidate list per platform + `PATH` lookup, overridable with `WX_PDF_BROWSER` |
| Proxy | Not hardcoded. Uses `http_proxy` / `https_proxy`; direct connection otherwise |
| Output folder | GUI defaults to `~/微信文章存档`, CLI to `./output`; both are configurable |
| Accounts / keys | None. It fetches public article pages without logging in |
| Python runtime | Install the package or build the exe; the exe needs no Python at all |

## Command reference

With Option A installed, use `wechat-save` directly. The `$PY` style below is for Option B (cloned locally, package not installed):

```bash
# Windows
PY=".venv/Scripts/python.exe"
# macOS / Linux
PY=".venv/bin/python"
```

### Save an article (all three files)

```bash
"$PY" scripts/fetch_wx.py "https://mp.weixin.qq.com/s/xxxxxxxx" [output-dir]
```

- Output defaults to `./output/` when omitted
- `--no-html` for Markdown only; `--no-pdf` for Markdown + HTML
- Exit codes: 0 success, 1 failure, 2 bad arguments or missing dependencies

A self-check runs at the end; anything suspicious is reported as a `⚠` line:

```
[  1.8s] 第 1 次请求 HTTP 200，4128306 字符，1.8s，正文=有
[  2.1s] ✅ 标题
[  2.1s]    公众号名 | 2026-12-09 20:14:00
[  2.1s]    正文 8421 字符，图片 12/12 张
[  4.3s]    HTML 1620KB（内嵌图 12）
[  6.1s]    PDF  2480KB
```

### Regenerate HTML / PDF only

For archived articles, or after editing the Markdown by hand:

```bash
"$PY" scripts/md2html.py <md-file-or-directory> [--no-pdf]
```

Point it at a directory and it converts every `.md` inside, about 2 seconds each including PDF.

### Check an archive (read-only)

```bash
"$PY" scripts/verify.py <output-root-or-article-dir>
```

Per article it checks: all three files present, `content.html` exists, HTML rendered from the original DOM, no leftover `color-mix`, every image embedded, superscripts intact, PDF not blank. Exits 1 if anything is wrong.

```
✅ 某篇文章标题
⚠ 另一篇文章
    - 缺 PDF
    - 有图片仍是远程链接（未内嵌）

通过 1/2
```

### Merge in reader comments

```bash
"$PY" scripts/add_comments.py <article-dir> <comments.txt> [--images=a.gif|b.jpg] [--dry-run]
```

Copy the comments from WeChat into a text file; the script structures them (nickname / region / time / likes / body / author reply / stickers), appends a `## 读者留言` section to the Markdown, and regenerates HTML + PDF. Re-running replaces the section rather than duplicating it. Start with `--dry-run` to confirm parsing.

Parsing relies on the `nickname → region → time → [likes] → body` grouping that WeChat's copy produces — don't hand-edit the format. See [`references/sample-comments.txt`](references/sample-comments.txt) for a sample.

## Output structure

Default locations: the GUI saves to `~/微信文章存档`, the CLI to `./output`. Both are configurable.

```
output/
└── <article-title>/
    ├── <article-title>.html   ← for sharing (images embedded)
    ├── <article-title>.pdf    ← for phone reading / forwarding
    ├── <article-title>.md     ← for archiving
    ├── content.html           ← original layout snapshot (render source — don't delete)
    └── images/
        ├── img_001.png
        └── img_002.jpg
```

## About comments

**Not available without a login.** Comments load asynchronously; the endpoint `mp.weixin.qq.com/mp/appmsg_comment` returns this when there's no session:

```json
{"base_resp":{"ret":-3,"errmsg":"no session","cookie_count":0}}
```

Visiting the article first with a cookie jar doesn't help either — the server only sets `rewardsn`, no session cookie.

**Only comments the author chose to feature are retrievable.** Unfeatured comments never leave the server; that's not a technical limitation to work around.

So this project takes the "copy from WeChat → `add_comments.py`" route: free, predictable, about 30 seconds per article. Spoofing a logged-in session isn't worth it — the desktop WeChat client uses certificate pinning, and `uin` / `key` expire.

## FAQ

<details>
<summary><b>The page returns "未知错误" and is only ~2KB</b></summary>

That's WeChat's interstitial, not a network problem. Three hard requirements: a desktop Chrome UA (any mobile UA containing `MicroMessenger` is blocked), `Referer: https://mp.weixin.qq.com/`, and reachability of mp.weixin.qq.com. The script rotates three desktop UAs and only fails when all three do.

</details>

<details>
<summary><b>No PDF was produced</b></summary>

No Chromium-based browser found, or printing timed out (90s). Set `WX_PDF_BROWSER` as shown in step 3, or add `--no-pdf` and take Markdown + HTML.

</details>

<details>
<summary><b>Code blocks went grey, superscripts vanished, reference links collapsed into one paragraph</b></summary>

`content.html` is missing, so HTML fell back to Markdown rendering. Don't delete that file; if it's already gone, re-fetch the article.

</details>

<details>
<summary><b>Some images weren't downloaded</b></summary>

WeChat's lazy-load placeholders are 179 bytes; anything under 500 bytes is treated as a placeholder and skipped. Genuine failures print `⚠ 图片 N 下载失败` and don't affect the rest.

</details>

<details>
<summary><b>My machine has no Python — can I still use it?</b></summary>

Yes. Build the single-file exe with `packaging/build_exe.py` (about 15 MB) and copy it to any Windows machine; it needs no Python there. Full command in Option A, step 4.

</details>

<details>
<summary><b>Can it batch?</b></summary>

One command per article. The article page itself is ~4 MB of inline styles and JS — that's the floor, so under 3 seconds isn't happening.

</details>

More troubleshooting notes and implementation details: [`references/troubleshooting.md`](references/troubleshooting.md).

## Not supported

- Domains other than `mp.weixin.qq.com`
- Private articles that require a login
- Whitelisted reposts

## Credits

The fetching and Markdown conversion parts are derived from [**jackwener/wechat-article-to-markdown**](https://github.com/jackwener/wechat-article-to-markdown) (MIT). This project rewrote the fetch layer and added HTML/PDF output, layout fidelity, archive checking and comment merging.

| Inherited | Added here |
| --- | --- |
| Body DOM parsing, lazy-image fixup, noise-node removal | Fetching moved from Camoufox to plain `requests` — no browser dependency |
| Image extension detection, concurrent download, link rewriting | `content.html` layout snapshot; HTML/PDF no longer go through Markdown |
| markdownify config, Markdown cleanup rules | Single-file HTML, A4 PDF, `verify.py`, `add_comments.py` |
| Output naming rules, Markdown front-matter format | Layout-fidelity fixes, cross-platform support, no machine-specific config |

Full statement and the upstream MIT license text: [NOTICE](NOTICE).

## Repository layout

```
wechat_articles_save/          the package (this is what pip installs)
  cli.py                       command line: wechat-save
  gui.py                       GUI: wechat-save-gui
  fetch.py                     fetch + produce md / html / pdf
  render.py                    regenerate html / pdf from md or content.html
  check.py                     archive checking (read-only)
  comments.py                  reader comment structuring
packaging/                     PyInstaller launchers and build script
scripts/                       compatibility shims (equivalent to subcommands)
SKILL.md                       skill description (read by WorkBuddy / Claude Code)
references/troubleshooting.md  troubleshooting and layout pitfalls
references/sample-comments.txt sample comment paste (fictional data)
docs/                          README images and GUI screenshot
pyproject.toml                 package definition and command registration
NOTICE                         third-party attribution and upstream MIT license
```

## Disclaimer

For personal reading and archiving. Respect the WeChat Open Platform terms of service and the original author's copyright; don't use it for bulk reposting or redistribution. It fetches public article pages and never touches login credentials.

## License

MIT
