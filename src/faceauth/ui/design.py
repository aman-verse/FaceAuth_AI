from collections.abc import Callable

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

MINT = "#69efd0"
ICONS = {
    "FaceAuth AI": "M3 8V5Q3 3 5 3H8 M16 3H19Q21 3 21 5V8 M21 16V19Q21 21 19 21H16 "
    "M8 21H5Q3 21 3 19V16 M8 9V11 M16 9V11 M8 15Q12 19 16 15",
    "Dashboard": "M3 3H10V10H3Z M14 3H21V10H14Z M3 14H10V21H3Z M14 14H21V21H14Z",
    "Authenticate": "M12 2L21 6V11Q21 18 12 22Q3 18 3 11V6Z M8 12L11 15L16 9",
    "Enrollment": "M10 3A4 4 0 1 1 9.99 3 M2 21V19Q2 14 10 14Q14 14 15 16 "
    "M19 10V17 M15.5 13.5H22.5",
    "Profiles": "M9 3A4 4 0 1 1 8.99 3 M2 21V19Q2 14 9 14Q16 14 16 19V21 "
    "M16 4Q22 8 16 11 M18 15Q22 16 22 21",
    "History": "M3 10A9 9 0 1 1 5 18 M3 4V10H9 M12 7V12L16 14",
    "Settings": "M3 7H8 M12 7H21 M3 17H13 M17 17H21 M8 4H12V10H8Z M13 14H17V20H13Z",
    "Lock": "M5 10H19V21H5Z M8 10V7A4 4 0 0 1 16 7V10 M12 14V17",
    "Camera": "M2 6H7L9 3H15L17 6H22V20H2Z M16 13A4 4 0 1 1 8 13A4 4 0 1 1 16 13",
}


def icon(name: str, color: str = MINT) -> QIcon:
    data = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">
    <path d="{ICONS[name]}" fill="none" stroke="{color}" stroke-width="1.8"
    stroke-linecap="round" stroke-linejoin="round"/></svg>"""
    pix = QPixmap(72, 72)
    pix.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pix)
    QSvgRenderer(data.encode()).render(painter)
    painter.end()
    return QIcon(pix)


def label(text: str, role: str = "body", wrap: bool = False) -> QLabel:
    widget = QLabel()
    widget.setTextFormat(Qt.TextFormat.PlainText)
    widget.setText(text)
    widget.setObjectName(role)
    widget.setWordWrap(wrap)
    return widget


def button(text: str, callback: Callable, role: str = "secondary") -> QPushButton:
    widget = QPushButton(text)
    widget.setObjectName(role)
    widget.setCursor(Qt.CursorShape.PointingHandCursor)
    widget.setMinimumHeight(40)
    widget.clicked.connect(callback)
    return widget


def layout(
    parent: QWidget | None = None, *, row: bool = False, gap: int = 14, pad: int = 0
) -> QVBoxLayout | QHBoxLayout:
    box = QHBoxLayout(parent) if row else QVBoxLayout(parent)
    box.setContentsMargins(pad, pad, pad, pad)
    box.setSpacing(gap)
    return box


def card(role: str = "card") -> QFrame:
    frame = QFrame()
    frame.setObjectName(role)
    return frame


def brand() -> QHBoxLayout:
    row = layout(row=True, gap=9)
    mark = QLabel()
    mark.setPixmap(icon("FaceAuth AI").pixmap(QSize(34, 34)))
    row.addWidget(mark)
    row.addWidget(label("FaceAuth AI", "brand"))
    row.addStretch()
    return row


STYLE = """
QWidget {color:#eef4f9; font:14px "Segoe UI", "DejaVu Sans";}
QMainWindow, QDialog, QWidget#base, QMessageBox {background:#0b111b}
QFrame#sidebar {background:#101925; border-right:1px solid #223044}
QFrame#card {background:#131e2d; border:1px solid #2a394b; border-radius:17px}
QFrame#hero {background:qradialgradient(cx:.5,cy:.46,radius:.67,fx:.5,fy:.46,
 stop:0 #123c40, stop:1 #101d2a); border-radius:16px; border:1px solid #20414a}
QLabel {background:transparent}
QLabel#title {font-size:30px; font-weight:700}
QLabel#heading {font-size:18px; font-weight:600}
QLabel#brand {font-size:21px; font-weight:700}
QLabel#muted {color:#a6b7cb; font-size:14px}
QLabel#caption {color:#899fb8; font-size:12px; font-weight:600; letter-spacing:1px}
QLabel#accent {color:#69efd0; font-size:14px; font-weight:600}
QLabel#error {color:#ff9eaa}
QLabel#camera {color:#69efd0; background:#122d31; padding:7px 13px; border-radius:12px}
QLabel#preview {background:#09121d; border-radius:12px; border:1px solid #293a4c}
QPushButton {background:#213146; border:1px solid #34485e; border-radius:9px;
 padding:0 14px; font-weight:600}
QPushButton:hover {background:#2e425a}
QPushButton#primary {background:#69efd0;color:#062927;border:0}
QPushButton#primary:hover {background:#93f6e1}
QPushButton#danger {color:#ffabb4;background:#351f2d;border-color:#543043}
QPushButton#danger:hover {background:#542939}
QPushButton#nav {text-align:left; color:#b7c8da; background:transparent;border:0;padding:0 12px}
QPushButton#nav:hover {background:#172637}
QPushButton#nav:checked {background:#153a3d;color:#7bf2d8}
QPushButton:focus {border:1px solid #69efd0}
QPushButton:disabled,QPushButton#primary:disabled {background:#192535;color:#75869a;border:0}
QLineEdit,QComboBox,QSpinBox,QDoubleSpinBox {background:#0d1623;color:#eef4f9;
 border:1px solid #32445a; border-radius:8px; min-height:39px; padding:0 10px;
 selection-background-color:#24665e}
QLineEdit:focus,QComboBox:focus,QSpinBox:focus,QDoubleSpinBox:focus {border-color:#69efd0}
QAbstractItemView {background:#131e2d; selection-background-color:#1d494b;
 selection-color:white;outline:none;border:0}
QHeaderView::section {background:#19283a;color:#a9bed1;font-weight:600;
 padding:10px 6px;border:0;text-align:left}
QTableWidget {background:#131e2d;alternate-background-color:#162232;gridline-color:#253346}
QCheckBox {spacing:9px}
QCheckBox::indicator {width:17px;height:17px}
QProgressBar {border:none;background:#283949;border-radius:4px;max-height:8px}
QProgressBar::chunk {background:#69efd0;border-radius:4px}
QToolTip {color:#dae5f2;background:#152437;border:1px solid #34485e}
"""
