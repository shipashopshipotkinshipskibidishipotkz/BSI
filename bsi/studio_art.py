"""Qt music inspector. Source tracks are read only, edits go to a new copy."""
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from threading import Event

from PyQt6.QtCore import QObject, QSignalBlocker, Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import QApplication, QFileDialog, QListWidget, QMessageBox, QVBoxLayout, QWidget

from studio_device import verify_device
from studio_tracks import FORMATS, artwork, copy_with_cover, jpeg, open_track, prepare_cache, square
from studio_ui import button, icon, label, line, panel, pixmap, row

AUDIO = 'Аудиофайлы (' + ' '.join('*' + suffix for suffix in FORMATS) + ')'
PHOTOS = 'Фото (*.png *.jpg *.jpeg *.bmp *.gif *.webp)'


def _scan(directory, stop):
    tracks = []
    for path in directory.rglob('*'):
        if stop.is_set():
            return None
        if path.suffix.lower() in FORMATS and path.is_file():
            tracks.append(path)
    return sorted(tracks)


def _cover(path, photo=False):
    data = jpeg(path) if photo else artwork(open_track(path))
    thumb = square(BytesIO(data), 176) if data else None
    return data, thumb, photo


def _save(src, dst, cover, prepared, device):
    data = cover if prepared else jpeg(BytesIO(cover))
    if device and dst.drive.casefold() == device.root.drive.casefold():
        dst = verify_device(device).mount / dst.relative_to(device.root)
    copy_with_cover(src, dst, data)


class _Music(QObject):
    """Keep the list, pending photo and worker alive when the inspector is rebuilt."""
    changed = pyqtSignal()

    def __init__(self, window):
        super().__init__(window)
        self.paths = []
        self.index = -1
        self.cover, self.thumb, self.prepared = None, None, False
        self.busy = ''
        self.cancellable = False
        self.stop = Event()
        self.progress = ''
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._poll)
        QApplication.instance().aboutToQuit.connect(self._close)

    def _close(self):
        self.timer.stop()
        self.stop.set()
        self.pool.shutdown(wait=False, cancel_futures=True)

    def _run(self, title, worker, args, done, cancellable=False):
        self.busy = title
        self.cancellable = cancellable
        self.stop.clear()
        self.progress = ''
        self.done = done
        self.job = self.pool.submit(worker, *args)
        self.timer.start(55)
        self.changed.emit()

    def _poll(self):
        if not self.job.done():
            if self.progress and self.busy != self.progress:
                self.busy = self.progress
                self.changed.emit()
            return
        self.timer.stop()
        self.busy = ''
        self.cancellable = False
        job, done = self.job, self.done
        self.job = self.done = None
        try:
            done(job.result())
        except Exception as exc:
            QMessageBox.warning(self.parent(), 'Обложки', str(exc))
        self.changed.emit()

    @property
    def track(self):
        return self.paths[self.index] if self.index >= 0 else None

    def populate(self, paths):
        if paths is None:
            return
        self.paths = paths
        self.select(0 if paths else -1)

    def scan(self, folder):
        self._run('Поиск треков…', _scan, (folder, self.stop), self.populate, True)

    def select(self, index):
        self.index = index
        self.cover, self.thumb, self.prepared = None, None, False
        self.parent().music_preview(None)
        if self.track:
            self._run('Чтение обложки…', _cover, (self.track,), self._preview)
        else:
            self.changed.emit()
            QMessageBox.information(self.parent(), 'Музыка', 'В этой папке нет поддерживаемых треков.')

    def photo(self, path):
        self._run('Подготовка фото…', _cover, (path, True), self._preview)

    def _preview(self, result):
        self.cover, self.thumb, self.prepared = result
        self.parent().music_preview(self.thumb.resize((56, 56)) if self.thumb else None)

    def save(self, dst):
        args = self.track, dst, self.cover, self.prepared, self.parent().device
        self._run('Сохранение копии…', _save, args, lambda _: self.populate([dst, *self.paths]))

    def cache(self, folder):
        def progress(i, name):
            self.progress = f'Миниатюры  ·  {i} из {len(self.paths)}'
        args = self.paths, folder, self.stop, progress
        self._run('Подготовка кэша…', prepare_cache, args, self._report, True)

    def _report(self, result):
        counts, error = result
        detail = (f"Записано — {counts['saved']}\nУже в кэше — {counts['duplicate']}\n"
                  f"Без обложки — {counts['missing']}\nСовпадений ячеек — {counts['collision']}\n"
                  f"Ошибок — {counts['error']}")
        title = 'Остановлено' if self.stop.is_set() else 'Кэш microSD'
        QMessageBox.information(self.parent(), title, detail + ('\n\n' + error if error else ''))


class _Inspector(QWidget):
    def __init__(self, music):
        super().__init__()
        self.music = music
        self.shown = None
        self.setAcceptDrops(True)
        box = QVBoxLayout(self)
        box.setContentsMargins(0, 0, 0, 0)
        box.setSpacing(10)
        self.count = label('', 'green')
        self.cancel = button('Стоп', self.stop, style='flat')
        box.addWidget(row(label('Треки', 'h'), None, self.count, self.cancel))
        self.files = button('Файлы', self.choose, 'music')
        self.folder = button('Папка', self.directory, 'open', tip='Включая вложенные папки')
        box.addWidget(row(self.files, self.folder))
        self.hint = label('Перетащите сюда треки или папку с музыкой.\nMP3, FLAC, M4A, WAV, AIFF', 'sub', True)
        box.addWidget(self.hint)
        self.tracks = QListWidget()
        self.tracks.setAccessibleName('Треки')
        self.tracks.setFixedHeight(146)
        self.tracks.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.tracks.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.tracks.setUniformItemSizes(True)
        self.tracks.currentRowChanged.connect(music.select)
        box.addWidget(self.tracks)
        box.addWidget(line())
        self.note = label('', 'sub')
        box.addWidget(row(label('Обложка', 'h'), None, self.note))
        self.canvas = label('')
        self.canvas.setFixedSize(88, 88)
        self.canvas.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.canvas.setStyleSheet('background:#111417; border-radius:8px')
        self.pick = button('Выбрать фото', self.picture, 'image')
        self.reset = button('Вернуть из тегов', lambda: music.select(music.index), 'undo', 'flat')
        controls, bar = panel(gap=6)
        bar.addWidget(self.pick)
        bar.addWidget(self.reset)
        box.addWidget(row(self.canvas, controls, gap=12))
        self.save = button('Сохранить копию трека', self.export, 'copy', 'primary')
        box.addWidget(self.save)
        box.addWidget(label('В копию добавится JPEG 336 × 336 без перекодирования звука. Оригинал сохранится.', 'sub', True))
        box.addWidget(line())
        box.addWidget(label('Миниатюры для microSD', 'h'))
        box.addWidget(label('Studio берёт обложки из тегов всех треков в списке. Выберите корень карты или папку для экспорта GILB/ART1.', 'sub', True))
        self.cache = button('Подготовить кэш', self.warm, 'download')
        box.addWidget(self.cache)
        music.changed.connect(self.sync)
        self.sync()

    def sync(self):
        m = self.music
        if self.shown is not m.paths:
            self.shown = m.paths
            with QSignalBlocker(self.tracks):
                self.tracks.clear()
                self.tracks.addItems([path.name for path in m.paths])
                self.tracks.setCurrentRow(m.index)
            self.hint.setVisible(not m.paths)
            self.tracks.setVisible(bool(m.paths))
        ready = not m.busy
        for widget in (self.files, self.folder, self.tracks):
            widget.setEnabled(ready)
        self.cache.setEnabled(ready and bool(m.paths))
        self.pick.setEnabled(ready and bool(m.track))
        self.reset.setEnabled(ready and m.prepared)
        self.save.setEnabled(ready and bool(m.cover))
        self.count.setText(m.busy or (str(len(m.paths)) if m.paths else ''))
        self.cancel.setVisible(m.cancellable)
        self.cancel.setEnabled(not m.stop.is_set())
        self.tracks.setToolTip(str(m.track or ''))
        if m.thumb:
            image = pixmap(m.thumb)
            image.setDevicePixelRatio(2)
            self.canvas.setPixmap(image)
            self.note.setText('Новое фото' if m.prepared else f'Из тегов · {len(m.cover)/1024:.1f} КБ')
        else:
            self.canvas.setPixmap(icon('music', size=36).pixmap(36, 36))
            self.note.setText('Нет в тегах' if ready and m.track else '')

    def stop(self):
        self.music.stop.set()
        self.cancel.setEnabled(False)

    def source(self):
        if self.music.track:
            return str(self.music.track.parent)
        device = self.music.parent().device
        return str(device.root) if device else ''

    def choose(self):
        names, _ = QFileDialog.getOpenFileNames(self, 'Выберите треки', self.source(), AUDIO)
        if names:
            self.music.populate(list(map(Path, names)))

    def directory(self):
        folder = QFileDialog.getExistingDirectory(self, 'Папка с музыкой', self.source())
        if folder:
            self.music.scan(Path(folder))

    def picture(self):
        name, _ = QFileDialog.getOpenFileName(self, 'Фото для обложки', '', PHOTOS)
        if name:
            self.music.photo(Path(name))

    def export(self):
        src = self.music.track
        suggested = src.with_stem(src.stem + ' (BSI)')
        name, _ = QFileDialog.getSaveFileName(self, 'Новая копия трека', str(suggested),
                                              f'Аудиофайл (*{src.suffix})',
                                              options=QFileDialog.Option.DontConfirmOverwrite)
        if name:
            self.music.save(Path(name))

    def warm(self):
        folder = QFileDialog.getExistingDirectory(self, 'Корень microSD или папка для экспорта GILB/ART1')
        if folder:
            self.music.cache(Path(folder))

    def dragEnterEvent(self, event):
        urls = event.mimeData().urls()
        if not self.music.busy and urls and all(url.isLocalFile() for url in urls):
            event.acceptProposedAction()

    def dropEvent(self, event):
        files = [Path(url.toLocalFile()) for url in event.mimeData().urls() if url.isLocalFile()]
        if self.music.busy or not files:
            return
        if len(files) == 1 and files[0].is_dir():
            self.music.scan(files[0])
        elif all(path.suffix.lower() in FORMATS for path in files):
            self.music.populate(files)
        elif len(files) == 1 and self.music.track:
            self.music.photo(files[0])
        else:
            return
        event.acceptProposedAction()


def music_page(window):
    if not hasattr(window, '_music'):
        window._music = _Music(window)
    return _Inspector(window._music)
