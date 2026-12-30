"""Read a local copy or the selected player's log without opening a template."""
from pathlib import Path

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (QDialog, QFileDialog, QHeaderView, QTreeWidget,
                             QTreeWidgetItem, QVBoxLayout)

from studio_device import detect_devices
from studio_diagnostics import LOG_NAME, PROBLEMS, STATE, from_player, load_log
from studio_ui import Combo, GREEN, MUTED, button, icon, label, panel, row


AMBER = '#ffd492'


class Diagnostics(QDialog):
    def __init__(self, studio):
        super().__init__(studio)
        self.setWindowTitle('Диагностика плеера · BSI Studio')
        self.resize(885, min(704, self.screen().availableGeometry().height() - 62))
        self.pool = studio.pool
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.finished.connect(lambda: self.timer.stop())
        self.sessions = []
        self.source = None
        self.current = None

        box = QVBoxLayout(self)
        box.setContentsMargins(22, 18, 22, 18)
        box.setSpacing(12)
        logo = label('')
        logo.setPixmap(icon('diagnostics', GREEN, 28).pixmap(28, 28))
        box.addWidget(row(logo, label('Диагностика плеера', 'title'), None,
                          label('ECHOLOG.TXT  /  ТОЛЬКО ЧТЕНИЕ', 'cap')))
        self.devices = Combo()
        self.devices.setMinimumWidth(201)
        self.read = button('Считать с плеера', self.read_player, 'device')
        self.refresh = button('', self.rescan, 'refresh', tip='Обновить список плееров')
        self.open_file = button('Открыть файл', self.browse, 'open')
        self.controls = row(self.devices, self.refresh, self.read, None, self.open_file)
        box.addWidget(self.controls)
        self.list_devices(studio.devices, studio.device)

        summary, info = panel(style='box', padding=(15, 11, 15, 13), gap=5)
        self.title = label('Откройте журнал плеера', 'h')
        self.state = label('', 'green')
        self.hint = label('Подключите Echo Mini в режиме USB disk или выберите сохранённый ECHOLOG.TXT. '
                          'Studio покажет версию прошивки, состояние экрана, звука, карты и очереди.', 'sub', True)
        info.addWidget(row(self.title, None, self.state))
        info.addWidget(self.hint)
        box.addWidget(summary)

        self.stats, stats = panel(True, gap=9)
        self.values = []
        for _ in range(4):
            card, fields = panel(style='box', padding=(12, 8, 12, 8), gap=3)
            key, value = label('', 'cap'), label('', 'h')
            fields.addWidget(key)
            fields.addWidget(value)
            self.values.append((key, value))
            stats.addWidget(card, 1)
        self.stats.hide()
        box.addWidget(self.stats)
        self.file = label('Журнал не выбран', 'sub')
        self.session = Combo()
        self.session.addItem('Сеансы')
        self.session.setFixedWidth(275)
        self.session.setEnabled(False)
        self.session.currentIndexChanged.connect(self.show_session)
        box.addWidget(row(self.file, None, self.session))
        self.modules = label('', 'sub')
        self.modules.setToolTip('Число записей о загрузке модулей за видимую часть сеанса. Это не число песен или ошибок.')
        self.timeline = QTreeWidget()
        self.timeline.setHeaderLabels(['С запуска, с', 'Событие'])
        self.timeline.setRootIsDecorated(False)
        self.timeline.setUniformRowHeights(True)
        self.timeline.setMinimumHeight(98)
        self.timeline.setStyleSheet("""
            QTreeWidget {background:#171a1e;border:1px solid #31353b;border-radius:8px;padding:4px}
            QHeaderView::section {background:#20242a;color:#b4bdc8;padding:6px;border:none;font-size:13px}
            QTreeWidget::item {height:29px;padding-left:4px}
            QTreeWidget::item:selected {background:#324236}
            QTreeWidget::item:hover {background:#292e34}
        """)
        self.timeline.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.timeline.setColumnWidth(0, 115)
        self.timeline.currentItemChanged.connect(self.show_line)
        box.addWidget(self.timeline, 1)
        box.addWidget(self.modules)
        self.raw = label('Выберите событие для просмотра исходной строки.', 'sub')
        self.raw.setMinimumWidth(0)
        self.raw.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        box.addWidget(self.raw)
        self.export = button('Сохранить отчёт', self.save, 'save', 'primary')
        self.export.setEnabled(False)
        box.addWidget(row(label('Отчёт не содержит названий песен, путей и серийных номеров.', 'sub'),
                          None, self.export, button('Закрыть', self.reject)))

    def list_devices(self, devices, selected=None):
        self.devices.clear()
        self.devices.addItem('Выберите плеер' if devices else 'Плеер не подключён', None)
        for d in devices:
            self.devices.addItem(f'Echo Mini  ·  {d.root.drive}', d)
            if len(devices) == 1 or (selected and selected.identity == d.identity):
                self.devices.setCurrentIndex(self.devices.count() - 1)
        self.devices.setEnabled(bool(devices))
        self.read.setEnabled(bool(devices))

    def rescan(self):
        selected = self.devices.currentData()
        self.start(detect_devices, lambda found: self.list_devices(found, selected))

    def read_player(self):
        device = self.devices.currentData()
        if not device:
            self.devices.showPopup()
            return
        self.start(lambda: from_player(device),
                   lambda items: self.loaded(device.root / LOG_NAME, items))

    def browse(self):
        name, _ = QFileDialog.getOpenFileName(self, 'Открыть журнал', '', 'Журнал (*.txt *.log);;Все файлы (*)')
        if name:
            path = Path(name)
            self.start(lambda: load_log(path), lambda items: self.loaded(path, items))

    def start(self, worker, done):
        self.controls.setEnabled(False)
        self.export.setEnabled(False)
        self.file.setText('Читаю данные…')
        self.job = self.pool.submit(worker)
        self.done_job = done
        self.timer.start(50)

    def poll(self):
        if not self.job.done():
            return
        self.timer.stop()
        self.controls.setEnabled(True)
        self.export.setEnabled(self.current is not None)
        self.file.setText(self.source.name[:42] if self.source else 'Журнал не выбран')
        try:
            result = self.job.result()
        except (OSError, ValueError) as exc:
            self.parent().error(exc)
            return
        self.done_job(result)

    def loaded(self, path, sessions):
        self.sessions = sessions
        self.source = path
        self.file.setText((path.drive + '  ·  ' if path.drive else '') + path.name[:42])
        self.file.setToolTip(str(path))
        self.session.blockSignals(True)
        self.session.clear()
        for index, item in enumerate(sessions):
            name = 'Последний' if index == 0 else f'Ранее · {index}'
            marker = '  •' if item.kinds & PROBLEMS else ''
            self.session.addItem(f'{name}   ·   до {item.end} с{marker}')
        self.session.blockSignals(False)
        self.session.setEnabled(len(sessions) > 1)
        self.export.setEnabled(True)
        self.show_session(0)

    def show_session(self, index):
        self.current = session = self.sessions[index]
        title, hint = session.conclusion()
        self.title.setText(title)
        if session.omitted or session.dropped:
            hint += ' Часть записей недоступна.'
        self.hint.setText(hint)
        self.state.setText('●  microSD · ' + STATE[session.state])
        for (key, value), (caption, text) in zip(self.values, session.summary()):
            key.setText(caption)
            value.setText(text)
            value.setStyleSheet('color:' + (MUTED if text == 'Нет данных' else
                                            AMBER if text == 'Резервный режим' else '#eef1f5'))
        self.stats.show()
        self.modules.setText(f'Загрузки модулей в журнале    ·    Обложки   {session.art_loads}    ·    Визуализация   {session.stage_loads}')
        self.state.setStyleSheet('color:' + (AMBER if session.state in ('missing','ro','pending') else
                                            GREEN if session.state == 'present' else MUTED))
        self.timeline.clear()
        self.raw.setText('В сеансе нет распознанных событий.')
        focus = None
        for event in session.events:
            item = QTreeWidgetItem([event.time, event.description])
            item.setData(0, Qt.ItemDataRole.UserRole, event.raw)
            item.setToolTip(1, event.description)
            item.setForeground(0, QColor(MUTED))
            if event.kind in PROBLEMS:
                item.setForeground(1, QColor(AMBER))
                focus = item
            self.timeline.addTopLevelItem(item)
        if session.events:
            self.timeline.setCurrentItem(focus or self.timeline.topLevelItem(0))

    def show_line(self, item, _old):
        if item:
            line = item.data(0, Qt.ItemDataRole.UserRole)
            self.raw.setToolTip(line)
            self.raw.setText(self.raw.fontMetrics().elidedText(line, Qt.TextElideMode.ElideRight, self.width() - 55))

    def save(self):
        name, _ = QFileDialog.getSaveFileName(self, 'Сохранить отчёт на ПК',
                                             str(Path.home() / 'BSI-диагностика.txt'), 'Текст (*.txt)')
        if not name:
            return
        path = Path(name)
        try:
            if (path.name.upper() == LOG_NAME or path.resolve() == self.source.resolve()
                    or (path.exists() and self.source.exists() and path.samefile(self.source))):
                raise ValueError('Выберите новое имя отчёта, чтобы сохранить исходный журнал.')
            path.write_text(self.current.report(), encoding='utf-8-sig')
        except (OSError, ValueError) as exc:
            self.parent().error(exc)
            return
        self.raw.setText('Отчёт сохранён на диск.')
