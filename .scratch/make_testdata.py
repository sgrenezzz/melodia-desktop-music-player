"""生成测试用 WAV（含 ID3 标签与内嵌封面）。仅用于开发验证。"""

import math
import struct
import wave
from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage, QLinearGradient, QPainter, QPen
from mutagen.id3 import APIC, TALB, TIT2, TPE1
from mutagen.wave import WAVE

ROOT = Path(__file__).resolve().parent
MUSIC = ROOT / "Music"
COVERS = ROOT / "covers"
MUSIC.mkdir(exist_ok=True)
COVERS.mkdir(exist_ok=True)

TRACKS = [
    ("01 - 夜航 - 林间乐队.wav", "夜航", "林间乐队", "City Lights", 192, 220.0, 0),
    ("02 - Midnight Drive - Nova.wav", "Midnight Drive", "Nova", "Neon Roads", 245, 261.6, 1),
    ("03 - 雨后的街道 - 陈默.wav", "雨后的街道", "陈默", "南方笔记", 168, 293.7, None),
    ("04 - Golden Hour - The Wanderers.wav", "Golden Hour", "The Wanderers", "Sunset Boulevard", 321, 329.6, 3),
    ("05 - 失重 - Luna.wav", "失重", "Luna", "轨道之外", 225, 349.2, None),
    ("06 - Tidal - Aria.wav", "Tidal", "Aria", "Deep Blue", 258, 392.0, 5),
]

PALETTES = [
    ("#8B5CF6", "#EC4899"),
    ("#22D3EE", "#1E3A8A"),
    ("#F59E0B", "#EF4444"),
    ("#34D399", "#0F766E"),
    ("#F472B6", "#7C3AED"),
    ("#60A5FA", "#312E81"),
]


def make_cover(index: int) -> bytes:
    c1, c2 = PALETTES[index % len(PALETTES)]
    image = QImage(640, 640, QImage.Format.Format_RGB32)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

    gradient = QLinearGradient(0, 0, 640, 640)
    gradient.setColorAt(0, QColor(c1))
    gradient.setColorAt(1, QColor(c2))
    painter.fillRect(image.rect(), gradient)

    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(255, 255, 255, 28))
    painter.drawEllipse(QRectF(330, -120, 520, 520))
    painter.setBrush(QColor(0, 0, 0, 34))
    painter.drawEllipse(QRectF(-140, 360, 560, 560))

    painter.setBrush(Qt.BrushStyle.NoBrush)
    pen = QPen(QColor(255, 255, 255, 60), 2)
    painter.setPen(pen)
    for i in range(4):
        painter.drawEllipse(QRectF(90 + i * 14, 90 + i * 14, 460 - i * 28, 460 - i * 28))

    painter.end()
    path = COVERS / f"cover_{index + 1}.png"
    image.save(str(path), "PNG")
    return path.read_bytes()


def make_wav(path: Path, seconds: int, frequency: float) -> None:
    sample_rate = 8000
    frames = bytearray()
    total = sample_rate * seconds
    for i in range(total):
        envelope = 1.0
        if i < sample_rate * 2:
            envelope = i / (sample_rate * 2)
        elif i > total - sample_rate * 2:
            envelope = (total - i) / (sample_rate * 2)
        value = int(
            2600
            * envelope
            * (math.sin(2 * math.pi * frequency * i / sample_rate)
               + 0.4 * math.sin(2 * math.pi * frequency * 1.5 * i / sample_rate))
        )
        frames += struct.pack("<h", max(-32767, min(32767, value)))
    with wave.open(str(path), "w") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sample_rate)
        handle.writeframes(bytes(frames))


def tag(path: Path, title: str, artist: str, album: str, cover: bytes | None) -> None:
    audio = WAVE(str(path))
    if audio.tags is None:
        audio.add_tags()
    audio.tags.add(TIT2(encoding=3, text=title))
    audio.tags.add(TPE1(encoding=3, text=artist))
    audio.tags.add(TALB(encoding=3, text=album))
    if cover:
        audio.tags.add(
            APIC(encoding=3, mime="image/png", type=3, desc="Cover", data=cover)
        )
    audio.save()


def main() -> None:
    app = QGuiApplication([])  # noqa: F841  (Qt 绘图需要)
    covers = {index: make_cover(index) for index in (0, 1, 3, 5)}
    for filename, title, artist, album, seconds, freq, cover_index in TRACKS:
        path = MUSIC / filename
        print("writing", filename, f"{seconds}s")
        make_wav(path, seconds, freq)
        tag(path, title, artist, album, covers.get(cover_index))
    print("done:", MUSIC)


if __name__ == "__main__":
    main()
