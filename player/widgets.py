"""自定义界面组件：图标按钮、封面、表格委托、播放栏、侧边栏等。"""

from __future__ import annotations

import math
import zlib

from PySide6.QtCore import (
    QEasingCurve,
    QPropertyAnimation,
    QRectF,
    QSize,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QFont,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QGraphicsDropShadowEffect,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QSizePolicy,
    QSlider,
    QStyle,
    QStyledItemDelegate,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from . import icons, theme
from .engine import RepeatMode
from .library import Track, format_duration
from .models import TrackFilterProxy, TrackTableModel

COVER_PALETTES = [
    ("#7C5CFF", "#2E2070"),
    ("#22D3EE", "#0B4654"),
    ("#F472B6", "#6D2348"),
    ("#34D399", "#0C4A3A"),
    ("#F59E0B", "#5A3406"),
    ("#60A5FA", "#1B3268"),
    ("#FB7185", "#5C1F2C"),
    ("#A78BFA", "#3A2A6E"),
]


def _palette_for(seed: str) -> tuple[str, str]:
    if not seed:
        return "#232935", "#14171D"
    index = zlib.crc32(seed.encode("utf-8", "ignore")) % len(COVER_PALETTES)
    return COVER_PALETTES[index]


def _row_path(rect: QRectF, radius: float, left: bool, right: bool) -> QPainterPath:
    path = QPainterPath()
    rl = radius if left else 0.0
    rr = radius if right else 0.0
    path.moveTo(rect.left() + rl, rect.top())
    path.lineTo(rect.right() - rr, rect.top())
    if rr:
        path.quadTo(rect.right(), rect.top(), rect.right(), rect.top() + rr)
    path.lineTo(rect.right(), rect.bottom() - rr)
    if rr:
        path.quadTo(rect.right(), rect.bottom(), rect.right() - rr, rect.bottom())
    path.lineTo(rect.left() + rl, rect.bottom())
    if rl:
        path.quadTo(rect.left(), rect.bottom(), rect.left(), rect.bottom() - rl)
    path.lineTo(rect.left(), rect.top() + rl)
    if rl:
        path.quadTo(rect.left(), rect.top(), rect.left() + rl, rect.top())
    path.closeSubpath()
    return path


# --------------------------------------------------------------------- 标签
class ElidedLabel(QLabel):
    """宽度不足时自动显示省略号的单行标签。"""

    def __init__(self, text: str = "", parent=None):
        super().__init__("", parent)
        self._full_text = ""
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setText(text)

    def setText(self, text: str) -> None:  # noqa: N802 (Qt 命名)
        self._full_text = text or ""
        self._refresh()

    def fullText(self) -> str:  # noqa: N802
        return self._full_text

    def _refresh(self) -> None:
        width = self.width() - 2
        if width <= 0:
            super().setText("")
            return
        elided = self.fontMetrics().elidedText(
            self._full_text, Qt.TextElideMode.ElideRight, width
        )
        super().setText(elided)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._refresh()


# --------------------------------------------------------------------- 按钮
class IconButton(QPushButton):
    def __init__(
        self,
        name: str,
        color: str = theme.TEXT_DIM,
        size: int = 18,
        checkable: bool = False,
        tooltip: str = "",
        parent=None,
    ):
        super().__init__(parent)
        self._icon_name = name
        self._color = color
        self._active_color = theme.ACCENT_LIGHT
        self._icon_size = size
        self.setObjectName("IconButton")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFlat(True)
        self.setCheckable(checkable)
        self.setFixedSize(size + 18, size + 18)
        self.setIconSize(QSize(size, size))
        if tooltip:
            self.setToolTip(tooltip)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._refresh_icon()
        self.toggled.connect(lambda _checked: self._refresh_icon())

    def _refresh_icon(self) -> None:
        color = self._active_color if self.isChecked() else self._color
        self.setIcon(icons.icon(self._icon_name, color, self._icon_size))

    def set_icon_name(self, name: str) -> None:
        if name != self._icon_name:
            self._icon_name = name
            self._refresh_icon()

    def set_icon_color(self, color: str) -> None:
        self._color = color
        self._refresh_icon()


class PlayButton(QPushButton):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("PlayButton")
        self.setFixedSize(44, 44)
        self.setIconSize(QSize(22, 22))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setToolTip("播放 / 暂停 (空格)")
        self.setIcon(icons.icon("play", "#FFFFFF", 22))
        glow = QGraphicsDropShadowEffect(self)
        glow.setBlurRadius(26)
        glow.setColor(QColor(124, 92, 255, 130))
        glow.setOffset(0, 4)
        self.setGraphicsEffect(glow)

    def set_playing(self, playing: bool) -> None:
        self.setIcon(icons.icon("pause" if playing else "play", "#FFFFFF", 22))


# --------------------------------------------------------------------- 封面
class CoverArt(QWidget):
    def __init__(self, size: int = 56, radius: int = 10, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)
        self._radius = radius
        self._pixmap: QPixmap | None = None
        self._seed = ""

    def set_cover(self, pixmap: QPixmap | None) -> None:
        self._pixmap = pixmap
        self.update()

    def set_seed(self, seed: str) -> None:
        self._seed = seed or ""
        self._pixmap = None
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        width = self.width()
        height = self.height()
        rect = QRectF(0.5, 0.5, width - 1.0, height - 1.0)
        path = QPainterPath()
        path.addRoundedRect(rect, self._radius, self._radius)
        painter.setClipPath(path)

        if self._pixmap is not None and not self._pixmap.isNull():
            dpr = self.devicePixelRatioF()
            target_w = max(1, int(round(width * dpr)))
            target_h = max(1, int(round(height * dpr)))
            scaled = self._pixmap.scaled(
                target_w,
                target_h,
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation,
            )
            sx = max(0, (scaled.width() - target_w) // 2)
            sy = max(0, (scaled.height() - target_h) // 2)
            painter.drawPixmap(
                QRectF(0, 0, width, height),
                scaled,
                QRectF(sx, sy, target_w, target_h),
            )
        else:
            top, bottom = _palette_for(self._seed)
            gradient = QLinearGradient(0, 0, width, height)
            gradient.setColorAt(0.0, QColor(top))
            gradient.setColorAt(1.0, QColor(bottom))
            painter.fillRect(rect, gradient)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(255, 255, 255, 20))
            painter.drawEllipse(QRectF(width * 0.48, -height * 0.3, width * 1.1, height * 1.1))
            note_size = max(16, int(width * 0.42))
            note = icons.pixmap("music", "#FFFFFF", note_size)
            painter.setOpacity(0.82)
            painter.drawPixmap(
                int((width - note_size) / 2),
                int((height - note_size) / 2),
                note,
            )
            painter.setOpacity(1.0)

        painter.setClipping(False)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(255, 255, 255, 28), 1))
        painter.drawRoundedRect(rect, self._radius, self._radius)
        painter.end()


# --------------------------------------------------------------------- 滑块
class FlatSlider(QSlider):
    """自绘滑块：细轨道、渐变色进度、圆点手柄，避免平台样式差异。"""

    def __init__(self, parent=None):
        super().__init__(Qt.Orientation.Horizontal, parent)
        self._hover = False
        self._pressed = False
        self.setRange(0, 100)
        self.setFixedHeight(18)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    # ---------------------------------------------------------- 交互
    def _value_for_x(self, x: float) -> int:
        if self.maximum() <= self.minimum():
            return self.minimum()
        return QStyle.sliderValueFromPosition(
            self.minimum(), self.maximum(), int(x), max(1, self.width()), False
        )

    def enterEvent(self, event):
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.isEnabled():
            self._pressed = True
            self.setValue(self._value_for_x(event.position().x()))
            self.update()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._pressed and self.isEnabled():
            self.setValue(self._value_for_x(event.position().x()))
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._pressed and event.button() == Qt.MouseButton.LeftButton:
            self._pressed = False
            self.update()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    # ---------------------------------------------------------- 绘制
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        width = self.width()
        height = self.height()
        track_height = 4.0
        top = (height - track_height) / 2.0

        enabled = self.isEnabled()
        span = self.maximum() - self.minimum()
        ratio = (
            (self.value() - self.minimum()) / span if span > 0 else 0.0
        )
        ratio = max(0.0, min(1.0, ratio))

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#272D39") if enabled else QColor("#20242E"))
        painter.drawRoundedRect(QRectF(0, top, width, track_height), 2, 2)

        radius = 6.5 if (self._hover or self._pressed) and enabled else 5.5
        center_x = radius + ratio * (width - 2 * radius)

        if ratio > 0.0:
            filled = QRectF(0, top, max(center_x, track_height), track_height)
            if enabled:
                gradient = QLinearGradient(0, 0, max(width, 1), 0)
                gradient.setColorAt(0.0, QColor("#6E4DFF"))
                gradient.setColorAt(1.0, QColor(theme.ACCENT_LIGHT))
                painter.setBrush(gradient)
            else:
                painter.setBrush(QColor("#3A3F4C"))
            painter.drawRoundedRect(filled, 2, 2)

        center_y = height / 2.0
        if enabled and (self._hover or self._pressed):
            painter.setBrush(QColor(155, 130, 255, 46))
            painter.drawEllipse(QRectF(center_x - 11, center_y - 11, 22, 22))

        painter.setBrush(QColor("#FFFFFF" if enabled else "#5A6272"))
        painter.drawEllipse(
            QRectF(center_x - radius, center_y - radius, radius * 2, radius * 2)
        )
        if enabled and self._pressed:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(255, 255, 255, 110), 1))
            painter.drawEllipse(
                QRectF(
                    center_x - radius - 3,
                    center_y - radius - 3,
                    (radius + 3) * 2,
                    (radius + 3) * 2,
                )
            )
        painter.end()


class SeekSlider(FlatSlider):
    """松开鼠标时才跳转，拖动过程中只做预览。"""

    seekRequested = Signal(int)
    dragged = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._dragging = False
        self.setRange(0, 0)
        self.setSingleStep(5000)
        self.setPageStep(30000)

    def is_dragging(self) -> bool:
        return self._dragging

    def _seek_to_x(self, x: float) -> None:
        if self.maximum() <= self.minimum():
            return
        self.setValue(self._value_for_x(x))
        self.dragged.emit(self.value())

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.isEnabled():
            self._dragging = True
            self._seek_to_x(event.position().x())
            self.update()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._dragging:
            self._seek_to_x(event.position().x())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._dragging and event.button() == Qt.MouseButton.LeftButton:
            self._dragging = False
            self.update()
            self.seekRequested.emit(self.value())
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def wheelEvent(self, event):
        event.ignore()


# --------------------------------------------------------------------- 侧边栏
class NavItem(QWidget):
    clicked = Signal()

    def __init__(self, title: str, icon_name: str = "music", parent=None):
        super().__init__(parent)
        self._title = title
        self._icon_name = icon_name
        self._count = 0
        self._active = False
        self._hover = False
        self.setFixedHeight(40)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)

    def set_active(self, active: bool) -> None:
        if self._active != active:
            self._active = active
            self.update()

    def set_count(self, count: int) -> None:
        if self._count != count:
            self._count = count
            self.update()

    def enterEvent(self, event):
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(
            event.position().toPoint()
        ):
            self.clicked.emit()
        super().mouseReleaseEvent(event)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(0, 0, self.width(), self.height())

        if self._active:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(124, 92, 255, 34))
            painter.drawRoundedRect(rect.adjusted(0, 1, -1, -1), 9, 9)
            painter.setBrush(QColor(theme.ACCENT_LIGHT))
            painter.drawRoundedRect(QRectF(0, 11, 3, self.height() - 22), 1.5, 1.5)
        elif self._hover:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(255, 255, 255, 10))
            painter.drawRoundedRect(rect.adjusted(0, 1, -1, -1), 9, 9)

        icon_color = theme.ACCENT_LIGHT if self._active else theme.MUTED
        icon_size = 18
        painter.drawPixmap(
            12,
            int((self.height() - icon_size) / 2),
            icons.pixmap(self._icon_name, icon_color, icon_size),
        )

        font = theme.ui_font(
            13,
            QFont.Weight.DemiBold if self._active else QFont.Weight.Medium,
        )
        painter.setFont(font)
        painter.setPen(QColor(theme.ACCENT_LIGHT if self._active else theme.TEXT_DIM))
        painter.drawText(
            QRectF(40, 0, self.width() - 84, self.height()),
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            self._title,
        )

        painter.setFont(theme.ui_font(11))
        painter.setPen(QColor(theme.MUTED_DIM))
        painter.drawText(
            QRectF(self.width() - 44, 0, 34, self.height()),
            int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
            str(self._count),
        )
        painter.end()


class Sidebar(QWidget):
    addFilesRequested = Signal()
    addFolderRequested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("Sidebar")
        self.setFixedWidth(246)

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 24, 18, 20)
        root.setSpacing(0)

        logo_row = QHBoxLayout()
        logo_row.setSpacing(11)
        logo = QLabel()
        logo.setPixmap(icons.app_logo(38))
        logo.setFixedSize(38, 38)
        logo_row.addWidget(logo)

        titles = QVBoxLayout()
        titles.setSpacing(1)
        app_name = QLabel("Melodia")
        app_name.setFont(theme.ui_font(17, QFont.Weight.DemiBold))
        app_name.setStyleSheet(f"color: {theme.TEXT};")
        tagline = QLabel("桌面音乐播放器")
        tagline.setFont(theme.ui_font(10))
        tagline.setStyleSheet(f"color: {theme.MUTED_DIM};")
        titles.addWidget(app_name)
        titles.addWidget(tagline)
        logo_row.addLayout(titles)
        logo_row.addStretch()
        root.addLayout(logo_row)

        root.addSpacing(28)

        section = QLabel("音乐库")
        section.setFont(theme.ui_font(11, QFont.Weight.DemiBold))
        section.setStyleSheet(f"color: {theme.MUTED_DIM};")
        root.addWidget(section)
        root.addSpacing(6)

        self.nav_all = NavItem("全部音乐", "music")
        self.nav_all.set_active(True)
        self.nav_all.clicked.connect(lambda: None)
        root.addWidget(self.nav_all)

        root.addSpacing(18)

        self.btn_add = QPushButton("添加音乐")
        self.btn_add.setObjectName("Primary")
        self.btn_add.setFixedHeight(38)
        self.btn_add.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_add.setIcon(icons.icon("plus", "#FFFFFF", 16))
        self.btn_add.setIconSize(QSize(16, 16))
        self.btn_add.setToolTip("添加音乐文件 (Ctrl+O)")
        self.btn_add.clicked.connect(self.addFilesRequested.emit)
        root.addWidget(self.btn_add)

        root.addSpacing(8)

        self.btn_folder = QPushButton("添加文件夹")
        self.btn_folder.setObjectName("Ghost")
        self.btn_folder.setFixedHeight(36)
        self.btn_folder.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_folder.setIcon(icons.icon("folder", theme.TEXT_DIM, 16))
        self.btn_folder.setIconSize(QSize(16, 16))
        self.btn_folder.setToolTip("导入整个文件夹 (Ctrl+Shift+O)")
        self.btn_folder.clicked.connect(self.addFolderRequested.emit)
        root.addWidget(self.btn_folder)

        root.addStretch(1)

        card = QFrame()
        card.setObjectName("TipCard")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(13, 11, 13, 12)
        card_layout.setSpacing(5)
        card_title = QLabel("本地播放")
        card_title.setFont(theme.ui_font(11, QFont.Weight.DemiBold))
        card_title.setStyleSheet(f"color: {theme.TEXT_DIM};")
        card_text = QLabel(
            "支持 MP3、FLAC、WAV、M4A、OGG 等格式。\n把文件或文件夹拖进窗口即可添加。"
        )
        card_text.setFont(theme.ui_font(11))
        card_text.setStyleSheet(f"color: {theme.MUTED_DIM};")
        card_text.setWordWrap(True)
        card_layout.addWidget(card_title)
        card_layout.addWidget(card_text)
        root.addWidget(card)

        root.addSpacing(14)

        version = QLabel("Melodia 1.0 · 无需联网")
        version.setFont(theme.ui_font(10))
        version.setStyleSheet(f"color: {theme.MUTED_DIM};")
        version.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(version)

    def set_count(self, count: int) -> None:
        self.nav_all.set_count(count)


# --------------------------------------------------------------------- 空状态
class EmptyState(QWidget):
    addFilesRequested = Signal()
    addFolderRequested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.addStretch(2)

        orb = QLabel()
        orb.setPixmap(self._orb_pixmap())
        orb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(orb)

        root.addSpacing(18)

        self.title = QLabel("音乐库还是空的")
        self.title.setFont(theme.ui_font(18, QFont.Weight.DemiBold))
        self.title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title.setStyleSheet(f"color: {theme.TEXT};")
        root.addWidget(self.title)

        self.subtitle = QLabel("添加本地音乐，或把文件、文件夹直接拖进窗口")
        self.subtitle.setFont(theme.ui_font(12))
        self.subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.subtitle.setStyleSheet(f"color: {theme.MUTED};")
        root.addSpacing(6)
        root.addWidget(self.subtitle)

        root.addSpacing(20)

        self.buttons = QWidget()
        buttons_row = QHBoxLayout(self.buttons)
        buttons_row.setContentsMargins(0, 0, 0, 0)
        buttons_row.setSpacing(10)
        buttons_row.addStretch()
        primary = QPushButton("添加音乐")
        primary.setObjectName("Primary")
        primary.setFixedHeight(38)
        primary.setCursor(Qt.CursorShape.PointingHandCursor)
        primary.setIcon(icons.icon("plus", "#FFFFFF", 16))
        primary.setIconSize(QSize(16, 16))
        primary.clicked.connect(self.addFilesRequested.emit)
        ghost = QPushButton("添加文件夹")
        ghost.setObjectName("Ghost")
        ghost.setFixedHeight(38)
        ghost.setCursor(Qt.CursorShape.PointingHandCursor)
        ghost.setIcon(icons.icon("folder", theme.TEXT_DIM, 16))
        ghost.setIconSize(QSize(16, 16))
        ghost.clicked.connect(self.addFolderRequested.emit)
        buttons_row.addWidget(primary)
        buttons_row.addWidget(ghost)
        buttons_row.addStretch()
        root.addWidget(self.buttons)

        root.addStretch(3)

    def _orb_pixmap(self) -> QPixmap:
        size = 92
        dpr = 2
        pm = QPixmap(size * dpr, size * dpr)
        pm.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pm)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.scale(dpr, dpr)

        rect = QRectF(5, 5, size - 10, size - 10)
        glow = QLinearGradient(rect.topLeft(), rect.bottomRight())
        glow.setColorAt(0.0, QColor(124, 92, 255, 46))
        glow.setColorAt(1.0, QColor(194, 76, 224, 18))
        painter.setPen(QPen(QColor(124, 92, 255, 60), 1))
        painter.setBrush(glow)
        painter.drawEllipse(rect)

        note = 36
        painter.drawPixmap(
            int((size - note) / 2),
            int((size - note) / 2),
            icons.pixmap("music", theme.ACCENT_LIGHT, note),
        )
        painter.end()
        pm.setDevicePixelRatio(dpr)
        return pm

    def set_mode(self, mode: str) -> None:
        if mode == "search":
            self.title.setText("没有找到相关音乐")
            self.subtitle.setText("换个关键词试试，或清空搜索条件")
            self.buttons.setVisible(False)
        else:
            self.title.setText("音乐库还是空的")
            self.subtitle.setText("添加本地音乐，或把文件、文件夹直接拖进窗口")
            self.buttons.setVisible(True)


# --------------------------------------------------------------------- 表格
class TrackDelegate(QStyledItemDelegate):
    LAST_COLUMN = 3

    def __init__(self, table: "TrackTable"):
        super().__init__(table)
        self.table = table

    def sizeHint(self, option, index):
        return QSize(0, 56)

    def paint(self, painter, option, index):
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        source_index = self.table.proxy.mapToSource(index)
        track = self.table.source_model.track_at(source_index.row())
        if track is None:
            painter.restore()
            return

        rect = QRectF(option.rect)
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        hovered = index.row() == self.table.hover_row
        current = bool(self.table.current_path) and track.path == self.table.current_path

        if selected or hovered:
            color = QColor(124, 92, 255, 40) if selected else QColor(255, 255, 255, 10)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(color)
            column = index.column()
            painter.drawPath(
                _row_path(
                    rect.adjusted(0, 3, 0, -3),
                    7,
                    column == 0,
                    column == self.LAST_COLUMN,
                )
            )

        column = index.column()
        if column == 0:
            self._paint_index(painter, rect, index.row(), current)
        elif column == 1:
            self._paint_title(painter, rect, track, current)
        elif column == 2:
            self._paint_text(painter, rect, track.display_album, theme.MUTED, 12, 10, 12)
        else:
            self._paint_text(
                painter,
                rect,
                track.duration_text,
                theme.ACCENT_LIGHT if current else theme.MUTED_DIM,
                12,
                8,
                8,
                center=True,
            )

        painter.restore()

    def _paint_index(self, painter: QPainter, rect: QRectF, row: int, current: bool):
        if current:
            phase = self.table.bars_phase
            playing = self.table.playing
            bars = 3
            bar_w = 3.0
            gap = 2.5
            max_height = 14.0
            base = 4.0
            total_w = bars * bar_w + (bars - 1) * gap
            start_x = rect.center().x() - total_w / 2
            bottom = rect.center().y() + 7
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(theme.ACCENT_LIGHT))
            for i in range(bars):
                if playing:
                    wave = 0.5 + 0.5 * math.sin(phase + i * 1.5)
                else:
                    wave = (0.36, 0.72, 0.48)[i]
                height = base + (max_height - base) * wave
                painter.drawRoundedRect(
                    QRectF(start_x + i * (bar_w + gap), bottom - height, bar_w, height),
                    1.5,
                    1.5,
                )
            return

        painter.setFont(theme.ui_font(12))
        painter.setPen(QColor(theme.MUTED_DIM))
        painter.drawText(
            rect,
            int(Qt.AlignmentFlag.AlignCenter),
            str(row + 1),
        )

    def _paint_title(self, painter: QPainter, rect: QRectF, track: Track, current: bool):
        left = rect.left() + 10
        width = max(0, rect.width() - 20)

        title_font = theme.ui_font(13, QFont.Weight.DemiBold)
        painter.setFont(title_font)
        painter.setPen(QColor(theme.ACCENT_LIGHT if current else theme.TEXT))
        title = painter.fontMetrics().elidedText(
            track.display_title, Qt.TextElideMode.ElideRight, int(width)
        )
        painter.drawText(
            QRectF(left, rect.top() + 8, width, 22),
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            title,
        )

        painter.setFont(theme.ui_font(11))
        painter.setPen(QColor("#B0A3FF" if current else theme.MUTED))
        artist = painter.fontMetrics().elidedText(
            track.display_artist, Qt.TextElideMode.ElideRight, int(width)
        )
        painter.drawText(
            QRectF(left, rect.top() + 29, width, 17),
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            artist,
        )

    def _paint_text(
        self,
        painter: QPainter,
        rect: QRectF,
        text: str,
        color: str,
        font_size: int,
        left_pad: int,
        right_pad: int,
        center: bool = False,
    ):
        painter.setFont(theme.ui_font(font_size))
        painter.setPen(QColor(color))
        width = max(0, rect.width() - left_pad - right_pad)
        elided = painter.fontMetrics().elidedText(
            text, Qt.TextElideMode.ElideRight, int(width)
        )
        target = QRectF(
            rect.left() + left_pad,
            rect.top(),
            width,
            rect.height(),
        )
        align = (
            Qt.AlignmentFlag.AlignCenter
            if center
            else Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        painter.drawText(target, int(align), elided)


class TrackTable(QTableView):
    playRequested = Signal(int)      # 源模型行号
    removeRequested = Signal(list)   # 源模型行号列表

    def __init__(self, model: TrackTableModel, proxy: TrackFilterProxy, parent=None):
        super().__init__(parent)
        self.source_model = model
        self.proxy = proxy
        self.current_path = ""
        self.playing = False
        self.bars_phase = 0.0
        self.hover_row = -1

        self.setObjectName("TrackTable")
        self.setModel(proxy)
        self.setItemDelegate(TrackDelegate(self))
        self.setMouseTracking(True)
        self.viewport().setMouseTracking(True)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setShowGrid(False)
        self.setWordWrap(False)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setSortingEnabled(True)
        self.sortByColumn(0, Qt.SortOrder.AscendingOrder)

        header = self.horizontalHeader()
        header.setFixedHeight(34)
        header.setHighlightSections(False)
        header.setSectionsClickable(True)
        header.setSortIndicatorShown(False)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        self.setColumnWidth(0, 54)
        self.setColumnWidth(2, 260)
        self.setColumnWidth(3, 92)
        header.sectionClicked.connect(lambda _c: header.setSortIndicatorShown(True))

        self.verticalHeader().setVisible(False)
        self.verticalHeader().setDefaultSectionSize(56)
        self.verticalHeader().setMinimumSectionSize(56)
        self.setTextElideMode(Qt.TextElideMode.ElideRight)

        self._bars_timer = QTimer(self)
        self._bars_timer.setInterval(120)
        self._bars_timer.timeout.connect(self._animate_bars)

        self.doubleClicked.connect(self._on_double_clicked)

    # ---------------------------------------------------------- 交互
    def _on_double_clicked(self, index) -> None:
        if not index.isValid():
            return
        source = self.proxy.mapToSource(index)
        if source.isValid():
            self.playRequested.emit(source.row())

    def mouseMoveEvent(self, event):
        super().mouseMoveEvent(event)
        index = self.indexAt(event.position().toPoint())
        row = index.row() if index.isValid() else -1
        if row != self.hover_row:
            self.hover_row = row
            self.viewport().update()

    def leaveEvent(self, event):
        super().leaveEvent(event)
        if self.hover_row != -1:
            self.hover_row = -1
            self.viewport().update()

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            index = self.currentIndex()
            if index.isValid():
                source = self.proxy.mapToSource(index)
                if source.isValid():
                    self.playRequested.emit(source.row())
                    return
        if event.key() == Qt.Key.Key_Delete:
            rows = self.selected_source_rows()
            if rows:
                self.removeRequested.emit(rows)
                return
        super().keyPressEvent(event)

    def selected_source_rows(self) -> list[int]:
        model = self.selectionModel()
        if model is None:
            return []
        rows = []
        for index in model.selectedRows(0):
            source = self.proxy.mapToSource(index)
            if source.isValid():
                rows.append(source.row())
        return sorted(set(rows))

    # ---------------------------------------------------------- 状态
    def set_current_path(self, path: str) -> None:
        self.current_path = path or ""
        self.viewport().update()

    def set_playing(self, playing: bool) -> None:
        self.playing = playing
        if playing:
            if not self._bars_timer.isActive():
                self._bars_timer.start()
        else:
            self._bars_timer.stop()
        self.viewport().update()

    def _animate_bars(self) -> None:
        self.bars_phase += 0.45
        if self.bars_phase > math.tau:
            self.bars_phase -= math.tau
        self.viewport().update()

    def select_path(self, path: str) -> None:
        row = self.source_model.source_row_for_path(path)
        if row < 0:
            return
        source_index = self.source_model.index(row, 0)
        proxy_index = self.proxy.mapFromSource(source_index)
        if not proxy_index.isValid():
            return
        self.selectionModel().setCurrentIndex(
            proxy_index,
            self.selectionModel().SelectionFlag.ClearAndSelect
            | self.selectionModel().SelectionFlag.Rows,
        )
        self.scrollTo(
            proxy_index, QAbstractItemView.ScrollHint.PositionAtCenter
        )

    def rows_visible(self) -> int:
        return self.proxy.rowCount()


# --------------------------------------------------------------------- 播放栏
class PlayerBar(QFrame):
    toggleRequested = Signal()
    previousRequested = Signal()
    nextRequested = Signal()
    seekRequested = Signal(int)
    volumeChanged = Signal(int)
    muteRequested = Signal()
    shuffleToggled = Signal(bool)
    repeatCycleRequested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("PlayerBar")
        self.setFixedHeight(104)
        self._muted = False
        self._last_position = 0

        outer = QHBoxLayout(self)
        outer.setContentsMargins(20, 10, 20, 10)
        outer.setSpacing(16)

        # ---- 左侧：当前曲目
        left = QWidget()
        left.setFixedWidth(262)
        left_layout = QHBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(12)
        self.cover = CoverArt(54, 10)
        left_layout.addWidget(self.cover, 0, Qt.AlignmentFlag.AlignVCenter)

        info = QVBoxLayout()
        info.setContentsMargins(0, 0, 0, 0)
        info.setSpacing(2)
        self.title = ElidedLabel("未在播放")
        self.title.setFont(theme.ui_font(13, QFont.Weight.DemiBold))
        self.title.setStyleSheet(f"color: {theme.TEXT};")
        self.artist = ElidedLabel("选择一首歌曲开始播放")
        self.artist.setFont(theme.ui_font(11))
        self.artist.setStyleSheet(f"color: {theme.MUTED};")
        info.addStretch(1)
        info.addWidget(self.title)
        info.addWidget(self.artist)
        info.addStretch(1)
        left_layout.addLayout(info, 1)
        outer.addWidget(left)

        # ---- 中间：控制与进度
        center = QWidget()
        center.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        center_layout = QVBoxLayout(center)
        center_layout.setContentsMargins(0, 0, 0, 0)
        center_layout.setSpacing(2)

        controls = QHBoxLayout()
        controls.setContentsMargins(0, 0, 0, 0)
        controls.setSpacing(6)
        controls.addStretch(1)
        self.shuffle_btn = IconButton("shuffle", theme.MUTED, 17, True, "随机播放")
        self.prev_btn = IconButton("prev", theme.TEXT_DIM, 19, False, "上一首 (Ctrl+←)")
        self.play_btn = PlayButton()
        self.next_btn = IconButton("next", theme.TEXT_DIM, 19, False, "下一首 (Ctrl+→)")
        self.repeat_btn = IconButton("repeat", theme.MUTED, 17, True, "列表循环")
        controls.addWidget(self.shuffle_btn)
        controls.addSpacing(4)
        controls.addWidget(self.prev_btn)
        controls.addSpacing(2)
        controls.addWidget(self.play_btn)
        controls.addSpacing(2)
        controls.addWidget(self.next_btn)
        controls.addSpacing(4)
        controls.addWidget(self.repeat_btn)
        controls.addStretch(1)
        center_layout.addLayout(controls)

        progress = QHBoxLayout()
        progress.setContentsMargins(0, 0, 0, 0)
        progress.setSpacing(10)
        self.time_current = QLabel("0:00")
        self.time_current.setObjectName("TimeLabel")
        self.time_current.setFixedWidth(42)
        self.time_current.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        self.time_total = QLabel("0:00")
        self.time_total.setObjectName("TimeLabel")
        self.time_total.setFixedWidth(42)
        self.time_total.setAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        self.seek = SeekSlider()
        self.seek.setEnabled(False)
        progress.addWidget(self.time_current)
        progress.addWidget(self.seek, 1)
        progress.addWidget(self.time_total)
        center_layout.addLayout(progress)

        outer.addWidget(center, 1)

        # ---- 右侧：音量
        right = QWidget()
        right.setFixedWidth(262)
        right_layout = QHBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(4)
        right_layout.addStretch(1)
        self.volume_btn = IconButton("volume_high", theme.MUTED, 18, False, "静音")
        self.volume = FlatSlider()
        self.volume.setRange(0, 100)
        self.volume.setValue(70)
        self.volume.setSingleStep(5)
        self.volume.setFixedWidth(100)
        self.volume.setToolTip("音量")
        right_layout.addWidget(self.volume_btn)
        right_layout.addWidget(self.volume)
        outer.addWidget(right)

        # ---- 信号
        self.play_btn.clicked.connect(self.toggleRequested.emit)
        self.prev_btn.clicked.connect(self.previousRequested.emit)
        self.next_btn.clicked.connect(self.nextRequested.emit)
        self.shuffle_btn.toggled.connect(self.shuffleToggled.emit)
        self.repeat_btn.clicked.connect(self.repeatCycleRequested.emit)
        self.seek.seekRequested.connect(self.seekRequested.emit)
        self.seek.dragged.connect(lambda ms: self.time_current.setText(
            format_duration(ms / 1000)
        ))
        self.volume.valueChanged.connect(self._on_volume_changed)
        self.volume_btn.clicked.connect(self.muteRequested.emit)

    # ---------------------------------------------------------- 对外方法
    def set_track(self, track: Track | None) -> None:
        if track is None:
            self.title.setText("未在播放")
            self.artist.setText("选择一首歌曲开始播放")
            self.cover.set_seed("")
            return
        self.title.setText(track.display_title)
        self.artist.setText(track.display_artist)
        self.cover.set_seed(track.path)
        self.title.setToolTip(track.display_title)
        self.artist.setToolTip(track.display_artist)

    def set_cover(self, pixmap: QPixmap | None) -> None:
        self.cover.set_cover(pixmap)

    def set_playing(self, playing: bool) -> None:
        self.play_btn.set_playing(playing)

    def set_position(self, milliseconds: int) -> None:
        if self.seek.is_dragging():
            return
        self._last_position = max(0, int(milliseconds))
        self.seek.blockSignals(True)
        self.seek.setValue(self._last_position)
        self.seek.blockSignals(False)
        self.time_current.setText(format_duration(self._last_position / 1000))

    def set_duration(self, milliseconds: int) -> None:
        duration = max(0, int(milliseconds))
        self.seek.setRange(0, duration)
        self.seek.setEnabled(duration > 0)
        self.time_total.setText(
            format_duration(duration / 1000) if duration > 0 else "0:00"
        )
        if duration == 0:
            self._last_position = 0
            self.seek.blockSignals(True)
            self.seek.setValue(0)
            self.seek.blockSignals(False)
            self.time_current.setText("0:00")
        else:
            value = min(self._last_position, duration)
            self.seek.blockSignals(True)
            self.seek.setValue(value)
            self.seek.blockSignals(False)
            self.time_current.setText(format_duration(value / 1000))

    def set_volume(self, volume: int) -> None:
        self.volume.blockSignals(True)
        self.volume.setValue(max(0, min(100, int(volume))))
        self.volume.blockSignals(False)
        self._update_volume_icon()

    def set_muted(self, muted: bool) -> None:
        self._muted = muted
        self._update_volume_icon()

    def set_shuffle(self, enabled: bool) -> None:
        self.shuffle_btn.blockSignals(True)
        self.shuffle_btn.setChecked(enabled)
        self.shuffle_btn.blockSignals(False)
        self.shuffle_btn.setToolTip("随机播放：开" if enabled else "随机播放：关")

    def set_repeat_mode(self, mode: RepeatMode) -> None:
        self.repeat_btn.blockSignals(True)
        self.repeat_btn.setChecked(mode != RepeatMode.OFF)
        self.repeat_btn.blockSignals(False)
        if mode == RepeatMode.ONE:
            self.repeat_btn.set_icon_name("repeat_one")
            self.repeat_btn.setToolTip("单曲循环")
        else:
            self.repeat_btn.set_icon_name("repeat")
            self.repeat_btn.setToolTip(
                "列表循环" if mode == RepeatMode.ALL else "不循环"
            )

    # ---------------------------------------------------------- 内部
    def _on_volume_changed(self, value: int) -> None:
        self._update_volume_icon()
        self.volumeChanged.emit(value)

    def _update_volume_icon(self) -> None:
        muted = getattr(self, "_muted", False)
        value = self.volume.value()
        if muted or value == 0:
            name = "volume_off"
        elif value < 50:
            name = "volume_low"
        else:
            name = "volume_high"
        self.volume_btn.set_icon_name(name)


# --------------------------------------------------------------------- 拖放遮罩
class DropOverlay(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.hide()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.fillRect(self.rect(), QColor(14, 16, 20, 220))

        rect = QRectF(self.rect()).adjusted(30, 30, -30, -30)
        pen = QPen(QColor(124, 92, 255, 190), 2, Qt.PenStyle.DashLine)
        pen.setDashPattern([6, 6])
        painter.setPen(pen)
        painter.setBrush(QColor(124, 92, 255, 16))
        painter.drawRoundedRect(rect, 16, 16)

        note_size = 46
        note = icons.pixmap("music", theme.ACCENT_LIGHT, note_size)
        painter.drawPixmap(
            int(self.width() / 2 - note_size / 2),
            int(self.height() / 2 - 74),
            note,
        )

        painter.setFont(theme.ui_font(18, QFont.Weight.DemiBold))
        painter.setPen(QColor(theme.TEXT))
        painter.drawText(
            QRectF(0, self.height() / 2 - 14, self.width(), 34),
            int(Qt.AlignmentFlag.AlignCenter),
            "松开即可导入音乐",
        )
        painter.setFont(theme.ui_font(12))
        painter.setPen(QColor(theme.MUTED))
        painter.drawText(
            QRectF(0, self.height() / 2 + 22, self.width(), 24),
            int(Qt.AlignmentFlag.AlignCenter),
            "支持添加单个文件或整个文件夹",
        )
        painter.end()


# --------------------------------------------------------------------- 浮层提示
class Toast(QLabel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("Toast")
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.hide()

        self._effect = QGraphicsOpacityEffect(self)
        self._effect.setOpacity(0.0)
        self.setGraphicsEffect(self._effect)

        self._animation = QPropertyAnimation(self._effect, b"opacity", self)
        self._animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._animation.finished.connect(self._on_animation_finished)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._fade_out)

        self._bottom_offset = 124

    def show_message(self, text: str, duration: int = 2200) -> None:
        self.setText(text)
        self.adjustSize()
        self.reposition()
        self.show()
        self.raise_()
        self._animate_to(1.0, 160)
        self._timer.start(duration)

    def reposition(self) -> None:
        parent = self.parentWidget()
        if parent is None:
            return
        self.adjustSize()
        x = int((parent.width() - self.width()) / 2)
        y = int(parent.height() - self._bottom_offset - self.height())
        self.move(max(8, x), max(8, y))

    def _animate_to(self, value: float, duration: int) -> None:
        self._animation.stop()
        self._animation.setStartValue(self._effect.opacity())
        self._animation.setEndValue(value)
        self._animation.setDuration(duration)
        self._animation.start()

    def _fade_out(self) -> None:
        self._animate_to(0.0, 260)

    def _on_animation_finished(self) -> None:
        if self._effect.opacity() < 0.05:
            self.hide()
