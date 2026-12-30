"""Qt widgets and visual language shared by Studio."""
from PyQt6.QtCore import Qt, QSize, QRectF, pyqtSignal
from PyQt6.QtGui import QPixmap, QColor, QIcon, QPainter, QPen, QImage
from PyQt6.QtSvg import QSvgRenderer
from PyQt6.QtWidgets import (QWidget, QFrame, QHBoxLayout, QVBoxLayout, QLabel, QPushButton,
                             QComboBox, QCheckBox, QSpinBox, QSizePolicy, QSlider, QScrollArea)

GREEN = '#c1f997'
INK = '#131719'
MUTED = '#9da6b1'
ICONS = {
    'gallery':'M3 4h18v16H3z M3 16l5-6 4 4 3-3 6 6 M16 8h.4',
    'lyrics':'M4 5h16M4 10h10M4 15h13M4 20h8',
    'logo':'M3 9v6M7.5 5v14M12 2v20M16.5 7v10M21 10v4',
    'templates':'M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z',
    'home':'M3 10l9-7 9 7v10H3z M9 20v-7h6v7',
    'player':'M3 4h18v16H3z M10 8l6 4-6 4z',
    'boot':'M12 2v10 M6.2 5.3a9 9 0 1 0 11.6 0',
    'palette':'M15 21a9.5 9.5 0 1 1 6-9q0 3-4 3h-2c-3 0 2 5 0 6Z M7 11h.5 M10 7h.5 M15 7h.5 M17 11h.5',
    'type':'M3 7V4h15v3 M10.5 4v16 M7 20h7 M16 11h6 M19 11v9',
    'layers':'M2 7l10-5 10 5-10 5z M2 12l10 5 10-5 M2 17l10 5 10-5',
    'controls':'M3 5h4m4 0h10 M3 12h10m4 0h4 M3 19h4m4 0h10 M7 3h4v4H7z M13 10h4v4h-4z M7 17h4v4H7z',
    'music':'M9 17V5l12-2v12 M9 9l12-2 M9 17a3 3 0 1 1-3-2h3 M21 15a3 3 0 1 1-3-2h3',
    'diagnostics':'M2 12h5l3-8 4 16 3-8h5',
    'device':'M3 4h18v16H3z M6 7h12v7H6z M11 17h2',
    'save':'M4 3h13l4 4v14H4z M8 3v6h8V3 M8 21v-8h9v8',
    'upload':'M3 15v5h18v-5 M12 16V3 M6 9l6-6 6 6',
    'download':'M3 15v5h18v-5 M12 3v13 M6 10l6 6 6-6',
    'plus':'M5 12h14M12 5v14',
    'undo':'M4 4v6h6 M4 10Q19 0 20 13q0 7-10 6',
    'redo':'M20 4v6h-6 M20 10Q5 0 4 13q0 7 10 6',
    'pause':'M8 5v14 M16 5v14',
    'play':'M6 4l13 8-13 8z',
    'image':'M3 4h18v16H3z M3 16l5-5 4 4 3-3 6 6 M16 8h.4',
    'next':'M8 5l7 7-7 7',
    'prev':'M16 5l-7 7 7 7',
    'trash':'M3 6h18 M9 6V3h6v3 M6 6l1 15h10l1-15 M10 10v7 M14 10v7',
    'copy':'M8 8h12v13H8z M4 16V3h12',
    'open':'M2 18V5h8l2 3h9v3 M2 19l3-8h17l-3 8z',
    'refresh':'M20 4v6h-6 M4 20v-6h6 M4 9a8 8 0 0 1 15-2 M20 15a8 8 0 0 1-15 2',
    'edit':'M3 21l1-5L17 3l4 4L8 20z M14 6l4 4',
}
STYLE = """
* {font-family:'Segoe UI'; font-size:14px; color:#eef1f5; outline:none}
QMainWindow,QDialog,QMessageBox {background:#121417}
QFrame#rail,QFrame#header,QFrame#tools {background:#191c20}
QFrame#rail {border-right:1px solid #2c3037}
QFrame#header {border-bottom:1px solid #2c3037}
QFrame#tools {border-left:1px solid #2c3037}
QFrame#box {background:#20242a; border:1px solid #31353b; border-radius:12px}
QFrame#rule {background:#30343a}
QLabel {background:transparent}
QLabel#version {font-size:11px; font-weight:650; color:#c1f997; background:#29372d; border-radius:5px; padding:3px 5px}
QLabel#name {font-size:19px; font-weight:700; color:#f6faf8}
QLabel#title {font-size:23px; font-weight:650}
QLabel#h {font-size:16px; font-weight:600}
QLabel#sub {color:#b4bdc8; font-size:13px}
QLabel#cap {color:#929ba6; font-size:11px; font-weight:650; letter-spacing:1px}
QLabel#green {color:#c1f997; font-size:13px; font-weight:600}
QLabel#value {font-size:13px; color:#c1f997}
QPushButton, QToolButton {background:#282c32;border:1px solid #393e46; border-radius:8px;
    font-weight:500; padding:7px 11px; min-height:19px}
QPushButton:hover, QToolButton:hover {background:#343941;border-color:#494f58}
QPushButton:pressed {background:#414750}
QPushButton:disabled {color:#717b85; background:#202329; border-color:#30343a}
QPushButton#primary:enabled {background:#c1f997;color:#142010; border-color:#c1f997;font-weight:650}
QPushButton#primary:hover {background:#dcffc2}
QPushButton#flat,QPushButton#nav,QPushButton#seg {background:transparent;border:1px solid transparent;color:#b9c0ca}
QPushButton#nav {text-align:left;padding:6px 10px;font-size:14px}
QPushButton#flat:hover,QPushButton#nav:hover,QPushButton#seg:hover {background:#292e34;color:white}
QPushButton#nav:checked {background:#29372d;color:#c1f997;font-weight:600;border-left:3px solid #c1f997;padding-left:8px}
QPushButton#seg {padding:4px 9px; font-size:13px;border-radius:6px}
QPushButton#seg:checked {background:#393f47;color:white}
QPushButton#flat:disabled {color:#59616d}
QPushButton#tile {padding:2px;background:#1f2429;border-radius:10px;border:2px solid #30353d}
QPushButton#tile:hover {border-color:#9eabb0}
QPushButton#tile:checked {border-color:#c1f997}
QPushButton:focus,QLineEdit:focus,QComboBox:focus,QSpinBox:focus {border:1px solid #87b576}
QLineEdit,QComboBox,QSpinBox,QListWidget,QPlainTextEdit {background:#111417;border:1px solid #383e45;
    border-radius:7px; padding:6px 9px; min-height:20px;selection-background-color:#41533f}
QComboBox::drop-down {width:23px;border:none}
QComboBox QAbstractItemView, QMenu {background:#24282e;border:1px solid #424852;padding:5px; selection-background-color:#3a493e}
QMenu::item {padding:6px 16px}
QMenu::item:selected {background:#3a493e}
QListWidget::item {padding:7px 5px;border-radius:5px}
QListWidget::item:selected {background:#344437;color:#c1f997}
QListWidget::item:hover {background:#343940}
QScrollArea {border:none;background:transparent}
QScrollArea > QWidget > QWidget {background:transparent}
QScrollBar:vertical {border:none;background:transparent;width:8px;margin:0}
QScrollBar::handle:vertical {background:#424a52;min-height:32px;border-radius:4px}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical {height:0}
QSlider::groove:horizontal {height:4px;border-radius:2px;background:#454b52}
QSlider::sub-page:horizontal {background:#c1f997;border-radius:2px}
QSlider::handle:horizontal {height:14px;width:14px;margin:-5px 0;border-radius:7px;background:#c1f997}
QToolTip {background:#2c3036; color:white; padding:5px; border:1px solid #484e56}
"""

def icon(key, color=MUTED, size=18):
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
           f'<path fill="none" stroke="{color}" stroke-width="{2.7 if key == "logo" else 1.8}" '
           f'stroke-linecap="round" stroke-linejoin="round" d="{ICONS[key]}"/></svg>')
    px = QPixmap(size*2, size*2)
    px.fill(Qt.GlobalColor.transparent)
    painter = QPainter(px)
    QSvgRenderer(svg.encode()).render(painter)
    painter.end()
    px.setDevicePixelRatio(2)
    return QIcon(px)


def pixmap(image):
    im = image.convert('RGBA')
    return QPixmap.fromImage(QImage(im.tobytes(), im.width, im.height, im.width*4,
                                    QImage.Format.Format_RGBA8888).copy())


def label(title, style='', wrap=False):
    w = QLabel(str(title))
    w.setTextFormat(Qt.TextFormat.PlainText)
    w.setObjectName(style)
    w.setWordWrap(wrap)
    return w


def panel(horizontal=False, style='', gap=10, padding=0):
    w = QFrame()
    w.setObjectName(style)
    box = (QHBoxLayout if horizontal else QVBoxLayout)(w)
    box.setContentsMargins(*(padding if isinstance(padding, tuple) else (padding,)*4))
    box.setSpacing(gap)
    return w, box


def line():
    w = QFrame()
    w.setObjectName('rule')
    w.setFixedHeight(1)
    return w


def row(*items, gap=8):
    w, box = panel(True, gap=gap)
    for item in items:
        if item is None:
            box.addStretch()
        elif isinstance(item, int):
            box.addSpacing(item)
        else:
            box.addWidget(item)
    return w


def scroll(page):
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    area.setWidget(page)
    return area


def button(title, fn, glyph=None, style='', tip=''):
    if glyph and title and style != 'nav':
        title = '  ' + title.lstrip()
    w = QPushButton(title)
    w.setObjectName(style)
    w.setCursor(Qt.CursorShape.PointingHandCursor)
    if glyph:
        w.setIcon(icon(glyph, INK if style == 'primary' else '#c1c9d2'))
        w.setIconSize(QSize(18,18))
        if not title:
            w.setFixedSize(34,34)
            w.setStyleSheet('padding:3px')
    if tip:
        w.setToolTip(tip)
        w.setAccessibleName(tip)
    w.clicked.connect(lambda _: fn())
    return w


class Combo(QComboBox):
    def wheelEvent(self, e):
        e.ignore()

    def paintEvent(self, e):
        super().paintEvent(e)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor('#c1c9d2'), 1.5))
        x, y = self.width()-15, self.height()//2
        p.drawLine(x-4, y-2, x, y+2)
        p.drawLine(x, y+2, x+4, y-2)


def choice(values, active, fn):
    w = Combo()
    w.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
    w.setMinimumWidth(94)
    w.setMaxVisibleItems(14)
    for k,v in values.items():
        w.addItem(str(v), k)
    keys = list(values)
    w.setCurrentIndex(keys.index(active) if active in values else 0)
    w.activated.connect(lambda i: fn(keys[i]))
    return w


class Toggle(QCheckBox):
    def __init__(self, value, fn):
        super().__init__()
        self.setFixedSize(38,22)
        self.setChecked(value)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.clicked.connect(fn)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(GREEN if self.isChecked() else '#49505a'))
        p.drawRoundedRect(self.rect(), 11, 11)
        p.setBrush(QColor(INK if self.isChecked() else '#e4e6ea'))
        p.drawEllipse(19 if self.isChecked() else 3, 3, 16, 16)


class Spin(QSpinBox):
    def wheelEvent(self, e):
        e.ignore()

    def paintEvent(self, e):
        super().paintEvent(e)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor('#b6bdc5'),1.4))
        for side in (-1, 1):
            x, y = self.width()-8, self.height()//2 + side*8
            p.drawLine(x-3,y-side, x,y+side*2)
            p.drawLine(x,y+side*2, x+3,y-side)


def number(low, high, value, fn):
    w = Spin()
    w.setRange(low, high)
    w.setValue(value)
    w.setKeyboardTracking(False)
    w.valueChanged.connect(fn)
    return w


def slider(low, high, value, fn):
    w = QSlider(Qt.Orientation.Horizontal)
    w.setRange(low, high)
    w.setValue(value)
    w.valueChanged.connect(fn)
    return w


class Canvas(QWidget):
    """Orientation-aware viewport with pointer coordinates in firmware pixels."""
    pointer = pyqtSignal(str, int, int)
    nudge = pyqtSignal(int, int)
    dropped = pyqtSignal(list)

    def __init__(self):
        super().__init__()
        self.setMinimumSize(320,210)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.screen = None
        self.panel_size = (320, 170)
        self.native = False
        self.setAcceptDrops(True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def viewport(self):
        width, height = self.panel_size
        scale = min((self.width()-42)/width, (self.height()-46)/height)
        if self.native:
            scale = min(scale,1)
        w, h = round(width*scale), round(height*scale)
        return QRectF((self.width()-w)//2, (self.height()-h)//2, w, h)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor('#181b20'))
        p.drawRoundedRect(self.rect(), 13, 13)
        p.setPen(QPen(QColor('#333941'),1.4))
        for x in range(12,self.width()-7,18):
            for y in range(12,self.height()-7,18):
                p.drawPoint(x,y)
        r = self.viewport()
        p.setPen(QPen(QColor('#474f58'), 1))
        p.setBrush(QColor('#252a30'))
        p.drawRoundedRect(r.adjusted(-14,-14,14,14), 14,14)
        p.setPen(QPen(QColor('#101114'), 1.5))
        p.setBrush(QColor('#060708'))
        p.drawRoundedRect(r.adjusted(-9,-9,9,9), 9,9)
        if self.screen:
            p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform,not self.native)
            p.drawPixmap(r, self.screen, QRectF(self.screen.rect()))

    def send(self, e, kind):
        r = self.viewport()
        if kind == 'press' and not r.contains(e.position()):
            return
        self.pointer.emit(kind, int((e.position().x()-r.x())*self.panel_size[0]/r.width()),
                          int((e.position().y()-r.y())*self.panel_size[1]/r.height()))

    def keyPressEvent(self, event):
        arrows = {Qt.Key.Key_Left: (-1, 0), Qt.Key.Key_Right: (1, 0),
                  Qt.Key.Key_Up: (0, -1), Qt.Key.Key_Down: (0, 1)}
        mods = event.modifiers()
        if event.key() in arrows and mods in (Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.ShiftModifier):
            dx, dy = arrows[event.key()]
            step = 10 if mods == Qt.KeyboardModifier.ShiftModifier else 1
            self.nudge.emit(dx * step, dy * step)
            event.accept()
        else:
            super().keyPressEvent(event)

    def mousePressEvent(self, e):
        self.send(e,'press')

    def mouseMoveEvent(self, e):
        self.send(e,'move')

    def mouseReleaseEvent(self, e):
        self.send(e,'release')

    def dragEnterEvent(self, e):
        if self.acceptDrops() and e.mimeData().hasUrls() and e.mimeData().urls()[0].isLocalFile():
            e.acceptProposedAction()

    def dropEvent(self, e):
        self.dropped.emit([u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()])
        e.acceptProposedAction()
