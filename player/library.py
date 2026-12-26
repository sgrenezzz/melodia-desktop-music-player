"""音乐库：文件扫描、标签读取、封面提取与持久化。"""

from __future__ import annotations

import base64
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path

import mutagen

SUPPORTED_EXTENSIONS = {
    ".mp3", ".flac", ".wav", ".ogg", ".oga", ".opus",
    ".m4a", ".m4b", ".aac", ".wma", ".aiff", ".aif", ".ape",
}

AUDIO_FILTER = (
    "音频文件 (*.mp3 *.flac *.wav *.ogg *.oga *.opus *.m4a *.m4b "
    "*.aac *.wma *.aiff *.aif *.ape);;所有文件 (*.*)"
)


def format_duration(seconds: float, placeholder: str = "0:00") -> str:
    """把秒数格式化为 m:ss 或 h:mm:ss。"""
    if not seconds or seconds <= 0:
        return placeholder
    total = int(round(seconds))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def format_total(seconds: float) -> str:
    """用于“总时长”展示。"""
    if seconds <= 0:
        return "0 分钟"
    minutes = int(round(seconds / 60))
    if minutes < 1:
        return "不到 1 分钟"
    if minutes < 60:
        return f"{minutes} 分钟"
    hours, mins = divmod(minutes, 60)
    if mins:
        return f"{hours} 小时 {mins} 分钟"
    return f"{hours} 小时"


def data_directory() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home())
    directory = Path(base) / "Melodia"
    directory.mkdir(parents=True, exist_ok=True)
    return directory


@dataclass
class Track:
    path: str
    title: str = ""
    artist: str = ""
    album: str = ""
    duration: float = 0.0

    @property
    def file_name(self) -> str:
        return os.path.basename(self.path)

    @property
    def fallback_title(self) -> str:
        return Path(self.path).stem

    @property
    def display_title(self) -> str:
        return self.title.strip() or self.fallback_title

    @property
    def display_artist(self) -> str:
        return self.artist.strip() or "未知艺术家"

    @property
    def display_album(self) -> str:
        return self.album.strip() or "未知专辑"

    @property
    def duration_text(self) -> str:
        return format_duration(self.duration, placeholder="—")

    def to_dict(self) -> dict:
        return {
            "path": self.path,
            "title": self.title,
            "artist": self.artist,
            "album": self.album,
            "duration": round(self.duration, 2),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Track":
        return cls(
            path=str(data.get("path", "")),
            title=str(data.get("title", "")),
            artist=str(data.get("artist", "")),
            album=str(data.get("album", "")),
            duration=float(data.get("duration", 0) or 0),
        )


def _as_text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, (list, tuple)):
        return str(value[0]) if value else ""
    if hasattr(value, "text"):  # ID3 frame
        return _as_text(getattr(value, "text"))
    return str(value).strip()


def _tag_text(tags, *keys: str) -> str:
    if not tags:
        return ""
    for key in keys:
        try:
            if key in tags:
                text = _as_text(tags.get(key))
                if text:
                    return text
        except Exception:
            continue
    return ""


def _fallback_names(path: str) -> tuple[str, str]:
    """从文件名推测 (标题, 艺术家)。"""
    stem = Path(path).stem
    stem = re.sub(r"^\s*\d{1,3}\s*[-._)\]]\s*", "", stem).strip()
    artist, title = "", stem
    if " - " in stem:
        left, right = stem.split(" - ", 1)
        if left.strip() and right.strip():
            artist, title = left.strip(), right.strip()
    return title or Path(path).stem, artist


def read_track(path: str) -> Track:
    """读取单个文件的元数据，失败时退回文件名。"""
    path = os.path.abspath(path)
    title = artist = album = ""
    duration = 0.0
    audio = None
    try:
        audio = mutagen.File(path)
    except Exception:
        audio = None

    if audio is not None:
        try:
            info = getattr(audio, "info", None)
            length = getattr(info, "length", 0) or 0
            duration = float(length)
        except Exception:
            duration = 0.0
        tags = getattr(audio, "tags", None)
        title = _tag_text(tags, "TIT2", "\xa9nam", "title", "Title", "TITLE")
        artist = _tag_text(tags, "TPE1", "\xa9ART", "artist", "Author", "ARTIST")
        album = _tag_text(tags, "TALB", "\xa9alb", "album", "WM/AlbumTitle", "ALBUM")

    if not title:
        guessed_title, guessed_artist = _fallback_names(path)
        title = guessed_title
        if not artist:
            artist = guessed_artist

    return Track(path=path, title=title, artist=artist, album=album, duration=duration)


def read_cover(path: str) -> bytes | None:
    """提取内嵌封面图（支持 MP3/FLAC/M4A/OGG 等常见容器）。"""
    try:
        audio = mutagen.File(path)
    except Exception:
        return None
    if audio is None:
        return None
    tags = getattr(audio, "tags", None)
    if not tags:
        return None

    # MP4 / M4A
    try:
        covr = tags.get("covr")
        if covr:
            return bytes(covr[0])
    except Exception:
        pass

    # ID3 (MP3 / WAV / AIFF)
    try:
        for frame in tags.values():
            if getattr(frame, "FrameID", "") == "APIC":
                data = getattr(frame, "data", None)
                if data:
                    return bytes(data)
    except Exception:
        pass

    # FLAC
    try:
        pictures = getattr(audio, "pictures", None)
        if pictures:
            return bytes(pictures[0].data)
    except Exception:
        pass

    # OGG / Opus 的 METADATA_BLOCK_PICTURE
    try:
        blocks = tags.get("metadata_block_picture")
        if blocks:
            from mutagen.flac import Picture

            return bytes(Picture(base64.b64decode(blocks[0])).data)
    except Exception:
        pass

    return None


class Library:
    """管理曲目列表，并保存到 %APPDATA%/Melodia/library.json。"""

    def __init__(self, directory: Path | None = None):
        self.directory = directory or data_directory()
        self.state_file = self.directory / "library.json"
        self.tracks: list[Track] = []
        self.settings: dict = {}
        self._keys: set[str] = set()

    # ------------------------------------------------------------ 持久化
    def load(self) -> int:
        """载入音乐库，返回已失效（文件不存在）的条目数。"""
        try:
            raw = self.state_file.read_text(encoding="utf-8")
            data = json.loads(raw)
        except Exception:
            return 0
        self.settings = data.get("settings") or {}
        missing = 0
        seen: set[str] = set()
        for item in data.get("tracks") or []:
            try:
                track = Track.from_dict(item)
            except Exception:
                continue
            if not track.path or not os.path.isfile(track.path):
                missing += 1
                continue
            key = self._key(track.path)
            if key in seen:
                continue
            seen.add(key)
            track.path = os.path.abspath(track.path)
            self.tracks.append(track)
        self._keys = seen
        return missing

    def save(self) -> bool:
        payload = {
            "version": 1,
            "tracks": [t.to_dict() for t in self.tracks],
            "settings": self.settings,
        }
        tmp = self.state_file.with_suffix(".json.tmp")
        try:
            tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=1), "utf-8")
            os.replace(tmp, self.state_file)
            return True
        except OSError:
            return False

    # ------------------------------------------------------------ 查询
    @staticmethod
    def _key(path: str) -> str:
        return os.path.normcase(os.path.abspath(path))

    @property
    def total_duration(self) -> float:
        return sum(t.duration for t in self.tracks)

    def index_of(self, path: str) -> int:
        key = self._key(path)
        for i, track in enumerate(self.tracks):
            if self._key(track.path) == key:
                return i
        return -1

    def contains(self, path: str) -> bool:
        return self._key(path) in self._keys

    # ------------------------------------------------------------ 导入
    def collect_files(self, paths: list[str]) -> list[str]:
        """展开文件夹并筛选出音频文件（保持稳定顺序，去重）。"""
        found: list[str] = []
        seen: set[str] = set()

        def add_file(file_path: str) -> None:
            if os.path.splitext(file_path)[1].lower() not in SUPPORTED_EXTENSIONS:
                return
            key = self._key(file_path)
            if key in seen or key in self._keys:
                return
            seen.add(key)
            found.append(os.path.abspath(file_path))

        for raw in paths:
            if not raw:
                continue
            path = os.path.abspath(raw)
            if os.path.isdir(path):
                for root, dirs, files in os.walk(path):
                    dirs[:] = sorted(
                        (d for d in dirs if not d.startswith(".")),
                        key=str.lower,
                    )
                    for name in sorted(files, key=str.lower):
                        add_file(os.path.join(root, name))
            elif os.path.isfile(path):
                add_file(path)
        return found

    def add_files(
        self,
        files: list[str],
        progress=None,
        cancelled=None,
    ) -> list[Track]:
        added: list[Track] = []
        total = len(files)
        for i, file_path in enumerate(files):
            if cancelled is not None and cancelled():
                break
            key = self._key(file_path)
            if key in self._keys:
                continue
            track = read_track(file_path)
            self._keys.add(key)
            self.tracks.append(track)
            added.append(track)
            if progress is not None:
                progress(i + 1, total, track.display_title)
        return added

    def remove_rows(self, rows: list[int]) -> None:
        for row in sorted(set(rows), reverse=True):
            if 0 <= row < len(self.tracks):
                track = self.tracks.pop(row)
                self._keys.discard(self._key(track.path))
