"""基于 QtMultimedia 的播放引擎：播放列表顺序、循环与随机模式。"""

from __future__ import annotations

import os
import random
from enum import IntEnum

from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtMultimedia import QAudio, QAudioOutput, QMediaPlayer

from .library import Track


class RepeatMode(IntEnum):
    OFF = 0
    ALL = 1
    ONE = 2


class PlaybackEngine(QObject):
    trackChanged = Signal(int)          # 曲目在音乐库中的下标，-1 表示无
    positionChanged = Signal(int)       # 毫秒
    durationChanged = Signal(int)       # 毫秒
    stateChanged = Signal(int)          # QMediaPlayer.PlaybackState
    repeatChanged = Signal(int)
    shuffleChanged = Signal(bool)
    volumeChanged = Signal(int)
    mutedChanged = Signal(bool)
    errorOccurred = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._tracks: list[Track] = []
        self._current = -1
        self._order: list[int] = []
        self._repeat = RepeatMode.ALL
        self._shuffle = False
        self._volume = 70
        self._muted = False

        self._audio = QAudioOutput(self)
        self._player = QMediaPlayer(self)
        self._player.setAudioOutput(self._audio)

        self._player.positionChanged.connect(self.positionChanged.emit)
        self._player.durationChanged.connect(self.durationChanged.emit)
        self._player.playbackStateChanged.connect(
            lambda state: self.stateChanged.emit(state.value)
        )
        self._player.mediaStatusChanged.connect(self._on_media_status)
        self._player.errorOccurred.connect(self._on_error)

        self._apply_volume()

    # ------------------------------------------------------------ 属性
    @property
    def tracks(self) -> list[Track]:
        return self._tracks

    @property
    def current_index(self) -> int:
        return self._current

    @property
    def current_track(self) -> Track | None:
        if 0 <= self._current < len(self._tracks):
            return self._tracks[self._current]
        return None

    @property
    def repeat_mode(self) -> RepeatMode:
        return self._repeat

    @property
    def shuffle(self) -> bool:
        return self._shuffle

    @property
    def volume(self) -> int:
        return self._volume

    @property
    def muted(self) -> bool:
        return self._muted

    def is_playing(self) -> bool:
        return self._player.playbackState() == QMediaPlayer.PlaybackState.PlayingState

    def is_paused(self) -> bool:
        return self._player.playbackState() == QMediaPlayer.PlaybackState.PausedState

    def playback_state(self) -> int:
        return self._player.playbackState().value

    def position(self) -> int:
        return self._player.position()

    def duration(self) -> int:
        return self._player.duration()

    # ------------------------------------------------------------ 列表
    def set_tracks(self, tracks: list[Track]) -> None:
        """同步音乐库；尽量保持当前正在播放的曲目。"""
        current_path = self.current_track.path if self.current_track else None
        self._tracks = list(tracks)

        if current_path:
            new_index = self._index_of_path(current_path)
            if new_index >= 0:
                self._current = new_index
                self._rebuild_order()
                return

        had_current = self._current >= 0
        self._current = -1
        self._rebuild_order()
        if had_current:
            self._player.stop()
            self._player.setSource(QUrl())
            self.trackChanged.emit(-1)
            self.positionChanged.emit(0)
            self.durationChanged.emit(0)

    def _index_of_path(self, path: str) -> int:
        key = os.path.normcase(os.path.abspath(path))
        for i, track in enumerate(self._tracks):
            if os.path.normcase(os.path.abspath(track.path)) == key:
                return i
        return -1

    def _rebuild_order(self) -> None:
        order = list(range(len(self._tracks)))
        if self._shuffle:
            random.shuffle(order)
        self._order = order

    # ------------------------------------------------------------ 播放
    def prepare(self, index: int) -> None:
        """载入曲目但不自动播放（用于恢复上次曲目）。"""
        if not (0 <= index < len(self._tracks)):
            return
        self._current = index
        self._player.stop()
        self._player.setSource(QUrl.fromLocalFile(self._tracks[index].path))
        self.durationChanged.emit(0)
        self.positionChanged.emit(0)
        self.trackChanged.emit(index)

    def play_index(self, index: int, restart: bool = True) -> None:
        if not (0 <= index < len(self._tracks)):
            return
        track = self._tracks[index]

        if index == self._current and self._player.source().isValid():
            if restart:
                self._player.setPosition(0)
            self._player.play()
            return

        self._current = index
        self._player.setSource(QUrl.fromLocalFile(track.path))
        self._player.play()
        self.durationChanged.emit(0)
        self.positionChanged.emit(0)
        self.trackChanged.emit(index)

    def play(self) -> None:
        if not self._tracks:
            return
        if self._current < 0:
            target = self._order[0] if self._order else 0
            self.play_index(target)
            return
        if self._at_end():
            self._player.setPosition(0)
        self._player.play()

    def toggle(self) -> None:
        if not self._tracks:
            return
        if self._current < 0:
            target = self._order[0] if self._order else 0
            self.play_index(target)
            return
        if self.is_playing():
            self._player.pause()
        else:
            if self._at_end():
                self._player.setPosition(0)
            self._player.play()

    def _at_end(self) -> bool:
        duration = self._player.duration()
        return duration > 0 and self._player.position() >= duration - 150

    def stop(self) -> None:
        self._player.stop()
        self._player.setPosition(0)

    def next(self) -> None:
        self._advance(auto=False)

    def previous(self) -> None:
        if self._current < 0:
            return
        if self._player.position() > 3000:
            self._player.setPosition(0)
            return
        if not self._order:
            return
        try:
            pos = self._order.index(self._current)
        except ValueError:
            pos = 0
        target = self._order[pos - 1] if pos > 0 else self._order[-1]
        self.play_index(target)

    def _advance(self, auto: bool) -> bool:
        if not self._order or self._current < 0:
            return False
        try:
            pos = self._order.index(self._current)
        except ValueError:
            pos = 0
        if pos + 1 < len(self._order):
            self.play_index(self._order[pos + 1])
            return True
        if auto and self._repeat != RepeatMode.ALL:
            return False
        if len(self._order) == 1:
            if auto and self._repeat == RepeatMode.OFF:
                return False
            self.play_index(self._order[0])
            return True
        self.play_index(self._order[0])
        return True

    # ------------------------------------------------------------ 媒体事件
    def _on_media_status(self, status) -> None:
        if status == QMediaPlayer.MediaStatus.EndOfMedia:
            self._handle_end()
        elif status == QMediaPlayer.MediaStatus.InvalidMedia:
            self.errorOccurred.emit("无法播放该文件：格式不受支持或文件已损坏")

    def _handle_end(self) -> None:
        if self._repeat == RepeatMode.ONE and self._current >= 0:
            self._player.setPosition(0)
            self._player.play()
            return
        if not self._advance(auto=True):
            self._player.stop()

    def _on_error(self, error, message: str) -> None:
        if error == QMediaPlayer.Error.NoError:
            return
        text = (message or "").strip()
        if not text:
            text = "播放时发生错误，请检查文件是否仍然存在"
        self.errorOccurred.emit(text)

    # ------------------------------------------------------------ 设置
    def seek(self, milliseconds: int) -> None:
        if self._current < 0:
            return
        duration = self._player.duration()
        value = max(0, int(milliseconds))
        if duration > 0:
            value = min(value, duration)
        self._player.setPosition(value)
        self.positionChanged.emit(value)

    def set_volume(self, volume: int) -> None:
        self._volume = max(0, min(100, int(volume)))
        self._apply_volume()
        self.volumeChanged.emit(self._volume)

    def set_muted(self, muted: bool) -> None:
        muted = bool(muted)
        if muted == self._muted:
            return
        self._muted = muted
        self._apply_volume()
        self.mutedChanged.emit(self._muted)

    def toggle_mute(self) -> None:
        self.set_muted(not self._muted)

    def _apply_volume(self) -> None:
        level = 0 if self._muted else self._volume
        if level <= 0:
            self._audio.setVolume(0.0)
            return
        try:
            linear = QAudio.convertVolume(
                level / 100.0,
                QAudio.VolumeScale.LogarithmicVolumeScale,
                QAudio.VolumeScale.LinearVolumeScale,
            )
        except Exception:
            linear = level / 100.0
        self._audio.setVolume(float(linear))

    def set_repeat_mode(self, mode: RepeatMode) -> None:
        mode = RepeatMode(int(mode))
        if mode == self._repeat:
            return
        self._repeat = mode
        self.repeatChanged.emit(int(mode))

    def cycle_repeat_mode(self) -> None:
        order = [RepeatMode.ALL, RepeatMode.ONE, RepeatMode.OFF]
        try:
            index = order.index(self._repeat)
        except ValueError:
            index = 0
        self.set_repeat_mode(order[(index + 1) % len(order)])

    def set_shuffle(self, enabled: bool) -> None:
        enabled = bool(enabled)
        if enabled == self._shuffle:
            return
        self._shuffle = enabled
        self._rebuild_order()
        self.shuffleChanged.emit(self._shuffle)
