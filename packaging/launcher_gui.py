"""PyInstaller 打包入口（图形界面版）。

单独放一个文件，是因为 PyInstaller 需要一个可直接执行的脚本，
而包内部用的是相对导入，不能直接指向 gui.py。
"""

import sys

from wechat_articles_save.gui import main

if __name__ == "__main__":
    sys.exit(main())
