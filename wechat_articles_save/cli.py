"""命令行入口。

    wechat-save <url> [输出目录] [--no-html|--no-pdf]   保存一篇文章
    wechat-save render <md或目录> [--no-pdf]            只补生成 html / pdf
    wechat-save check <目录>                            存档体检
    wechat-save comments <文章目录> <评论txt> [...]      并入读者留言
    wechat-save gui                                     打开图形界面
"""

from __future__ import annotations

import sys

from . import __version__

USAGE = f"""微信公众号文章保存 v{__version__}

用法：
  wechat-save <url> [输出目录] [--no-html] [--no-pdf]
      保存一篇文章，一次出齐 md + html + pdf

  wechat-save render <md文件或目录> [--no-pdf]
      只补生成 html / pdf（历史文章、或手工改过 md 之后）

  wechat-save check <output 根目录或单篇目录>
      体检已存档的文章（只读）

  wechat-save comments <文章目录> <评论txt> [--images=a.gif|b.jpg] [--dry-run]
      把微信里复制的留言整理进存档

  wechat-save gui
      打开图形界面（不习惯命令行就用这个）

示例：
  wechat-save "https://mp.weixin.qq.com/s/xxxxxxxx"
  wechat-save "https://mp.weixin.qq.com/s/xxxxxxxx" ./我的存档 --no-pdf
"""

SUBCOMMANDS = {
    "render": ("wechat_articles_save.render", "只补生成 html / pdf"),
    "check": ("wechat_articles_save.check", "存档体检"),
    "comments": ("wechat_articles_save.comments", "并入读者留言"),
}


def _call(module_main, args):
    """把参数塞进 sys.argv 后调用子模块的 main()，兼容它们原有的解析逻辑。"""
    old = sys.argv
    sys.argv = [old[0]] + list(args)
    try:
        return module_main()
    finally:
        sys.argv = old


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)

    if not argv or argv[0] in ("-h", "--help", "help"):
        print(USAGE)
        return 0
    if argv[0] in ("-V", "--version", "version"):
        print(__version__)
        return 0
    if argv[0] in ("gui", "--gui"):
        from .gui import main as gui_main

        return gui_main()

    cmd = argv[0]
    if cmd in SUBCOMMANDS:
        mod_name, _ = SUBCOMMANDS[cmd]
        mod = __import__(mod_name, fromlist=["main"])
        return _call(mod.main, argv[1:])

    if cmd == "save":
        argv = argv[1:]

    # 剩下的都当「保存一篇文章」，第一个非选项参数就是 URL
    from . import fetch

    return _call(fetch.main, argv)


if __name__ == "__main__":
    sys.exit(main())
