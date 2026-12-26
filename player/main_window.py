"""主窗口：布局、快捷键、导入流程与状态持久化。"""

from __future__ import annotations

import os
import subprocess
import sys
from collections import OrderedDict
from pathlib import Path

from PySide6.QtCore import QEvent, Qt, QTimer, QUrl
from PySide6.QtGui import (
    QDesktopServices,
    QFont,
    QImage,
    QKeySequence,
    QPixmap,
    QShortcut,
)
from PySide6.QtMultimedia import QMediaPlayer
from PySide6.QtWidgets import (
    QAbstractSlider,
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QProgressDialog,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from . import icons, theme
from .engine import PlaybackEngine, RepeatMode
from .library import (
    AUDIO_FILTER,
    Library,
    Track,
    format_total,
    read_cover,
)
from .models import TrackFilterProxy, TrackTableModel
from .widgets import (
    DropOverlay,
    EmptyState,
    PlayerBar,
    Sidebar,
    Toast,
    TrackTable,
)

APP_TITLE = "Melodia · 桌面音乐播放器"


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_TITLE)
        self.setWindowIcon(icons.app_icon())
        self.resize(1200, 760)
        self.setMinimumSize(1000, 640)
        self.setAcceptDrops(True)

        self.library = Library()
        missing_from_disk = self.library.load()
        self.library.settings.setdefault("volume", 70)
        self.library.settings.setdefault("repeat", int(RepeatMode.ALL))
        self.library.settings.setdefault("shuffle", False)

        self.engine = PlaybackEngine(self)
        self.model = TrackTableModel(self)
        self.proxy = TrackFilterProxy(self)
        self.proxy.setSourceModel(self.model)

        self._cover_cache: OrderedDict[str, QPixmap | None] = OrderedDict()
        self._titlebar_applied = False

        self._build_ui()
        self._connect_signals()

        self.model.set_tracks(self.library.tracks)
        self.engine.set_tracks(self.library.tracks)
        self._restore_state()
        self._refresh_counts()

        if missing_from_disk:
            QTimer.singleShot(
                900,
                lambda: self.toast.show_message(
                    f"有 {missing_from_disk} 个文件已不存在，已从音乐库移除"
                ),
            )

        app = QApplication.instance()
        if app is not None:
            app.installEventFilter(self)

    # ================================================================ 界面
    def _build_ui(self) -> None:
        central = QWidget()
        central.setObjectName("Root")
        central.setAcceptDrops(True)
        self.setCentralWidget(central)

        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        content = QHBoxLayout()
        content.setContentsMargins(0, 0, 0, 0)
        content.setSpacing(0)

        self.sidebar = Sidebar()
        content.addWidget(self.sidebar)

        panel = QWidget()
        panel.setObjectName("MainPanel")
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(26, 22, 26, 8)
        panel_layout.setSpacing(12)

        # ---------------------------------------------------- 页头
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(16)

        header_titles = QVBoxLayout()
        header_titles.setContentsMargins(0, 0, 0, 0)
        header_titles.setSpacing(3)
        self.page_title = QLabel("全部音乐")
        self.page_title.setFont(theme.ui_font(23, QFont.Weight.DemiBold))
        self.page_title.setStyleSheet(f"color: {theme.TEXT};")
        self.page_sub = QLabel("")
        self.page_sub.setFont(theme.ui_font(12))
        self.page_sub.setStyleSheet(f"color: {theme.MUTED};")
        header_titles.addWidget(self.page_title)
        header_titles.addWidget(self.page_sub)
        header.addLayout(header_titles)
        header.addStretch(1)

        self.search = QLineEdit()
        self.search.setObjectName("SearchBox")
        self.search.setPlaceholderText("搜索歌曲、艺术家或专辑")
        self.search.setFixedWidth(280)
        self.search.setFixedHeight(38)
        self.search.setAcceptDrops(False)
        self.search.addAction(
            icons.icon("search", theme.MUTED_DIM, 16),
            QLineEdit.ActionPosition.LeadingPosition,
        )
        self.clear_action = self.search.addAction(
            icons.icon("close", theme.MUTED, 14),
            QLineEdit.ActionPosition.TrailingPosition,
        )
        self.clear_action.setVisible(False)
        header.addWidget(self.search, 0, Qt.AlignmentFlag.AlignVCenter)

        panel_layout.addLayout(header)

        # ---------------------------------------------------- 曲目列表 / 空状态
        self.stack = QStackedWidget()
        table_page = QWidget()
        table_layout = QVBoxLayout(table_page)
        table_layout.setContentsMargins(0, 0, 0, 0)
        table_layout.setSpacing(0)

        self.table = TrackTable(self.model, self.proxy)
        table_layout.addWidget(self.table)

        self.empty_state = EmptyState()
        self.stack.addWidget(table_page)
        self.stack.addWidget(self.empty_state)
        self.stack.setCurrentWidget(table_page)
        panel_layout.addWidget(self.stack, 1)

        content.addWidget(panel, 1)
        root.addLayout(content, 1)

        self.player_bar = PlayerBar()
        root.addWidget(self.player_bar)

        self.toast = Toast(self)
        self.drop_overlay = DropOverlay(self)

        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._show_context_menu)

    def _connect_signals(self) -> None:
        self.sidebar.addFilesRequested.connect(self.add_files_dialog)
        self.sidebar.addFolderRequested.connect(self.add_folder_dialog)
        self.empty_state.addFilesRequested.connect(self.add_files_dialog)
        self.empty_state.addFolderRequested.connect(self.add_folder_dialog)
        self.sidebar.nav_all.clicked.connect(self._focus_library)

        self.search.textChanged.connect(self._on_search_changed)
        self.clear_action.triggered.connect(self.search.clear)

        self.table.playRequested.connect(self._play_source_row)
        self.table.removeRequested.connect(self._remove_source_rows)

        self.player_bar.toggleRequested.connect(self._toggle_playback)
        self.player_bar.previousRequested.connect(self.engine.previous)
        self.player_bar.nextRequested.connect(self.engine.next)
        self.player_bar.seekRequested.connect(self.engine.seek)
        self.player_bar.volumeChanged.connect(self.engine.set_volume)
        self.player_bar.muteRequested.connect(self.engine.toggle_mute)
        self.player_bar.shuffleToggled.connect(self.engine.set_shuffle)
        self.player_bar.repeatCycleRequested.connect(self._cycle_repeat)

        self.engine.trackChanged.connect(self._on_track_changed)
        self.engine.positionChanged.connect(self.player_bar.set_position)
        self.engine.durationChanged.connect(self.player_bar.set_duration)
        self.engine.stateChanged.connect(self._on_playback_state)
        self.engine.volumeChanged.connect(self.player_bar.set_volume)
        self.engine.mutedChanged.connect(self.player_bar.set_muted)
        self.engine.shuffleChanged.connect(self._on_shuffle_changed)
        self.engine.repeatChanged.connect(self._on_repeat_changed)
        self.engine.errorOccurred.connect(self._on_engine_error)

        self._shortcuts = [
            QShortcut(QKeySequence("Ctrl+O"), self, activated=self.add_files_dialog),
            QShortcut(
                QKeySequence("Ctrl+Shift+O"), self, activated=self.add_folder_dialog
            ),
            QShortcut(QKeySequence("Ctrl+F"), self, activated=self._focus_search),
            QShortcut(QKeySequence("Ctrl+Left"), self, activated=self.engine.previous),
            QShortcut(QKeySequence("Ctrl+Right"), self, activated=self.engine.next),
        ]

    def _restore_state(self) -> None:
        settings = self.library.settings
        try:
            volume = int(settings.get("volume", 70))
        except (TypeError, ValueError):
            volume = 70
        self.engine.set_volume(volume)
        self.player_bar.set_volume(volume)

        try:
            repeat = RepeatMode(int(settings.get("repeat", int(RepeatMode.ALL))))
        except (TypeError, ValueError):
            repeat = RepeatMode.ALL
        self.engine.set_repeat_mode(repeat)
        self.player_bar.set_repeat_mode(repeat)

        shuffle = bool(settings.get("shuffle", False))
        self.engine.set_shuffle(shuffle)
        self.player_bar.set_shuffle(shuffle)

        self.player_bar.set_muted(False)

        last_track = settings.get("last_track") or ""
        index = self.library.index_of(last_track) if last_track else -1
        if index >= 0:
            self.engine.prepare(index)

    # ================================================================ 同步
    def _refresh_counts(self) -> None:
        self.sidebar.set_count(len(self.library.tracks))
        self._refresh_header()
        self._refresh_empty_state()

    def _refresh_header(self) -> None:
        if self.proxy.filter_text():
            self.page_sub.setText(f"找到 {self.proxy.rowCount()} 首歌曲")
        else:
            count = len(self.library.tracks)
            duration = format_total(self.library.total_duration)
            self.page_sub.setText(f"{count} 首歌曲 · 总时长 {duration}")

    def _refresh_empty_state(self) -> None:
        if self.table.rows_visible() > 0:
            self.stack.setCurrentIndex(0)
            return
        if self.library.tracks:
            self.empty_state.set_mode("search")
        else:
            self.empty_state.set_mode("library")
        self.stack.setCurrentIndex(1)

    def _sync_library(self) -> None:
        self.model.set_tracks(self.library.tracks)
        self.engine.set_tracks(self.library.tracks)
        self._refresh_counts()

    # ================================================================ 播放
    def _toggle_playback(self) -> None:
        if not self.library.tracks:
            self.toast.show_message("音乐库为空，先添加一些音乐吧")
            return
        self.engine.toggle()

    def _play_source_row(self, row: int) -> None:
        if 0 <= row < len(self.library.tracks):
            self.engine.play_index(row)

    def _on_track_changed(self, index: int) -> None:
        track = self.engine.current_track
        self.model.set_now_playing(track.path if track else "")
        self.table.set_current_path(track.path if track else "")

        if track is None:
            self.player_bar.set_track(None)
            self.player_bar.set_duration(0)
            self.player_bar.set_playing(False)
            self.setWindowTitle(APP_TITLE)
            return

        self.player_bar.set_track(track)
        self.player_bar.set_duration(0)
        self.setWindowTitle(f"{track.display_title} · {track.display_artist} — Melodia")
        self._load_cover(track)
        self.table.select_path(track.path)

    def _on_playback_state(self, state: int) -> None:
        playing = state == QMediaPlayer.PlaybackState.PlayingState.value
        self.player_bar.set_playing(playing)
        self.table.set_playing(playing)

    def _cycle_repeat(self) -> None:
        self.engine.cycle_repeat_mode()

    def _on_repeat_changed(self, mode: int) -> None:
        repeat = RepeatMode(int(mode))
        self.player_bar.set_repeat_mode(repeat)
        labels = {
            RepeatMode.ALL: "列表循环",
            RepeatMode.ONE: "单曲循环",
            RepeatMode.OFF: "不循环",
        }
        self.toast.show_message(labels.get(repeat, ""))

    def _on_shuffle_changed(self, enabled: bool) -> None:
        self.player_bar.set_shuffle(enabled)
        self.toast.show_message("已开启随机播放" if enabled else "已关闭随机播放")

    def _on_engine_error(self, message: str) -> None:
        self.toast.show_message(message, 3600)

    # ================================================================ 封面
    def _load_cover(self, track: Track) -> None:
        cached = self._cover_cache.get(track.path, "__missing__")
        if cached != "__missing__":
            self.player_bar.set_cover(cached)
            return

        pixmap: QPixmap | None = None
        data = read_cover(track.path)
        if data:
            image = QImage()
            if image.loadFromData(data):
                pixmap = QPixmap.fromImage(image)
                if not pixmap.isNull():
                    pixmap = pixmap.scaled(
                        360,
                        360,
                        Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                else:
                    pixmap = None

        self._cover_cache[track.path] = pixmap
        self._cover_cache.move_to_end(track.path)
        while len(self._cover_cache) > 24:
            self._cover_cache.popitem(last=False)

        self.player_bar.set_cover(pixmap)

    # ================================================================ 搜索
    def _on_search_changed(self, text: str) -> None:
        self.proxy.set_filter_text(text)
        self.clear_action.setVisible(bool(text))
        self._refresh_header()
        self._refresh_empty_state()

    def _focus_search(self) -> None:
        self.search.setFocus(Qt.FocusReason.ShortcutFocusReason)
        self.search.selectAll()

    def _focus_library(self) -> None:
        if self.search.text():
            self.search.clear()
        self.table.setFocus(Qt.FocusReason.MouseFocusReason)

    # ================================================================ 导入
    def _initial_directory(self) -> str:
        home = Path.home()
        for name in ("Music", "音乐"):
            candidate = home / name
            if candidate.is_dir():
                return str(candidate)
        return str(home)

    def add_files_dialog(self) -> None:
        files, _ = QFileDialog.getOpenFileNames(
            self, "添加音乐", self._initial_directory(), AUDIO_FILTER
        )
        if files:
            self.add_paths(files)

    def add_folder_dialog(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, "选择音乐文件夹", self._initial_directory()
        )
        if folder:
            self.add_paths([folder])

    def add_paths(self, paths: list[str]) -> None:
        files = self.library.collect_files(paths)
        if not files:
            self.toast.show_message("没有找到新的音频文件")
            return

        total = len(files)
        if total > 30:
            dialog = QProgressDialog("正在读取音乐信息…", "取消", 0, total, self)
            dialog.setWindowTitle("正在导入")
            dialog.setWindowModality(Qt.WindowModality.WindowModal)
            dialog.setMinimumDuration(0)
            dialog.setFixedWidth(420)
            dialog.setAutoClose(False)
            dialog.setAutoReset(False)
            dialog.setValue(0)

            def progress(done: int, count: int, title: str) -> None:
                dialog.setLabelText(f"正在读取音乐信息…（{done}/{count}）\n{title}")
                dialog.setValue(done)
                QApplication.processEvents()

            added = self.library.add_files(
                files,
                progress=progress,
                cancelled=lambda: dialog.wasCanceled(),
            )
            dialog.close()
        else:
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            try:
                added = self.library.add_files(files)
            finally:
                QApplication.restoreOverrideCursor()

        if not added:
            return

        if self.search.text():
            self.search.clear()
        self._sync_library()
        self.table.select_path(added[0].path)
        self.toast.show_message(f"已添加 {len(added)} 首歌曲")
        self.library.save()

    # ================================================================ 移除
    def _remove_source_rows(self, rows: list[int]) -> None:
        if not rows:
            return
        count = len(rows)
        marked = set(rows)
        current_row = self.engine.current_index
        self.library.remove_rows(rows)
        self._sync_library()
        self.library.save()
        if current_row in marked:
            self.setWindowTitle(APP_TITLE)
        self.toast.show_message(f"已从音乐库移除 {count} 首歌曲")

    # ================================================================ 菜单
    def _show_context_menu(self, position) -> None:
        index = self.table.indexAt(position)
        if not index.isValid():
            return
        source = self.proxy.mapToSource(index)
        track = self.model.track_at(source.row())
        if track is None:
            return

        selected = self.table.selected_source_rows()
        if source.row() not in selected:
            self.table.selectRow(index.row())
            selected = [source.row()]

        menu = QMenu(self)
        play_action = menu.addAction(icons.icon("play", theme.TEXT_DIM, 16), "播放")
        locate_action = menu.addAction(
            icons.icon("folder_open", theme.TEXT_DIM, 16), "在资源管理器中显示"
        )
        copy_action = menu.addAction(icons.icon("check", theme.TEXT_DIM, 16), "复制歌曲信息")
        menu.addSeparator()
        delete_action = menu.addAction(
            icons.icon("trash", theme.DANGER, 16),
            f"从音乐库移除（{len(selected)} 首）" if len(selected) > 1 else "从音乐库移除",
        )

        chosen = menu.exec(self.table.viewport().mapToGlobal(position))
        if chosen is None:
            return
        if chosen == play_action:
            self._play_source_row(source.row())
        elif chosen == locate_action:
            self._reveal_in_explorer(track.path)
        elif chosen == copy_action:
            QApplication.clipboard().setText(
                f"{track.display_title} - {track.display_artist}"
            )
            self.toast.show_message("歌曲信息已复制")
        elif chosen == delete_action:
            self._remove_source_rows(selected)

    @staticmethod
    def _reveal_in_explorer(path: str) -> None:
        normalized = os.path.normpath(path)
        if sys.platform == "win32":
            try:
                subprocess.Popen(["explorer", "/select,", normalized])
                return
            except OSError:
                pass
        QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(normalized)))

    # ================================================================ 事件
    def dragEnterEvent(self, event) -> None:
        mime = event.mimeData()
        if mime.hasUrls() and any(url.isLocalFile() for url in mime.urls()):
            event.acceptProposedAction()
            self.drop_overlay.setGeometry(self.rect())
            self.drop_overlay.show()
            self.drop_overlay.raise_()
            return
        event.ignore()

    def dragMoveEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragLeaveEvent(self, event) -> None:
        self.drop_overlay.hide()
        super().dragLeaveEvent(event)

    def dropEvent(self, event) -> None:
        self.drop_overlay.hide()
        urls = event.mimeData().urls()
        paths = [url.toLocalFile() for url in urls if url.isLocalFile()]
        if paths:
            event.acceptProposedAction()
            self.add_paths(paths)
        else:
            event.ignore()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if hasattr(self, "toast"):
            self.toast.reposition()
        if hasattr(self, "drop_overlay"):
            self.drop_overlay.setGeometry(self.rect())

    def showEvent(self, event) -> None:
        super().showEvent(event)
        if not self._titlebar_applied:
            self._titlebar_applied = True
            self._apply_dark_titlebar()

    def _apply_dark_titlebar(self) -> None:
        if sys.platform != "win32":
            return
        try:
            import ctypes

            hwnd = int(self.winId())
            dwmapi = ctypes.windll.dwmapi

            enabled = ctypes.c_int(1)
            for attribute in (20, 19):
                if dwmapi.DwmSetWindowAttribute(
                    hwnd, attribute, ctypes.byref(enabled), ctypes.sizeof(enabled)
                ) == 0:
                    break

            def color_ref(hex_color: str) -> int:
                value = hex_color.lstrip("#")
                r = int(value[0:2], 16)
                g = int(value[2:4], 16)
                b = int(value[4:6], 16)
                return r | (g << 8) | (b << 16)

            caption = ctypes.c_int(color_ref(theme.BG))
            dwmapi.DwmSetWindowAttribute(
                hwnd, 35, ctypes.byref(caption), ctypes.sizeof(caption)
            )
            text_color = ctypes.c_int(color_ref(theme.TEXT))
            dwmapi.DwmSetWindowAttribute(
                hwnd, 36, ctypes.byref(text_color), ctypes.sizeof(text_color)
            )
        except Exception:
            pass

    # ------------------------------------------------------------ 快捷键
    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.KeyPress:
            app = QApplication.instance()
            if app is not None and (
                app.activeModalWidget() is not None
                or app.activePopupWidget() is not None
            ):
                return super().eventFilter(obj, event)

            focus = app.focusWidget() if app is not None else None
            key = event.key()
            modifiers = event.modifiers()

            if key in (Qt.Key.Key_MediaPlay, Qt.Key.Key_MediaTogglePlayPause):
                self._toggle_playback()
                return True
            if key == Qt.Key.Key_MediaNext:
                self.engine.next()
                return True
            if key == Qt.Key.Key_MediaPrevious:
                self.engine.previous()
                return True

            is_text_input = isinstance(focus, (QLineEdit,))
            if is_text_input:
                if key == Qt.Key.Key_Escape:
                    self.search.clear()
                    self.table.setFocus(Qt.FocusReason.ShortcutFocusReason)
                    return True
                return super().eventFilter(obj, event)

            if isinstance(focus, (QPushButton, QAbstractSlider)):
                return super().eventFilter(obj, event)

            if key == Qt.Key.Key_Space:
                self._toggle_playback()
                return True
            if key in (Qt.Key.Key_Left, Qt.Key.Key_Right):
                if modifiers & Qt.KeyboardModifier.ControlModifier:
                    return super().eventFilter(obj, event)
                step = -5000 if key == Qt.Key.Key_Left else 5000
                self.engine.seek(self.engine.position() + step)
                return True
        return super().eventFilter(obj, event)

    def closeEvent(self, event) -> None:
        self._save_state()
        self.engine.stop()
        app = QApplication.instance()
        if app is not None:
            app.removeEventFilter(self)
        super().closeEvent(event)

    def _save_state(self) -> None:
        track = self.engine.current_track
        self.library.settings.update(
            {
                "volume": self.engine.volume,
                "repeat": int(self.engine.repeat_mode),
                "shuffle": self.engine.shuffle,
                "last_track": track.path if track else "",
            }
        )
        self.library.save()
