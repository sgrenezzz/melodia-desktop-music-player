"""配色、字体与全局样式表。"""

from PySide6.QtGui import QFont

# ---------------------------------------------------------------- 调色板
BG = "#0E1014"
SIDEBAR = "#0A0C10"
SURFACE = "#14171D"
SURFACE_HOVER = "#1A1F28"
ELEVATED = "#1B2029"
BORDER = "#232833"
BORDER_SOFT = "#1A1E26"
TEXT = "#EDF0F5"
TEXT_DIM = "#C3CAD7"
MUTED = "#8A93A5"
MUTED_DIM = "#667082"
ACCENT = "#7C5CFF"
ACCENT_LIGHT = "#9B82FF"
ACCENT_HOVER = "#8F73FF"
ACCENT_DEEP = "#6A4AE8"
DANGER = "#FF5C7A"

ACCENT_RGB = (124, 92, 255)

FONT_FAMILIES = [
    "Microsoft YaHei UI",
    "Segoe UI Variable Text",
    "Segoe UI",
    "PingFang SC",
    "Arial",
]


def ui_font(pixel_size: int = 13, weight: QFont.Weight = QFont.Weight.Normal) -> QFont:
    """返回统一字体（按像素指定，保证与样式表尺寸一致）。"""
    font = QFont()
    font.setFamilies(FONT_FAMILIES)
    font.setPixelSize(pixel_size)
    font.setWeight(weight)
    return font


QSS = f"""
* {{
    outline: none;
}}

QWidget {{
    color: {TEXT};
    background: transparent;
}}

QMainWindow, QWidget#Root {{
    background: {BG};
}}

QWidget#MainPanel {{
    background: {BG};
}}

QWidget#Sidebar {{
    background: {SIDEBAR};
    border-right: 1px solid {BORDER_SOFT};
}}

QFrame#PlayerBar {{
    background: #0B0D11;
    border-top: 1px solid {BORDER_SOFT};
}}

QLabel {{
    background: transparent;
}}

QLabel#Muted {{
    color: {MUTED};
}}

QLabel#TimeLabel {{
    color: {MUTED_DIM};
    font-size: 11px;
}}

/* ------------------------------------------------------------ 搜索框 */
QLineEdit#SearchBox {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 9px;
    padding: 7px 12px;
    color: {TEXT};
    font-size: 13px;
    selection-background-color: {ACCENT};
    selection-color: #FFFFFF;
}}
QLineEdit#SearchBox:hover {{
    border-color: #2E3542;
}}
QLineEdit#SearchBox:focus {{
    background: {SURFACE_HOVER};
    border-color: #3D3560;
}}

/* -------------------------------------------------------------- 按钮 */
QPushButton {{
    border: none;
    color: {TEXT_DIM};
    font-size: 13px;
}}

QPushButton#Primary {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                stop:0 #8B6BFF, stop:1 {ACCENT_DEEP});
    color: #FFFFFF;
    border-radius: 9px;
    padding: 8px 14px;
    font-weight: 600;
}}
QPushButton#Primary:hover {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                stop:0 #9A7EFF, stop:1 #7557F0);
}}
QPushButton#Primary:pressed {{
    background: {ACCENT_DEEP};
}}
QPushButton#Primary:disabled {{
    background: #2A2F3A;
    color: {MUTED_DIM};
}}

QPushButton#Ghost {{
    background: transparent;
    border: 1px solid {BORDER};
    border-radius: 9px;
    padding: 7px 14px;
    color: {TEXT_DIM};
}}
QPushButton#Ghost:hover {{
    background: {SURFACE_HOVER};
    border-color: #333A48;
    color: {TEXT};
}}
QPushButton#Ghost:pressed {{
    background: #202631;
}}

QPushButton#IconButton {{
    background: transparent;
    border: none;
    border-radius: 8px;
}}
QPushButton#IconButton:hover {{
    background: rgba(255, 255, 255, 0.06);
}}
QPushButton#IconButton:pressed {{
    background: rgba(255, 255, 255, 0.10);
}}

QPushButton#PlayButton {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 #8B6BFF, stop:1 {ACCENT_DEEP});
    border-radius: 22px;
}}
QPushButton#PlayButton:hover {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                stop:0 #9A7EFF, stop:1 #7557F0);
}}
QPushButton#PlayButton:pressed {{
    background: {ACCENT_DEEP};
}}

/* -------------------------------------------------------------- 表格 */
QTableView#TrackTable {{
    background: transparent;
    border: none;
    gridline-color: transparent;
    selection-background-color: transparent;
    selection-color: {TEXT};
    font-size: 13px;
}}
QHeaderView {{
    background: transparent;
}}
QHeaderView::section {{
    background: transparent;
    color: {MUTED_DIM};
    border: none;
    padding: 4px 8px;
    font-size: 11px;
    font-weight: 600;
}}
QHeaderView::section:hover {{
    color: {TEXT_DIM};
}}

/* ------------------------------------------------------------ 滚动条 */
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px 1px;
}}
QScrollBar::handle:vertical {{
    background: #2C3340;
    min-height: 32px;
    border-radius: 4px;
}}
QScrollBar::handle:vertical:hover {{
    background: #3B4454;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: transparent;
}}

/* -------------------------------------------------------------- 菜单 */
QMenu {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 8px;
    padding: 6px;
}}
QMenu::item {{
    padding: 7px 24px 7px 28px;
    border-radius: 6px;
    color: {TEXT_DIM};
    font-size: 12px;
}}
QMenu::item:selected {{
    background: #232A36;
    color: {TEXT};
}}
QMenu::item:disabled {{
    color: {MUTED_DIM};
}}
QMenu::separator {{
    height: 1px;
    background: {BORDER};
    margin: 5px 8px;
}}
QMenu::icon {{
    left: 10px;
}}

/* ------------------------------------------------------------ 提示框 */
QToolTip {{
    background: {ELEVATED};
    color: {TEXT};
    border: 1px solid #333A48;
    border-radius: 6px;
    padding: 5px 9px;
    font-size: 12px;
}}

/* ------------------------------------------------------------ 对话框 */
QDialog, QProgressDialog, QMessageBox {{
    background: {SURFACE};
}}
QProgressBar {{
    background: #252B36;
    border: none;
    border-radius: 4px;
    height: 7px;
    text-align: center;
    color: transparent;
}}
QProgressBar::chunk {{
    background: {ACCENT};
    border-radius: 4px;
}}
QDialog QPushButton, QMessageBox QPushButton, QProgressDialog QPushButton {{
    background: {SURFACE_HOVER};
    border: 1px solid {BORDER};
    border-radius: 7px;
    padding: 6px 16px;
    color: {TEXT_DIM};
    min-width: 62px;
}}
QDialog QPushButton:hover, QMessageBox QPushButton:hover, QProgressDialog QPushButton:hover {{
    background: #232A36;
    border-color: #333A48;
}}

/* -------------------------------------------------------------- 其它 */
QFrame#TipCard {{
    background: #11151B;
    border: 1px solid {BORDER_SOFT};
    border-radius: 10px;
}}
QLabel#Toast {{
    background: {ELEVATED};
    border: 1px solid #303747;
    border-radius: 9px;
    padding: 8px 16px;
    color: {TEXT};
    font-size: 12px;
}}
"""
