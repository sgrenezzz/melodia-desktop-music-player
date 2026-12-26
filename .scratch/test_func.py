"""核心功能自测：不依赖人工点击。"""

import os
import sys
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
os.environ["APPDATA"] = str(ROOT / "appdata_test")

state_file = Path(os.environ["APPDATA"]) / "Melodia" / "library.json"
if state_file.exists():
    state_file.unlink()

from PySide6.QtCore import QTimer  # noqa: E402
from PySide6.QtMultimedia import QMediaPlayer  # noqa: E402

from main import create_app  # noqa: E402
from player.engine import RepeatMode  # noqa: E402
from player.main_window import MainWindow  # noqa: E402
from player.widgets import FlatSlider  # noqa: E402

app = create_app([])
window = MainWindow()
window.show()
window.engine.set_muted(True)

results = []


def check(name, condition, detail=""):
    results.append((name, bool(condition), detail))
    print(("PASS " if condition else "FAIL ") + name + (f"  [{detail}]" if detail else ""))


def run():
    window.add_paths([str(ROOT / "Music")])
    check("import tracks", len(window.library.tracks) == 6, str(len(window.library.tracks)))
    check("table rows", window.table.proxy.rowCount() == 6)

    engine = window.engine

    def after_play():
        check("playing state", engine.is_playing())
        check("current index", engine.current_index == 0)
        check("duration", engine.duration() > 190000, str(engine.duration()))
        check("position advances", engine.position() > 100, f"pos={engine.position()} state={engine.playback_state()}")
        check("now playing title", window.player_bar.title.fullText() == "夜航")
        check("seek enabled", window.player_bar.seek.isEnabled())
        check("cover loaded", window.player_bar.cover._pixmap is not None)

        engine.seek(60000)
        QTimer.singleShot(400, after_seek)

    def after_seek():
        check("seek position", 55000 <= engine.position() <= 70000, str(engine.position()))
        check(
            "seek slider value",
            window.player_bar.seek.value() >= 55000,
            str(window.player_bar.seek.value()),
        )

        engine.next()
        QTimer.singleShot(600, after_next)

    def after_next():
        check("next index", engine.current_index == 1, str(engine.current_index))
        engine.previous()
        QTimer.singleShot(500, after_previous)

    def after_previous():
        check("previous switches track", engine.current_index == 0, str(engine.current_index))
        engine.seek(10000)
        QTimer.singleShot(300, after_seek_before_prev)

    def after_seek_before_prev():
        engine.previous()
        QTimer.singleShot(300, after_restart)

    def after_restart():
        check(
            "previous restarts track",
            engine.current_index == 0 and engine.position() < 3000,
            f"idx={engine.current_index} pos={engine.position()}",
        )
        engine.previous()
        QTimer.singleShot(500, after_wrap)

    def after_wrap():
        check("previous wraps", engine.current_index == 5, str(engine.current_index))
        engine.toggle()
        QTimer.singleShot(150, after_pause)

    def after_pause():
        check("pause state", not engine.is_playing())

        # 循环模式
        engine.set_repeat_mode(RepeatMode.ALL)
        engine.cycle_repeat_mode()
        check("repeat -> one", engine.repeat_mode == RepeatMode.ONE)
        engine.cycle_repeat_mode()
        check("repeat -> off", engine.repeat_mode == RepeatMode.OFF)
        engine.cycle_repeat_mode()
        check("repeat -> all", engine.repeat_mode == RepeatMode.ALL)

        engine.set_shuffle(True)
        check("shuffle on", engine.shuffle)
        engine.set_shuffle(False)
        check("shuffle off", not engine.shuffle)

        # 音量与静音
        engine.set_muted(False)
        engine.set_volume(35)
        check("volume", engine.volume == 35 and not engine.muted)
        engine.set_muted(True)
        check("mute", engine.muted)

        # 搜索
        window.search.setText("night")
        check("search filter", window.table.proxy.rowCount() == 1, str(window.table.proxy.rowCount()))
        window.search.clear()
        check("search cleared", window.table.proxy.rowCount() == 6)

        # 移除正在播放的曲目
        engine.play_index(2)
        QTimer.singleShot(300, remove_current)

    def remove_current():
        window._remove_source_rows([2])
        QTimer.singleShot(250, after_remove)

    def after_remove():
        check("removed from library", len(window.library.tracks) == 5)
        check("engine cleared", engine.current_track is None)
        check("bar reset", window.player_bar.title.fullText() == "未在播放")
        check("table current cleared", window.table.current_path == "")
        check("stack/table visible", window.table.proxy.rowCount() == 5)

        # 播放一首歌后再持久化，验证“上次曲目”恢复
        engine.play_index(0)
        QTimer.singleShot(700, save_state)

    def save_state():
        window._save_state()
        QTimer.singleShot(150, reload_window)

    def reload_window():
        window.close()
        global window2
        window2 = MainWindow()
        window2.show()
        QTimer.singleShot(300, after_reload)

    def after_reload():
        check("library persisted", len(window2.library.tracks) == 5, str(len(window2.library.tracks)))
        check("settings persisted volume", window2.engine.volume == 35, str(window2.engine.volume))
        check("muted not persisted", not window2.engine.muted)
        restored = window2.engine.current_track
        check(
            "last track restored",
            restored is not None and restored.display_title == "夜航" and not window2.engine.is_playing(),
            str(restored.display_title if restored else None),
        )
        window2.close()
        app.quit()

    engine.play_index(0)
    QTimer.singleShot(2600, after_play)


QTimer.singleShot(200, run)
app.exec()

failed = [name for name, ok, _ in results if not ok]
print(f"\n{len(results) - len(failed)}/{len(results)} passed")
if failed:
    print("FAILED:", failed)
    sys.exit(1)
