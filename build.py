"""将 Melodia 打包为 Windows 独立程序（无需安装 Python）。

用法：
    python build.py             # 文件夹版本，启动更快：dist/Melodia/Melodia.exe
    python build.py --onefile   # 单文件版本：dist/Melodia.exe
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ICON = ROOT / "assets" / "melodia.ico"


def ensure_icon() -> None:
    if ICON.exists():
        return
    print("未找到图标，正在生成…")
    subprocess.run(
        [sys.executable, str(ROOT / "tools" / "make_icon.py")],
        check=True,
        cwd=ROOT,
    )


def main() -> int:
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        print("缺少 PyInstaller。请先运行：")
        print("    python -m pip install pyinstaller")
        return 1

    ensure_icon()
    onefile = "--onefile" in sys.argv[1:]

    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--windowed",
        "--name",
        "Melodia",
        "--icon",
        str(ICON),
        "--distpath",
        str(ROOT / "dist"),
        "--workpath",
        str(ROOT / "build"),
        "--specpath",
        str(ROOT / "build"),
        "--exclude-module",
        "PySide6.QtWebEngineCore",
        "--exclude-module",
        "PySide6.QtWebEngineWidgets",
        "--exclude-module",
        "PySide6.QtWebEngineQuick",
        "--exclude-module",
        "PySide6.QtQml",
        "--exclude-module",
        "PySide6.QtQuick",
        "--exclude-module",
        "PySide6.QtQuickWidgets",
        "--exclude-module",
        "PySide6.Qt3DCore",
        "--exclude-module",
        "tkinter",
    ]
    if onefile:
        command.append("--onefile")
    command.append(str(ROOT / "main.py"))

    print("开始打包，首次打包通常需要 2-5 分钟…\n")
    subprocess.run(command, check=True, cwd=ROOT)

    if onefile:
        target = ROOT / "dist" / "Melodia.exe"
    else:
        target = ROOT / "dist" / "Melodia" / "Melodia.exe"
    print("\n打包完成：", target)
    print("双击该文件即可运行，不需要安装 Python。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
