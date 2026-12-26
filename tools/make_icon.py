"""生成可执行文件使用的 .ico 图标（仅打包时需要运行）。"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QGuiApplication  # noqa: E402

from player import icons  # noqa: E402


def main() -> None:
    QGuiApplication([])
    assets = ROOT / "assets"
    assets.mkdir(exist_ok=True)

    image = icons.app_logo(128).toImage().scaled(
        256,
        256,
        Qt.AspectRatioMode.IgnoreAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    png_path = assets / "melodia.png"
    ico_path = assets / "melodia.ico"
    image.save(str(png_path), "PNG")
    if not image.save(str(ico_path), "ICO"):
        raise SystemExit("无法写入 ICO 文件")
    print(f"已生成: {png_path}")
    print(f"已生成: {ico_path}")


if __name__ == "__main__":
    main()
