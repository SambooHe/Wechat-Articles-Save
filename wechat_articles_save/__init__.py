"""微信公众号文章保存 —— 抓取、渲染、体检、留言并入。

命令行入口：
    wechat-save <url>            保存一篇文章（md + html + pdf）
    wechat-save gui              打开图形界面
    wechat-save render <路径>    只补生成 html / pdf
    wechat-save check <路径>     存档体检
    wechat-save comments ...     并入读者留言

也可以直接当模块用：
    python -m wechat_articles_save <url>
"""

__version__ = "1.4.0"

__all__ = ["__version__"]


def _make_stdio_safe() -> None:
    """让输出在 GBK 控制台（Windows cmd 默认）下也不崩。

    日志里用了 ✅ ⚠ 这类字符，GBK 编码表里没有，直接 print 会抛
    UnicodeEncodeError，打包成 exe 双击运行时尤其容易踩到。
    这里统一把错误处理改成 replace：字符显示不出来就退化成 ?，但程序不中断。
    """
    import sys

    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(errors="replace")  # type: ignore[union-attr]
        except Exception:  # noqa: BLE001
            pass


_make_stdio_safe()
