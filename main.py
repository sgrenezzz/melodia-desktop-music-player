"""Melodia 桌面音乐播放器入口。"""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from player import icons, theme
from player.main_window import MainWindow


def create_app(argv: list[str] | None = None) -> QApplication:
    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName("Melodia")
    app.setApplicationDisplayName("Melodia")
    app.setOrganizationName("Melodia")
    app.setStyle("Fusion")
    app.setFont(theme.ui_font(13))
    app.setWindowIcon(icons.app_icon())
    app.setStyleSheet(theme.QSS)
    return app


def main() -> int:
    app = create_app(sys.argv)
    window = MainWindow()
    window.show()
    return app.exec()


def run_selftest(argv: list[str]) -> int:
    """打包后的无声自检：验证 QtMultimedia 后端可以加载并解码文件。

    用法：Melodia.exe --selftest <音频文件> <结果文件.json>
    """
    import json
    from pathlib import Path

    from PySide6.QtCore import QUrl
    from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
    from PySide6.QtCore import QTimer

    args = [item for item in argv[1:] if not item.startswith("--")]
    audio_path = args[0] if args else ""
    result_path = Path(args[1]) if len(args) > 1 else Path("selftest.json")

    app = create_app(argv)
    player = QMediaPlayer()
    output = QAudioOutput()
    output.setVolume(0.0)
    player.setAudioOutput(output)
    errors: list[str] = []
    player.errorOccurred.connect(lambda _err, msg: errors.append(msg))

    if audio_path:
        player.setSource(QUrl.fromLocalFile(audio_path))
        player.play()

    def finish() -> None:
        payload = {
            "duration_ms": player.duration(),
            "position_ms": player.position(),
            "state": player.playbackState().name,
            "errors": errors,
        }
        result_path.write_text(json.dumps(payload, ensure_ascii=False), "utf-8")
        app.quit()

    QTimer.singleShot(2600, finish)
    app.exec()
    return 0


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(run_selftest(sys.argv))
    sys.exit(main())
