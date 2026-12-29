"""Edit UTF-8 sidecars. Match the timestamp rules in services/lyrics.c."""
from pathlib import Path
import re

from PyQt6.QtCore import Qt, QUrl
from PyQt6.QtGui import QKeySequence, QShortcut, QTextCursor
from PyQt6.QtMultimedia import QAudioOutput, QMediaPlayer
from PyQt6.QtWidgets import QDialog, QFileDialog, QPlainTextEdit, QSlider, QVBoxLayout

from studio_theme import replace_bytes
from studio_ui import button, label, panel, row

STAMP = re.compile(r'\[(\d{1,3}):([0-5]\d)(?:[.:](\d{1,3}))?\]', re.ASCII)
HEADER = re.compile(r'\[[a-z][a-z0-9_-]*:.*\]', re.I)
OFFSET = re.compile(r'\[offset:([+-]?\d{1,6})\]', re.I | re.ASCII)
MAX_MS = 6553499


def clock(ms):
    minutes, rest = divmod(ms, 60000)
    return f'{minutes:02d}:{rest//1000:02d}.{rest%1000//10:02d}'


def stamps(line):
    pos = 0
    while match := STAMP.match(line, pos):
        m, s, f = match.groups()
        yield (int(m)*60 + int(s))*1000 + int((f or '').ljust(3, '0')), match.end()
        pos = match.end()


def offset_ms(text):
    values = [int(m[1]) for line in text.splitlines() if (m := OFFSET.fullmatch(line))]
    return int(values[-1]/100)*100 if values else 0


def timeline(text, strict=False):
    offset = offset_ms(text)
    result = []
    for i, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        if HEADER.fullmatch(line):
            if strict and line.lower().startswith('[offset:') and not OFFSET.fullmatch(line):
                raise ValueError(f'Проверьте смещение в строке {i}.')
            continue
        times = list(stamps(line))
        if not times or len(times) > 8 or line[times[-1][1]:].startswith('['):
            if strict:
                raise ValueError(f'Строка {i} должна начинаться с 1–8 меток [мм:сс.xx].')
            continue
        words = re.sub(r'<\d+:[^>]*>', '', line[times[-1][1]:]).strip()
        for ms, _ in times:
            if strict and ms > MAX_MS:
                raise ValueError(f'Время в строке {i} превышает предел плеера.')
            result.append((max(0, min(6553400, ms//100*100-offset)), i, words))
    return sorted(result)


def encode(text):
    data = (text.rstrip('\n')+'\n').encode()
    if b'\0' in data or len(data) > 4095:
        raise ValueError('Плеер принимает до 4095 байт UTF-8 без нулевых символов.')
    if not 1 <= len(timeline(text, True)) <= 192:
        raise ValueError('Нужно от 1 до 192 меток времени.')
    return data


def shifted(text, delta):
    lines = []
    for line in text.split('\n'):
        times = list(stamps(line))
        if times:
            adjusted = [ms+delta for ms, _ in times]
            if min(adjusted) < 0 or max(adjusted) > MAX_MS:
                raise ValueError('Сдвиг выводит метку за пределы времени плеера.')
            line = ''.join('['+clock(ms)+(str(ms%10) if ms%10 else '')+']' for ms in adjusted) + line[times[-1][1]:]
        lines.append(line)
    return '\n'.join(lines)


class Lyrics(QDialog):
    def __init__(self, studio, track=None):
        super().__init__(studio)
        self.setWindowTitle('Текст песни · BSI Studio')
        self.resize(790, min(646, self.screen().availableGeometry().height()-65))
        self.track = self.source = None
        self.cues = []
        self.player = QMediaPlayer(self)
        self.output = QAudioOutput(self)
        self.player.setAudioOutput(self.output)
        self.output.setVolume(0.35)
        box = QVBoxLayout(self)
        box.setContentsMargins(22, 18, 22, 18)
        box.setSpacing(12)
        box.addWidget(row(label('Текст песни', 'title'), None,
                          button('Выбрать трек', self.choose, 'music'), button('LRC или TXT', self.browse, 'open')))
        player, controls = panel(style='box', padding=14)
        self.name = label('Выберите трек для синхронизации', 'h', True)
        self.play = button('Старт', self.toggle, 'play')
        self.play.setEnabled(False)
        self.seek = QSlider(Qt.Orientation.Horizontal)
        self.seek.setRange(0, 0)
        self.seek.sliderMoved.connect(self.player.setPosition)
        self.seek.sliderReleased.connect(lambda: self.player.setPosition(self.seek.value()))
        self.position = label(clock(0), 'value')
        self.preview = label('Здесь появится текущая строка', 'green')
        self.preview.setMinimumWidth(0)
        self.preview.setFixedHeight(24)
        controls.addWidget(self.name)
        controls.addWidget(row(self.play, self.seek, self.position))
        controls.addWidget(self.preview)
        box.addWidget(player)
        box.addWidget(row(button('Поставить метку   F4', self.mark, 'plus', 'primary'),
                          button('К строке   F5', self.jump, 'next'), None, label('Сдвинуть всё', 'sub'),
                          button('−0,1 с', lambda: self.shift(-100)), button('+0,1 с', lambda: self.shift(100))))
        self.editor = QPlainTextEdit()
        self.editor.setPlaceholderText('Вставьте текст, по одной строке на фразу. Включите трек и нажимайте F4 в начале каждой фразы.')
        self.editor.textChanged.connect(self.refresh)
        box.addWidget(self.editor, 1)
        self.status = label('', 'sub', True)
        self.stats = label('', 'value')
        box.addWidget(row(self.stats, None, button('Сохранить как…', lambda: self.save(True)),
                          button('Сохранить LRC', self.save, 'save', 'primary')))
        box.addWidget(self.status)
        self.player.positionChanged.connect(self.update_position)
        self.player.durationChanged.connect(lambda ms: self.seek.setMaximum(ms))
        self.player.playbackStateChanged.connect(lambda state: self.play.setText(
            'Пауза' if state == QMediaPlayer.PlaybackState.PlayingState else 'Старт'))
        self.player.errorOccurred.connect(lambda *_: self.status.setText('Ошибка аудио · '+self.player.errorString()))
        self.finished.connect(lambda: self.player.stop())
        for keys, fn in [('F4', self.mark), ('F5', self.jump), ('Ctrl+S', self.save), ('F6', self.toggle)]:
            shortcut = QShortcut(QKeySequence(keys), self)
            shortcut.activated.connect(fn)
        self.refresh()
        if track:
            self.open_track(Path(track))

    def refresh(self):
        text = self.editor.toPlainText()
        self.cues = timeline(text)
        self.stats.setText(f'{len(self.cues)} / 192 меток   ·   {len((text.rstrip(chr(10))+chr(10)).encode())} / 4095 Б')
        self.status.setText('F4 — метка и следующая строка. F5 — перейти к метке. F6 — пуск или пауза.')
        self.update_position(self.player.position())

    def update_position(self, ms):
        if not self.seek.isSliderDown():
            self.seek.setValue(ms)
        self.position.setText(clock(ms))
        active = next((words for time, _, words in reversed(self.cues) if time <= ms), '')
        self.preview.setText(self.preview.fontMetrics().elidedText(active or '—', Qt.TextElideMode.ElideRight,
                                                                   max(300, self.width()-80)))

    def toggle(self):
        if self.track:
            if self.player.isPlaying():
                self.player.pause()
            else:
                self.player.play()

    def mark(self):
        cursor = self.editor.textCursor()
        while cursor.block().isValid():
            line = cursor.block().text()
            if line.strip() and not HEADER.fullmatch(line):
                break
            if not cursor.movePosition(QTextCursor.MoveOperation.NextBlock):
                self.status.setText('Установите курсор на строку текста.')
                return
        times = list(stamps(line))
        if len(times) > 1:
            self.status.setText('У строки несколько меток. Исправьте нужную вручную.')
            return
        ms = self.player.position() + offset_ms(self.editor.toPlainText())
        if not 0 <= ms <= MAX_MS:
            self.status.setText('Метка за пределами времени плеера. Проверьте offset.')
            return
        cursor.movePosition(QTextCursor.MoveOperation.StartOfBlock)
        if times:
            cursor.setPosition(cursor.position()+times[0][1], QTextCursor.MoveMode.KeepAnchor)
        cursor.insertText('['+clock(ms)+']')
        if not cursor.movePosition(QTextCursor.MoveOperation.NextBlock):
            cursor.movePosition(QTextCursor.MoveOperation.EndOfBlock)
            cursor.insertBlock()
        self.editor.setTextCursor(cursor)
        self.editor.setFocus()

    def jump(self):
        index = self.editor.textCursor().blockNumber()+1
        for time, i, _ in self.cues:
            if i == index:
                self.player.setPosition(time)
                return
        self.status.setText('В этой строке нет метки.')

    def shift(self, delta):
        try:
            changed = shifted(self.editor.toPlainText(), delta)
            cursor = self.editor.textCursor()
            cursor.select(QTextCursor.SelectionType.Document)
            cursor.insertText(changed)
        except ValueError as exc:
            self.status.setText(str(exc))

    def discard(self):
        return not self.editor.document().isModified() or self.parent().confirm(
            'Отменить правки текста?', 'Несохранённые метки и правки будут потеряны.')

    def reject(self):
        if self.discard():
            super().reject()

    def choose(self):
        file, _ = QFileDialog.getOpenFileName(self, 'Трек', str(self.track or ''),
            'Аудио (*.flac *.mp3 *.m4a *.aac *.wav *.ogg *.opus *.wma *.aif *.aiff *.wv *.ape *.dsf *.dff)')
        if file:
            self.open_track(Path(file))

    def open_track(self, path):
        sidecar = path.with_suffix('.lrc')
        if sidecar.exists():
            if not self.read(sidecar):
                return
        elif self.track and self.track != path:
            if not self.discard():
                return
            self.editor.clear()
            self.source = None
        self.track = path
        self.name.setText(path.name)
        self.name.setToolTip(str(path))
        self.player.setSource(QUrl.fromLocalFile(str(path.resolve())))
        self.play.setEnabled(True)

    def browse(self):
        file, _ = QFileDialog.getOpenFileName(self, 'Текст песни', str(self.source or ''), 'Текст (*.lrc *.txt)')
        if file:
            self.read(Path(file))

    def read(self, path):
        try:
            with path.open('rb') as f:
                data = f.read(65537)
            if len(data) > 65536 or b'\0' in data:
                raise ValueError('Откройте текст UTF-8 размером до 64 КБ.')
            text = data.decode('utf-8-sig')
            if not self.discard():
                return False
            self.source = path
            self.editor.setPlainText(text)
            self.status.setText('Открыт файл · '+str(path))
            return True
        except (ValueError, OSError) as exc:
            self.status.setText(str(exc))
            return False

    def save(self, choose=False):
        try:
            data = encode(self.editor.toPlainText())
            path = (self.track or self.source or Path('Текст')).with_suffix('.lrc')
            if choose or not (self.track or self.source):
                file, _ = QFileDialog.getSaveFileName(self, 'Сохранить текст', str(path), 'Текст песни (*.lrc)',
                    options=QFileDialog.Option.DontConfirmOverwrite)
                if not file:
                    return
                path = Path(file)
            if path.suffix.lower() != '.lrc':
                raise ValueError('Укажите файл с расширением .lrc.')
            if path.exists() and not self.parent().confirm('Заменить текст песни?', str(path)):
                return
            replace_bytes(path, data)
            self.source = path
            self.editor.document().setModified(False)
            self.status.setText('Сохранено · '+str(path))
        except (OSError, ValueError) as exc:
            self.status.setText(str(exc))
