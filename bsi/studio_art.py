"""Qt music inspector. Source tracks are read only, edits go to a new copy."""
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from threading import Event

from PyQt6.QtCore import QObject, QSignalBlocker, Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import QApplication, QFileDialog, QListWidget, QMessageBox, QVBoxLayout, QWidget
from PIL import Image

from studio_device import verify_device
from studio_crop import Crop
from studio_tracks import (FORMATS, FRONT_SIZE, artwork, cache_pixels, copy_with_cover, jpeg, open_track,
                           prepare_cache, square)
from studio_scene import slot_for
from studio_ui import button, choice, icon, label, line, panel, pixmap, row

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
    thumb = square(BytesIO(data), FRONT_SIZE) if data else None
    previews = {}
    if data:
        for hd, side in ((True,112), (False,56)):
            pixels = cache_pixels(data,hd)[int(hd)]
            previews[hd] = Image.frombytes('RGB',(side,side),pixels,'raw','BGR;16')
    return data, thumb, photo, previews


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
        self.previews = {}
        self.busy = ''
        self.cancellable = False
        self.stop = Event()
        self.progress = ''
        self.hd = True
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
        if paths is None or not self.can_discard():
            return
        self.paths = paths
        self.prepared = False
        self.select(0 if paths else -1)

    def can_discard(self):
        return not self.prepared or self.parent().confirm(
            'Отменить правку обложки?', 'Новое фото не сохранено. Чтобы оставить его, сохраните копию трека.')

    def scan(self, folder):
        self._run('Поиск треков…', _scan, (folder, self.stop), self.populate, True)

    def scan_player(self):
        device = self.parent().device
        if not device:
            return
        def find():
            root = verify_device(device).mount
            paths = _scan(root,self.stop)
            verify_device(device)
            return [device.root / p.relative_to(root) for p in paths] if paths is not None else None
        self._run('Поиск на плеере…',find,(),self.populate,True)

    def select(self, index):
        if not self.can_discard():
            self.changed.emit()
            return
        self.index = index
        self.cover, self.thumb, self.prepared = None, None, False
        self.previews = {}
        self.parent().music_preview(None)
        if self.track:
            self._run('Чтение обложки…', _cover, (self.track,), self._preview)
        else:
            self.changed.emit()
            QMessageBox.information(self.parent(), 'Музыка', 'В этой папке нет поддерживаемых треков.')

    def photo(self, path):
        try:
            crop = Crop(self.parent(),path,'cover')
            try:
                if crop.exec():
                    adjusted = crop.preview_image((FRONT_SIZE,FRONT_SIZE))
                    self._run('Подготовка фото…',_cover,(adjusted,True),self._preview)
            finally:
                crop.deleteLater()
        except Exception as exc:
            self.parent().error(exc)

    def _preview(self, result):
        self.cover, self.thumb, self.prepared, self.previews = result
        self.quality(self.hd)

    def quality(self, hd):
        self.hd = hd
        if self.track:
            self.parent().music_preview(self.previews.get(hd))
        self.changed.emit()

    def save(self, dst):
        args = self.track, dst, self.cover, self.prepared, self.parent().device
        def saved(_):
            self.prepared = False
            self.populate([dst, *self.paths])
        self._run('Сохранение копии…', _save, args, saved)

    def cache(self, folder, device=None):
        if self.prepared:
            return
        paths = tuple(self.paths)
        high = self.hd
        def progress(i, name):
            self.progress = f'Обложки  ·  {i} из {len(paths)}'
        def verify():
            try:
                return verify_device(device).mount
            except OSError:
                self.stop.set()
                raise
        def prepare():
            root = verify() if device else folder
            return prepare_cache(paths, root, self.stop, progress, high, verify if device else None)
        self._run('Подготовка обложек…', prepare, (), self._report, True)

    def _report(self, result):
        counts, error = result
        detail = (f"Записано — {counts['saved']}\nУже в кэше — {counts['duplicate']}\n"
                  f"Без обложки — {counts['missing']}\nСовпадений ячеек — {counts['collision']}\n"
                  f"Ошибок — {counts['error']}")
        title = 'Остановлено' if self.stop.is_set() else 'Обложки треков'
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
        self.scan_player = button('Найти треки на плеере', music.scan_player, 'device')
        box.addWidget(self.scan_player)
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
        self.edit = button('Редактировать',lambda: music.photo(BytesIO(music.cover)), 'edit')
        self.reset = button('Вернуть из тегов', lambda: music.select(music.index), 'undo', 'flat')
        controls, bar = panel(gap=6)
        bar.addWidget(self.pick)
        bar.addWidget(self.edit)
        bar.addWidget(self.reset)
        box.addWidget(row(self.canvas, controls, gap=12))
        self.save = button('Сохранить копию трека', self.export, 'copy', 'primary')
        box.addWidget(self.save)
        box.addWidget(label('В копию добавится JPEG 560 × 560 без перекодирования звука. Оригинал сохранится.', 'sub', True))
        box.addWidget(line())
        box.addWidget(label('Качество на плеере','h'))
        self.mode = choice({True:'Высокое · 112 × 112', False:'Совместимое · 56 × 56'},music.hd,music.quality)
        box.addWidget(self.mode)
        self.message = label('', 'green', True)
        box.addWidget(self.message)
        self.description = label('', 'sub',True)
        box.addWidget(self.description)
        self.direct = button('Подготовить на плеере',self.on_device,'device')
        box.addWidget(self.direct)
        self.cache = button('На microSD или в папку', self.warm, 'download')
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
        if self.tracks.currentRow() != m.index:
            with QSignalBlocker(self.tracks):
                self.tracks.setCurrentRow(m.index)
        ready = not m.busy
        for widget in (self.files, self.folder, self.tracks):
            widget.setEnabled(ready)
        available = ready and bool(m.paths) and not m.prepared
        self.cache.setEnabled(available)
        self.scan_player.setVisible(m.parent().device is not None)
        self.scan_player.setEnabled(ready)
        self.mode.setEnabled(ready)
        self.direct.setVisible(m.hd)
        self.direct.setEnabled(available and bool(m.parent().device))
        profile = m.parent().profile
        message = ''
        if profile.settings.get('embedded_art') == 'off':
            message = 'Для показа обложек включите «Плеер → Брать из тегов».'
        elif slot_for(profile, 'np', True) == 'character':
            message = 'В разделе «Плеер» вместо обложки выбрано своё фото или GIF.'
        self.message.setText(message)
        self.message.setVisible(bool(message))
        detail = ('BSI 1.3.2-dev · по 31 КиБ на обложку. Подходит для внутреннего диска и microSD.'
                  if m.hd else 'Для старых прошивок выберите корень microSD. Готовые обложки 112 × 112 сохраняют приоритет.')
        self.description.setText('Подготовить обложки из тегов всех треков списка. '+detail+
                                 (' Сначала сохраните новое фото в копию трека.' if m.prepared else ''))
        self.pick.setEnabled(ready and bool(m.track))
        self.edit.setEnabled(ready and bool(m.cover))
        self.reset.setEnabled(ready and m.prepared)
        self.save.setEnabled(ready and bool(m.cover))
        self.count.setText(m.busy or (str(len(m.paths)) if m.paths else ''))
        self.cancel.setVisible(m.cancellable)
        self.cancel.setEnabled(not m.stop.is_set())
        self.tracks.setToolTip(str(m.track or ''))
        if m.thumb:
            image = pixmap(m.thumb.resize((176,176),Image.Resampling.LANCZOS))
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
        folder = QFileDialog.getExistingDirectory(self, 'Корень microSD или папка для экспорта обложек')
        if folder:
            d = self.music.parent().device
            if d and Path(folder) == d.root:
                if not self.music.hd:
                    self.music.parent().error('Для совместимых обложек выберите microSD.')
                    return
                self.on_device()
            else:
                self.music.cache(Path(folder))

    def on_device(self):
        window = self.music.parent()
        d = window.device
        if d and window.confirm('Подготовить обложки на Echo Mini?',
                f'На {d.root.drive} будут записаны миниатюры для {len(self.music.paths)} треков. '
                'Используются фото из тегов сохранённых файлов. Сами треки не изменятся.'):
            self.music.cache(None,d)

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
