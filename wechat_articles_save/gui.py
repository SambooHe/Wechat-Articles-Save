"""图形界面：粘贴链接、点一下、出三份文件。

给不习惯命令行的人用：
    wechat-save gui
    wechat-save-gui
"""

from __future__ import annotations

import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox
from tkinter.scrolledtext import ScrolledText

from . import __version__

PAD = 10

# 默认存到用户主目录，双击 exe 时不会落到程序目录或 System32
DEFAULT_OUT_DIR = Path.home() / "微信文章存档"


def _open_folder(path: Path) -> None:
    """用系统默认方式打开文件夹。"""
    p = str(path)
    try:
        if os.name == "nt":
            os.startfile(p)  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.run(["open", p], check=False)
        else:
            subprocess.run(["xdg-open", p], check=False)
    except Exception:  # noqa: BLE001
        pass


class _QueueWriter:
    """把 print 的输出转到界面日志框。"""

    def __init__(self, q: "queue.Queue[str]"):
        self.q = q

    def write(self, s: str) -> None:
        if s:
            self.q.put(s)

    def flush(self) -> None:
        pass


class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.q: "queue.Queue[str]" = queue.Queue()
        self.running = False
        self.done = threading.Event()
        self.exit_code = 0

        root.title(f"微信公众号文章保存 v{__version__}")
        root.minsize(680, 520)
        self._center(root, 760, 620)

        self._build()
        root.after(120, self._poll)

    @staticmethod
    def _center(win: tk.Tk, w: int, h: int) -> None:
        sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
        win.geometry(f"{w}x{h}+{max(0, (sw - w) // 2)}+{max(0, (sh - h) // 3)}")

    # ---------------------------------------------------------------- 界面
    def _build(self) -> None:
        wrap = tk.Frame(self.root, padx=18, pady=16)
        wrap.pack(fill="both", expand=True)

        tk.Label(
            wrap, text="粘贴公众号文章链接，一次存成 md + 单文件 HTML + PDF",
            font=(self._font(), 11, "bold"), anchor="w",
        ).pack(fill="x")

        tk.Label(
            wrap, text="只支持 https://mp.weixin.qq.com/s/... 这种公开文章页，不需要登录",
            fg="#6b7280", anchor="w",
        ).pack(fill="x", pady=(2, 12))

        # URL
        row = tk.Frame(wrap)
        row.pack(fill="x")
        tk.Label(row, text="文章链接", width=8, anchor="w").pack(side="left")
        self.url_var = tk.StringVar()
        entry = tk.Entry(row, textvariable=self.url_var, font=(self._font(), 10))
        entry.pack(side="left", fill="x", expand=True, padx=(0, 6))
        entry.focus_set()
        tk.Button(row, text="粘贴", width=6, command=self._paste).pack(side="left")

        # 输出目录
        row2 = tk.Frame(wrap)
        row2.pack(fill="x", pady=(8, 0))
        tk.Label(row2, text="保存到", width=8, anchor="w").pack(side="left")
        self.dir_var = tk.StringVar(value=str(DEFAULT_OUT_DIR))
        tk.Entry(row2, textvariable=self.dir_var, font=(self._font(), 10)).pack(
            side="left", fill="x", expand=True, padx=(0, 6)
        )
        tk.Button(row2, text="选择…", width=6, command=self._choose_dir).pack(side="left")

        # 选项
        row3 = tk.Frame(wrap)
        row3.pack(fill="x", pady=(10, 12))
        self.pdf_var = tk.BooleanVar(value=True)
        tk.Checkbutton(
            row3, text="同时生成 PDF（需要本机装 Chrome / Edge）",
            variable=self.pdf_var, anchor="w",
        ).pack(side="left")

        # 按钮
        row4 = tk.Frame(wrap)
        row4.pack(fill="x")
        self.btn_run = tk.Button(
            row4, text="开始保存", height=2, command=self._start,
            bg="#0f766e", fg="white", activebackground="#0b5f58",
            activeforeground="white", relief="flat",
        )
        self.btn_run.pack(side="left", fill="x", expand=True)
        self.btn_open = tk.Button(
            row4, text="打开输出目录", height=2, state="disabled",
            command=lambda: _open_folder(Path(self.dir_var.get())),
        )
        self.btn_open.pack(side="left", padx=(8, 0))

        # 日志
        tk.Label(wrap, text="运行日志", anchor="w").pack(fill="x", pady=(14, 4))
        self.log = ScrolledText(wrap, height=12, wrap="word", state="disabled",
                                font=("Consolas", 9) if os.name == "nt" else ("Monospace", 9))
        self.log.pack(fill="both", expand=True)

        self.status = tk.Label(wrap, text="就绪", anchor="w", fg="#6b7280")
        self.status.pack(fill="x", pady=(6, 0))

    def _font(self) -> str:
        return "Microsoft YaHei UI" if os.name == "nt" else "Helvetica"

    # ---------------------------------------------------------------- 交互
    def _paste(self) -> None:
        try:
            self.url_var.set(self.root.clipboard_get().strip())
        except tk.TclError:
            pass

    def _choose_dir(self) -> None:
        d = filedialog.askdirectory(initialdir=self.dir_var.get() or ".")
        if d:
            self.dir_var.set(d)

    def _log(self, text: str) -> None:
        self.log.config(state="normal")
        self.log.insert("end", text)
        self.log.see("end")
        self.log.config(state="disabled")

    def _start(self) -> None:
        if self.running:
            return
        url = self.url_var.get().strip()
        if not url:
            messagebox.showwarning("缺少链接", "请先粘贴公众号文章链接。")
            return
        if not url.startswith("https://mp.weixin.qq.com/"):
            messagebox.showwarning(
                "链接不对", "只支持 https://mp.weixin.qq.com/... 开头的公开文章链接。"
            )
            return

        out = Path(self.dir_var.get().strip() or (Path.cwd() / "output"))
        self.running = True
        self.done.clear()
        self.btn_run.config(state="disabled", text="正在保存…")
        self.btn_open.config(state="disabled")
        self.log.config(state="normal")
        self.log.delete("1.0", "end")
        self.log.config(state="disabled")
        self.status.config(text="正在抓取…", fg="#0f766e")

        args = [url, str(out)]
        if not self.pdf_var.get():
            args.append("--no-pdf")

        threading.Thread(target=self._worker, args=(args,), daemon=True).start()

    def _worker(self, args: list[str]) -> None:
        from . import fetch

        old_argv, old_out, old_err = sys.argv, sys.stdout, sys.stderr
        sys.argv = ["wechat-save"] + args
        sys.stdout = sys.stderr = _QueueWriter(self.q)  # type: ignore[assignment]
        try:
            self.exit_code = fetch.main()
        except Exception as e:  # noqa: BLE001
            self.q.put(f"\n❌ 出错：{type(e).__name__}: {e}\n")
            self.exit_code = 1
        finally:
            sys.argv, sys.stdout, sys.stderr = old_argv, old_out, old_err
            self.done.set()

    # ---------------------------------------------------------------- 轮询
    def _poll(self) -> None:
        try:
            while True:
                self._log(self.q.get_nowait())
        except queue.Empty:
            pass

        if self.running and self.done.is_set():
            self.running = False
            self.btn_run.config(state="normal", text="开始保存")
            self.btn_open.config(state="normal")
            if self.exit_code == 0:
                self.status.config(text="完成 ✅ 三份文件已生成", fg="#0f766e")
                _open_folder(Path(self.dir_var.get()))
            else:
                self.status.config(text="失败 ❌ 看上面的日志，或读 references/troubleshooting.md",
                                   fg="#a32b2b")

        self.root.after(120, self._poll)


def main() -> int:
    if os.name == "nt":
        try:  # 高分屏下不糊
            from ctypes import windll

            windll.shcore.SetProcessDpiAwareness(1)
        except Exception:  # noqa: BLE001
            pass
    try:
        root = tk.Tk()
    except tk.TclError as e:
        print(f"无法打开图形界面（{e}）。可以用命令行：wechat-save <url>", file=sys.stderr)
        return 1
    App(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
