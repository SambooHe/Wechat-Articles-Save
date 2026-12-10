# 故障排查与原理记录

## 一、抓取失败的排查顺序

### 1. 页面返回"未知错误"（约 2.2KB）

微信的拦截页，不是网络问题。三个硬前提缺一个就中招：

| 前提 | 值 |
| --- | --- |
| User-Agent | 桌面版 Chrome。手机 UA（含 `MicroMessenger`）和无 UA 一律被拦 |
| Referer | `https://mp.weixin.qq.com/` |
| 网络 | 能直连 mp.weixin.qq.com；若本机需代理，`requests` 会自动读 `http_proxy` / `https_proxy` 环境变量 |

`fetch_wx.py` 已内置 3 个桌面 UA 轮换，三个都失败才会报错。

### 2. 取到了页面但没正文

- 判断依据：`len(html) > 10000` 且含 `js_content`
- 常见原因：文章被删除、仅粉丝可见、白名单转载需登录态
- 处理：如实告知，不要绕过

### 3. 图片下载失败

- 微信懒加载占位图只有 **179 字节**，脚本按 <500 字节判为占位图并跳过，md 里保留远程链接
- 真失败会在日志里打 `⚠ 图片 N 下载失败`，不影响正文和其他图片

### 4. PDF 没生成

- 原因：找不到 Chromium 内核浏览器，或打印超时（90 秒）
- 检查：确认装了 Chrome / Edge / Chromium 之一，或直接指定路径

  ```bash
  # Windows
  set WX_PDF_BROWSER=C:\Program Files\Google\Chrome\Application\chrome.exe
  # macOS / Linux
  export WX_PDF_BROWSER="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
  ```

  脚本会自动探测 Windows / macOS / Linux 的常见安装位置和 PATH。
- 影响：只有 PDF 缺失，md 和 html 正常。加 `--no-pdf` 可以主动跳过这一步。

## 二、性能基线（2026-12-09 实测）

| 环节 | 耗时 |
| --- | --- |
| HTTP 直取 4MB 页面 | 1～5 秒 |
| 解析 + 转 Markdown | 0.3 秒 |
| 图片并发下载（6 路） | 0.3～1 秒 |
| HTML 生成 | 0.3 秒 |
| PDF 打印（Edge 冷启动） | 1.5～2.5 秒 |
| **合计** | **3～6 秒/篇** |

微信文章页本身约 4MB（内联样式＋JS），这是下限。低于 3 秒不可能。

## 三、为什么弃用浏览器方案（Camoufox / Playwright）

早期版本走 Camoufox（Playwright + 反检测 Firefox），实测不可用：

```
[  8.1s] launched            ← 浏览器起来了（进程 205MB 内存）
[ 100.0s] HARD TIMEOUT 100s  ← browser.new_page() 始终没返回
```

- 卡点在 `browser.new_page()`，不是网络、不是代理、不是内核损坏
- 原 CLI 没有任何超时保护，于是整条链路无限挂起（实测 6 分钟未完成）
- 指纹浏览器对本场景没有价值：微信拦的是 UA 和 Referer，不是浏览器指纹

结论：`requests` 带桌面 UA 直取即可，快 60 倍以上，且行为可预测。

## 四、HTML 输出的实现要点

- 图片转 base64 内嵌，单文件可离线打开；体积约为原图的 1.33 倍
- 点击图片全屏放大（lightbox），Esc 或点击关闭——表格截图缩小后字小，需要这个
- 深色模式靠 `prefers-color-scheme`，无 JS 依赖
- 手机 / 平板 / 桌面三档实测 `scrollWidth == clientWidth`，无横向溢出
- `@media print` 控制分页：图片不跨页断裂、标题不落页尾、表格强制 `display:table`

## 五、验证工具（可选）

排查版式问题时可用：

- **PDF 转图**：`pymupdf`（`uv pip install pymupdf`），读页数、导图、抽文本
- **真实移动视口**：Chromium 的 `--window-size` 在 `headless=new` 下**不生效**，直接截图会误判为"溢出"。要用 CDP：
  ```
  <浏览器> --headless=new --remote-debugging-port=9333 --user-data-dir=<tmp> about:blank
  → Emulation.setDeviceMetricsOverride(width=390, height=900, mobile=true)
  → Runtime.evaluate: document.documentElement.scrollWidth
  ```
  依赖 `websocket-client`。

## 六、排版保真的三个坑（实测修）

实测反馈：绿色代码块变成灰块、上标丢了、"引用链接"六行压成一段。根因同一个——
HTML/PDF 原来是从 Markdown 重新渲染的，微信的内联样式在 md 中转时全丢。

**修法**：抓取时另存 `content.html`（清洗后的原始 DOM），`md2html.py` 优先用它渲染；
`color-mix()` 换成 `rgba()`；`color` 里的深灰/品牌绿换成 `var(--wx-fg)` / `var(--wx-green)`。

| 症状 | 根因 | 处理 |
| --- | --- | --- |
| 代码块灰色、不是微信的浅绿 | `color-mix(in srgb, #009874 8%, transparent)` 在打印/旧内核里被判无效值 | 正则换成 `rgba(0,152,116,.08)` |
| 上标 `[1]` 变普通文字 | markdownify 没有 `convert_sup`，标签被丢弃、只留文本 | 子类化 `MarkdownConverter` 补 `convert_sup` / `convert_sub` |
| "引用链接"六行并成一段 | markdownify 用行尾两空格表示 `<br>`，被去尾空格的正则吃掉了 | 去尾空格之前先把 `[ \t]{2,}\n` 换成 `<br>\n` |
| 深色模式看不清 | 内联 `color: #3f3f3f` 是硬编码的 | 换成主题变量，深色下自动转浅 |
| 一个绿色代码块被折成两段 | 行内 `code` 默认可断行 | 长度 ≤40 字符的 `code` 加 `white-space: nowrap` |

改完必须回看 PDF 页面图核对，别只看文件大小。

## 七、换机器时的重建步骤

1. 复制整个 skill 目录（`.venv` 不要复制，平台相关）
2. 重建环境：
   ```bash
   uv venv "<skill>/.venv"
   # Windows
   uv pip install --python "<skill>/.venv/Scripts/python.exe" requests beautifulsoup4 markdownify markdown-it-py
   # macOS / Linux
   uv pip install --python "<skill>/.venv/bin/python" requests beautifulsoup4 markdownify markdown-it-py
   ```
3. 确认 Chrome / Edge / Chromium 至少有一个（PDF 需要，没有就加 `--no-pdf`）
4. 跑一篇测试，确认三份齐全
