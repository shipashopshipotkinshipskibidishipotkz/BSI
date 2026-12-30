"""A local gallery of portable BSIT1 themes, with lazy cover previews."""
from pathlib import Path

from PyQt6.QtCore import QSize, Qt, QTimer
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QDialog, QFileDialog, QLineEdit, QListWidget, QListWidgetItem, QVBoxLayout

from studio_scene import scene
from studio_template import EXTENSION, Template
from studio_ui import button, label, pixmap, row

FILTER = 'Тема BSI (*.bsitpl)'


class Gallery(QDialog):
    def __init__(self, studio):
        super().__init__(studio)
        self.studio = studio
        self.store = studio.store
        self.setWindowTitle('Галерея тем · BSI Studio')
        self.resize(880, min(660, self.screen().availableGeometry().height()-65))
        box = QVBoxLayout(self)
        box.setContentsMargins(22, 20, 22, 20)
        box.setSpacing(12)
        self.search = QLineEdit()
        self.search.setPlaceholderText('Найти по названию')
        self.search.textChanged.connect(self.filter)
        box.addWidget(row(label('Галерея тем', 'title'), None, self.search, button('Импорт', self.browse, 'download')))
        self.tiles = QListWidget()
        self.tiles.setViewMode(QListWidget.ViewMode.IconMode)
        self.tiles.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.tiles.setMovement(QListWidget.Movement.Static)
        self.tiles.setIconSize(QSize(236, 126))
        self.tiles.setGridSize(QSize(262, 172))
        self.tiles.setSpacing(4)
        self.tiles.setWordWrap(False)
        self.tiles.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.tiles.itemDoubleClicked.connect(lambda _: self.open_theme())
        self.tiles.currentItemChanged.connect(self.selection)
        box.addWidget(self.tiles, 1)
        self.note = label('', 'sub', True)
        box.addWidget(self.note)
        self.export = button('Экспорт', self.export_theme, 'upload')
        self.open_button = button('Открыть в редакторе', self.open_theme, 'edit', 'primary')
        box.addWidget(row(self.export, None, button('Закрыть', self.reject), self.open_button))
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.thumbnail)
        self.finished.connect(lambda: self.timer.stop())
        self.reload()

    def reload(self, active=None):
        self.tiles.clear()
        for name in self.store.names():
            item = QListWidgetItem(name, self.tiles)
            item.setToolTip(name)
            if name == active:
                self.tiles.setCurrentItem(item)
        self.next_tile = 0
        self.timer.start(15)
        self.filter()

    def filter(self):
        query = self.search.text().strip().casefold()
        for i in range(self.tiles.count()):
            tile = self.tiles.item(i)
            tile.setHidden(query not in tile.text().casefold())
        self.selection()

    def selection(self):
        item = self.tiles.currentItem()
        enabled = item is not None and not item.isHidden() and not item.data(Qt.ItemDataRole.UserRole)
        self.open_button.setEnabled(enabled)
        self.export.setEnabled(enabled)
        if not self.tiles.count():
            self.note.setText('Сохраните тему в Studio или импортируйте файл .bsitpl с компьютера.')
        elif item and not item.isHidden():
            self.note.setText(item.toolTip())
        else:
            self.note.setText('Выберите тему для просмотра или экспорта. Всего тем · '+str(self.tiles.count()))

    def thumbnail(self):
        if self.next_tile >= self.tiles.count():
            self.timer.stop()
            return
        item = self.tiles.item(self.next_tile)
        self.next_tile += 1
        try:
            template = self.store.load(item.text())
            template.profile.portrait = self.studio.profile.portrait
            im, _ = scene(template, 'idle', self.studio.album)
            item.setIcon(QIcon(pixmap(im).scaled(self.tiles.iconSize(), Qt.AspectRatioMode.KeepAspectRatio,
                                                 Qt.TransformationMode.SmoothTransformation)))
        except Exception as exc:
            item.setToolTip(f'{item.text()} · {exc}')
            item.setData(Qt.ItemDataRole.UserRole, True)
            self.selection()

    def import_file(self, path):
        template = Template.load(path)
        # Render both major screens before adding the archive to the library.
        for screen in ('idle', 'np'):
            scene(template, screen, self.studio.album)
        existing = {n.casefold() for n in self.store.names()}
        name = template.name
        index = 1
        while template.name.casefold() in existing:
            index += 1
            suffix = f' ({index})'
            template.name = name[:64-len(suffix)]+suffix
        self.store.save(template)
        self.search.clear()
        self.reload(template.name)
        return template.name

    def browse(self):
        file, _ = QFileDialog.getOpenFileName(self, 'Импорт темы', '', FILTER)
        if file:
            try:
                self.import_file(file)
            except Exception as exc:
                self.studio.error(exc)

    def export_theme(self):
        name = self.tiles.currentItem().text()
        file, _ = QFileDialog.getSaveFileName(self, 'Экспорт темы', name+EXTENSION, FILTER)
        if file:
            try:
                if Path(file).suffix.lower() != EXTENSION:
                    raise ValueError('Выберите файл .bsitpl.')
                self.store.load(name).save(file)
                self.note.setText('Экспортировано · '+str(file))
            except Exception as exc:
                self.studio.error(exc)

    def open_theme(self):
        if self.open_button.isEnabled() and self.studio.can_replace():
            name = self.tiles.currentItem().text()
            try:
                template = self.store.load(name)
                self.studio.load(template, name)
                self.accept()
            except Exception as exc:
                self.studio.error(exc)
