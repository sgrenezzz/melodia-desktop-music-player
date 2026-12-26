"""离屏截图，用于检查界面效果。"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parent
sys.path.insert(0, str(PROJECT))
os.environ["APPDATA"] = str(ROOT / "appdata")

state = ROOT / "appdata" / "Melodia" / "library.json"
if state.exists():
    state.unlink()

from PySide6.QtCore import QTimer  # noqa: E402

from main import create_app  # noqa: E402
from player.main_window import MainWindow  # noqa: E402

app = create_app([])
window = MainWindow()
window.resize(1220, 780)
window.show()


def shot_empty():
    window.grab().save(str(ROOT / "shot_empty.png"))
    window.add_paths([str(ROOT / "Music")])
    QTimer.singleShot(3200, shot_tracks)


def shot_tracks():
    window.engine.set_muted(True)
    window.engine.play_index(0)
    QTimer.singleShot(1200, seek_and_shot)


def seek_and_shot():
    window.engine.seek(78000)
    QTimer.singleShot(700, shot_playing)


def shot_playing():
    window.table.hover_row = -1
    window.table.viewport().update()
    window.grab().save(str(ROOT / "shot_playing.png"))
    window.engine.toggle()
    window.search.setText("night")
    QTimer.singleShot(400, shot_search)


def shot_search():
    window.table.hover_row = -1
    window.table.viewport().update()
    window.grab().save(str(ROOT / "shot_search.png"))
    window.search.clear()
    app.quit()


QTimer.singleShot(300, shot_empty)
app.exec()
print("screenshots saved")
