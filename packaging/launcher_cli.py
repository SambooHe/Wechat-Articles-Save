"""PyInstaller 打包入口（命令行版）。"""

import sys

from wechat_articles_save.cli import main

if __name__ == "__main__":
    sys.exit(main())
