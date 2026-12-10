#!/usr/bin/env python
"""兼容入口 —— 只补生成 html / pdf。

等价于：
    wechat-save render <md文件或目录> [--no-pdf]

真正的实现在 wechat_articles_save/render.py。保留本文件是为了 SKILL.md 里的旧命令继续可用。
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from wechat_articles_save.render import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
