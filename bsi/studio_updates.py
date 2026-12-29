"""Read-only, opt-in firmware check. No player data goes to GitHub."""
import json
from pathlib import Path
import re
from urllib.request import Request, urlopen

from PyQt6.QtCore import QTimer, QUrl
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import QCheckBox, QDialog, QLineEdit, QVBoxLayout

from studio_device import verify_device
from studio_ui import button, label, panel, row

REPO = 'shipashopshipotkinshipskibidishipotkz/BSI'
API = f'https://api.github.com/repos/{REPO}/releases?per_page=100'
VERSION = re.compile(r'v?(\d+)\.(\d+)\.(\d+)(?:-(dev|alpha|beta|rc)\.?(\d*))?', re.ASCII)


def version(value):
    match = VERSION.fullmatch(value.strip())
    if not match:
        raise ValueError('Укажите версию в формате 1.4.0 или 1.4.0-rc2.')
    major, minor, patch, stage, number = match.groups()
    return int(major), int(minor), int(patch), ('dev', 'alpha', 'beta', 'rc', None).index(stage), int(number or 0)


def latest(releases, preview=False):
    candidates = []
    if not isinstance(releases, list):
        raise ValueError('GitHub не вернул список выпусков.')
    for item in releases:
        if not isinstance(item, dict) or item.get('draft'):
            continue
        tag = item.get('tag_name', '')
        if not isinstance(tag, str) or not VERSION.fullmatch(tag):
            continue
        key = version(tag)
        if not preview and (item.get('prerelease') or key[3] < 4):
            continue
        assets = item.get('assets') or []
        if any(isinstance(asset, dict) and re.fullmatch(r'MINIV\d+\.IMG|BSI-[\w.-]+-512M\.zip',
                                                       str(asset.get('name')), re.I) for asset in assets):
            candidates.append((key, tag))
    if not candidates:
        raise ValueError('Нет подходящих выпусков для Echo Mini 512 МБ в выбранном канале.')
    return max(candidates)[1]


def fetch(preview=False):
    request = Request(API, headers={'User-Agent': 'BSI-Studio', 'Accept': 'application/vnd.github+json'})
    with urlopen(request, timeout=10) as response:
        data = response.read(4*1024*1024+1)
    if len(data) > 4*1024*1024:
        raise ValueError('Ответ GitHub слишком большой.')
    return latest(json.loads(data), preview)


def detected(device):
    path = Path(verify_device(device).mount) / 'ECHOLOG.TXT'
    with path.open('rb') as f:
        f.seek(max(0, f.seek(0, 2)-1024*1024))
        lines = f.read(1024*1024).decode('utf-8', 'replace').splitlines()
    verify_device(device)
    for line in reversed(lines):
        value = line.partition('BSI firmware ')[2].strip()
        if VERSION.fullmatch(value):
            return value
    return ''


class Updates(QDialog):
    def __init__(self, studio):
        super().__init__(studio)
        self.setWindowTitle('Обновления · BSI Studio')
        self.setFixedWidth(546)
        self.pool = studio.pool
        self.job = None
        self.tag = ''
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.finished.connect(lambda: self.timer.stop())
        box = QVBoxLayout(self)
        box.setContentsMargins(22, 20, 22, 20)
        box.setSpacing(14)
        box.addWidget(label('Прошивка Echo Mini', 'title'))
        box.addWidget(label('ТОЛЬКО ДЛЯ МОДЕЛИ 512 МБ', 'green'))
        self.current = QLineEdit()
        self.current.setPlaceholderText('Например, 1.4.0-rc2')
        box.addWidget(row(label('Установленная версия'), self.current))
        self.current.textChanged.connect(self.render)
        box.addWidget(label('Сверьте с «Настройки → Система → О плеере». На старых версиях укажите номер вручную.', 'sub', True))
        self.preview = QCheckBox('Учитывать предварительные выпуски')
        self.preview.toggled.connect(self.reset)
        box.addWidget(self.preview)
        card, content = panel(style='box', padding=15)
        self.state = label('', 'h', True)
        self.detail = label('', 'sub', True)
        content.addWidget(self.state)
        content.addWidget(self.detail)
        box.addWidget(card)
        self.check = button('Проверить', self.start, 'refresh', 'primary')
        self.link = button('Открыть выпуск', self.open_release, 'download')
        box.addWidget(row(self.link, None, self.check))
        self.reset()
        if studio.device:
            self.submit(detected, studio.device)
            self.state.setText('Читаю версию из журнала…')

    def reset(self):
        self.tag = ''
        self.link.setEnabled(False)
        self.state.setText('Проверка по запросу')
        self.detail.setText('Studio запрашивает список выпусков BSI на GitHub. Данные плеера остаются на ПК. Установка выполняется отдельно.')

    def submit(self, fn, arg):
        self.job = self.pool.submit(fn, arg)
        self.reading = fn is detected
        self.check.setEnabled(False)
        self.preview.setEnabled(False)
        self.timer.start(80)

    def start(self):
        try:
            if self.current.text().strip():
                version(self.current.text())
        except ValueError as exc:
            self.state.setText(str(exc))
            return
        self.reset()
        self.state.setText('Проверяю выпуски…')
        self.submit(fetch, self.preview.isChecked())

    def poll(self):
        if not self.job.done():
            return
        self.timer.stop()
        self.check.setEnabled(True)
        self.preview.setEnabled(True)
        self.reset()
        try:
            value = self.job.result()
            if self.reading:
                if value and not self.current.text():
                    self.current.setText(value)
                    self.state.setText('Версия из журнала · '+value)
            else:
                self.tag = value
                self.render()
        except Exception as exc:
            self.state.setText('Введите версию вручную' if self.reading else 'Не удалось проверить обновления')
            if not self.reading:
                self.detail.setText(str(exc))

    def render(self):
        if not self.tag:
            return
        self.link.setEnabled(True)
        current = self.current.text().strip()
        try:
            if not current:
                title = 'Последний выпуск'
            elif version(self.tag) > version(current):
                title = 'Доступно обновление'
            elif version(self.tag) == version(current):
                title = 'Установлена актуальная версия'
            else:
                title = 'Установлена более новая версия. В канале'
            self.state.setText(title+' · '+self.tag)
            self.detail.setText('Проверьте модель и контрольную сумму на странице выпуска. Studio не записывает прошивку на плеер.')
        except ValueError as exc:
            self.state.setText(str(exc))

    def open_release(self):
        if self.tag and VERSION.fullmatch(self.tag):
            QDesktopServices.openUrl(QUrl(f'https://github.com/{REPO}/releases/tag/{self.tag}'))
