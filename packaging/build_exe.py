"""用 PyInstaller 打成单文件可执行程序。

用法（在仓库根目录）：
    python packaging/build_exe.py          # 两个都打：GUI 版 + 命令行版
    python packaging/build_exe.py gui      # 只打 GUI 版
    python packaging/build_exe.py cli      # 只打命令行版

产物在 dist/ 下：
    dist/wechat-save-gui(.exe)    图形界面，双击即用
    dist/wechat-save(.exe)        命令行

注意：PyInstaller 不能交叉编译，要出 Windows 的 exe 就得在 Windows 上打，
macOS / Linux 同理。
"""

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
BUILD = ROOT / "build"

TARGETS = {
    "gui": {
        "script": ROOT / "packaging" / "launcher_gui.py",
        # 用 ASCII 名：GitHub Release 上传时非 ASCII 文件名会被吞成 default.exe
        "name": "wechat-save-gui",
        "windowed": True,
    },
    "cli": {
        "script": ROOT / "packaging" / "launcher_cli.py",
        "name": "wechat-save",
        "windowed": False,
    },
}


def build(key: str) -> None:
    t = TARGETS[key]
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--onefile",
        "--name", t["name"],
        "--distpath", str(DIST),
        "--workpath", str(BUILD),
        "--specpath", str(BUILD),
        # 包内部用相对导入，把整个包收进来
        "--collect-submodules", "wechat_articles_save",
        # 让 launcher 能 import 到仓库里的包
        "--paths", str(ROOT),
    ]
    if t["windowed"]:
        cmd.append("--windowed")
    cmd.append(str(t["script"]))

    print(">>", " ".join(cmd))
    subprocess.run(cmd, check=True, cwd=ROOT)

    exe = DIST / (t["name"] + (".exe" if sys.platform == "win32" else ""))
    if exe.exists():
        print(f"✅ {exe}  {exe.stat().st_size / 1024 / 1024:.1f} MB")
    else:
        print(f"⚠ 没找到产物：{exe}")


def main() -> int:
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    keys = list(TARGETS) if which == "all" else [which]
    for k in keys:
        if k not in TARGETS:
            print(f"未知目标：{k}（可选 gui / cli / all）", file=sys.stderr)
            return 2
        build(k)

    if which == "all":
        # 中间产物没用，清掉省空间
        shutil.rmtree(BUILD, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
