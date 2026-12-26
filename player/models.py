"""曲目表格的数据模型与搜索过滤。"""

from __future__ import annotations

import os

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QSortFilterProxyModel, Qt

from .library import Track

COLUMNS = ["#", "标题", "专辑", "时长"]
COLUMN_INDEX, COLUMN_TITLE, COLUMN_ALBUM, COLUMN_DURATION = range(4)


class TrackTableModel(QAbstractTableModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.tracks: list[Track] = []
        self.now_playing_path: str = ""

    # ---------------------------------------------------------- 基本接口
    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self.tracks)

    def columnCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(COLUMNS)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if orientation != Qt.Orientation.Horizontal:
            return None
        if role == Qt.ItemDataRole.DisplayRole and 0 <= section < len(COLUMNS):
            return COLUMNS[section]
        if role == Qt.ItemDataRole.TextAlignmentRole:
            if section in (COLUMN_INDEX, COLUMN_DURATION):
                return int(Qt.AlignmentFlag.AlignCenter)
            return int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        return None

    def data(self, index: QModelIndex, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or not (0 <= index.row() < len(self.tracks)):
            return None
        track = self.tracks[index.row()]
        column = index.column()

        if role == Qt.ItemDataRole.DisplayRole:
            if column == COLUMN_INDEX:
                return index.row() + 1
            if column == COLUMN_TITLE:
                return track.display_title
            if column == COLUMN_ALBUM:
                return track.display_album
            if column == COLUMN_DURATION:
                return track.duration_text

        elif role == Qt.ItemDataRole.UserRole:  # 排序键
            if column == COLUMN_INDEX:
                return index.row()
            if column == COLUMN_TITLE:
                return track.display_title.lower()
            if column == COLUMN_ALBUM:
                return track.display_album.lower()
            if column == COLUMN_DURATION:
                return track.duration

        elif role == Qt.ItemDataRole.ToolTipRole:
            return (
                f"{track.display_title}\n"
                f"{track.display_artist} · {track.display_album}\n"
                f"{track.path}"
            )

        elif role == Qt.ItemDataRole.TextAlignmentRole:
            if column in (COLUMN_INDEX, COLUMN_DURATION):
                return int(Qt.AlignmentFlag.AlignCenter)

        return None

    # ---------------------------------------------------------- 数据更新
    def set_tracks(self, tracks: list[Track]) -> None:
        self.beginResetModel()
        self.tracks = list(tracks)
        if self.now_playing_path and not any(
            t.path == self.now_playing_path for t in self.tracks
        ):
            self.now_playing_path = ""
        self.endResetModel()

    def track_at(self, row: int) -> Track | None:
        if 0 <= row < len(self.tracks):
            return self.tracks[row]
        return None

    def set_now_playing(self, path: str) -> None:
        if self.now_playing_path == path:
            return
        self.now_playing_path = path
        if self.rowCount():
            self.dataChanged.emit(
                self.index(0, 0),
                self.index(self.rowCount() - 1, self.columnCount() - 1),
                [Qt.ItemDataRole.DisplayRole],
            )

    def source_row_for_path(self, path: str) -> int:
        for row, track in enumerate(self.tracks):
            if track.path == path:
                return row
        return -1


class TrackFilterProxy(QSortFilterProxyModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setDynamicSortFilter(True)
        self.setSortRole(Qt.ItemDataRole.UserRole)
        self._needle = ""

    def set_filter_text(self, text: str) -> None:
        needle = (text or "").strip().lower()
        if needle != self._needle:
            self._needle = needle
            self.invalidateFilter()

    def filter_text(self) -> str:
        return self._needle

    def filterAcceptsRow(self, source_row: int, source_parent: QModelIndex) -> bool:
        if not self._needle:
            return True
        model = self.sourceModel()
        if model is None:
            return True
        track = model.track_at(source_row)
        if track is None:
            return False
        blob = " ".join(
            (
                track.display_title,
                track.artist,
                track.album,
                os.path.basename(track.path),
            )
        ).lower()
        return self._needle in blob
