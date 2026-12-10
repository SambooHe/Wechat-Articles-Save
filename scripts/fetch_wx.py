#!/usr/bin/env python
"""兼容入口 —— 保存一篇文章（md + html + pdf）。

等价于：
    wechat-save "<url>" [输出目录]

真正的实现在 wechat_articles_save/fetch.py。保留本文件是为了 SKILL.md 里的旧命令继续可用。
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from wechat_articles_save.fetch import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
