"""BSI Studio. One portable template, one live view and an explicit install."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from pathlib import Path
import os
import sys

from PIL import Image, ImageOps
from PyQt6.QtCore import Qt, QTimer, QSize, QLibraryInfo, QTranslator
from PyQt6.QtGui import QIcon, QShortcut, QKeySequence
from PyQt6.QtWidgets import (QApplication, QMainWindow, QMessageBox, QInputDialog, QFileDialog,
                             QSizePolicy, QDialog, QVBoxLayout)

from studio_device import detect_devices, verify_device
from studio_template import Template, Store, EXTENSION
from studio_theme import SECTIONS
from studio_media import load_media, unpack, save_media, SLOTS
from studio_scene import IMAGES, starter, scene, slot_for, interval, can_show_gif
from studio_ui import (STYLE, GREEN, MUTED, Canvas, label, icon, pixmap, row, line, panel,
                       button, choice, scroll)
from studio_panels import Panels, PRESETS, palette_values, MOTION, FIELDS
from media import COLOR_MOTION, RGB_FULL
from studio_layers import LayerEditor
from studio_art import music_page
from studio_diagnostics_ui import Diagnostics
from studio_gallery import Gallery
from studio_updates import Updates, detected, version
from studio_lyrics import Lyrics

PAGES = dict(templates='Шаблоны', home='Главная', player='Плеер', boot='Заставка',
             palette='Палитра', layers='Слои', type='Шрифты', controls='Экран и USB', music='Музыка')
SCREENS = {**SECTIONS, 'boot':'Заставка'}
LINKS = dict(home='idle', player='np', boot='boot', music='np')
TILES = dict(idle='Главная', np='Плеер', list='Медиатека', boot='Заставка')


class Studio(QMainWindow, Panels, LayerEditor):
    def __init__(self, detect=True, store=None):
        super().__init__()
        self.setWindowIcon(icon('logo', GREEN, 48))
        self.setStyleSheet(STYLE)
        self.setMinimumSize(1000, 546)
        available = self.screen().availableGeometry()
        self.resize(min(1270,available.width()-24),min(798,available.height()-50))
        self.store = store or Store()
        self.pool = ThreadPoolExecutor(max_workers=2, thread_name_prefix='Studio')
        self.device = None
        self.devices = []
        self.autoload = True
        self.job = self.scan = None
        self.template = starter()
        self.original = deepcopy(self.template)
        self.clean = self.original
        self.firmware = ''
        self.sample_art = None
        self.comparing = False
        self.saved = None
        self.dirty = False
        self.undo_stack, self.redo_stack = [], []
        self.page, self.section, self.index = 'home', 'idle', 0
        self.frame = 0
        self.playing = True
        self.with_art = True
        self.bounds = []
        self.font_size = 13
        with Image.open(IMAGES/'studio-play.png') as im:
            self.album = im.convert('RGB').crop((22,42,114,134))
        self.track_art = None
        self.build()
        self.clock = QTimer(self)
        self.clock.timeout.connect(self.tick)
        self.thumbnails = QTimer(self)
        self.thumbnails.setSingleShot(True)
        self.thumbnails.timeout.connect(self.draw_tiles)
        self.notice = QTimer(self)
        self.notice.setSingleShot(True)
        self.notice.timeout.connect(lambda: self.hint.setText(self.tip()))
        self.worker = QTimer(self)
        self.worker.timeout.connect(self.poll)
        self.worker.start(70)
        self.scanner = QTimer(self)
        self.scanner.timeout.connect(self.find_devices)
        self.navigate('home')
        self.draw_tiles()
        self.device_status()
        if detect:
            self.scanner.start(2300)
            self.find_devices()
        for keys, fn in [('Ctrl+S', self.save), ('Ctrl+Shift+S', self.save_as),
                         ('Ctrl+V', self.paste_media), ('Ctrl+Z', self.undo), ('Ctrl+Y', self.redo), ('Ctrl+O', self.import_template)]:
            shortcut = QShortcut(QKeySequence(keys), self.centralWidget())
            shortcut.activated.connect(fn)

    @property
    def profile(self):
        return self.template.profile

    def build(self):
        base, box = panel(True, gap=0)
        self.setCentralWidget(base)
        sidebar, side = panel(style='rail', padding=(0, 15, 0, 11), gap=8)
        sidebar.setFixedWidth(193)
        box.addWidget(sidebar)
        rail, nav = panel(padding=(10, 0, 9, 0), gap=2)
        logo = label('')
        logo.setPixmap(icon('logo',GREEN,29).pixmap(29,29))
        side.addWidget(row(14, logo, label('BSI Studio', 'name'), None, label('3.7', 'version'), 13, gap=4))
        self.navigation = scroll(rail)
        side.addWidget(self.navigation, 1)
        self.nav = {}
        for key,title in PAGES.items():
            caption = dict(templates='БИБЛИОТЕКА', home='ЭКРАНЫ', palette='ОФОРМЛЕНИЕ',
                           controls='ИНСТРУМЕНТЫ').get(key)
            if caption:
                nav.addSpacing(9)
                nav.addWidget(row(10,label(caption,'cap'),None,gap=1))
            b = button('  '+title, lambda k=key: self.navigate(k), key, 'nav')
            b.setCheckable(True)
            self.nav[key] = b
            nav.addWidget(b)
            if key == 'templates':
                nav.addWidget(button('  Галерея тем', self.gallery, 'gallery', 'nav'))
        nav.addWidget(button('  Текст песни', self.lyrics, 'lyrics', 'nav'))
        nav.addWidget(button('  Обновления', self.updates, 'refresh', 'nav'))
        self.diagnostic_button = button('  Диагностика', self.diagnostics, 'diagnostics', 'nav',
                                        'Проверить прошивку, экран, звук, карту и очередь по журналу')
        nav.addWidget(self.diagnostic_button)
        nav.addStretch()
        device, info = panel(style='box',padding=(11, 9, 11, 10),gap=5)
        device.setMinimumHeight(104)
        self.status = label('','green')
        self.capacity = label('', 'sub', True)
        info.addWidget(self.status)
        info.addWidget(self.capacity)
        self.connect_button = button('Подключение', self.device_dialog, 'device')
        info.addWidget(self.connect_button)
        side.addWidget(row(10, device, 11, gap=0))
        area, col = panel(gap=0)
        box.addWidget(area,1)
        header, actions = panel(True, 'header', gap=7, padding=(22,14,20,14))
        col.addWidget(header)
        namebox, namecol = panel(gap=0)
        self.name = label('', 'h')
        self.name.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.state = label('', 'sub')
        namecol.addWidget(self.name)
        namecol.addWidget(self.state)
        actions.addWidget(namebox,1)
        actions.addWidget(button('',self.rename,'edit','flat','Изменить название'))
        actions.addSpacing(12)
        self.back = button('',self.undo,'undo','flat','Отменить • Ctrl+Z')
        self.forward = button('',self.redo,'redo','flat','Повторить • Ctrl+Y')
        actions.addWidget(self.back)
        actions.addWidget(self.forward)
        actions.addWidget(button('Сохранить', self.save,'save',tip='Сохранить в библиотеку • Ctrl+S'))
        self.apply_button = button('Установить на плеер',self.install,'upload','primary')
        actions.addWidget(self.apply_button)
        content, middle = panel(True,gap=0)
        col.addWidget(content,1)
        preview, live = panel(gap=13,padding=(22,19,22,18))
        middle.addWidget(preview,1)
        self.screen_choice = choice(SCREENS,'idle',self.pick_screen)
        self.screen_choice.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.screen_choice.setMaximumWidth(158)
        self.orientation = choice({False:'320 × 170', True:'170 × 320'},False,self.orient)
        self.orientation.setAccessibleName('Ориентация экрана')
        self.orientation.setToolTip('Только предпросмотр. Для установки выберите ориентацию в разделе «Экран и USB».')
        self.orientation.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.orientation.setFixedWidth(116)
        self.screen_choice.setAccessibleName('Экран предпросмотра')
        self.art_choice = choice({True:'С обложкой',False:'Без обложки'},True,self.preview_art)
        self.art_choice.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        self.art_choice.setMaximumWidth(150)
        self.art_choice.setAccessibleName('Обложка в предпросмотре')
        self.run = button('',self.pause,'pause',tip='Пауза предпросмотра')
        live.addWidget(row(self.screen_choice,self.orientation,None,self.art_choice,self.run,gap=6))
        self.canvas = Canvas()
        self.canvas.pointer.connect(self.pointer)
        self.canvas.nudge.connect(self.nudge)
        self.canvas.dropped.connect(self.drop_media)
        live.addWidget(self.canvas,1)
        self.frame_text = label('','value')
        self.compare = button('До правок',lambda:None,'layers','flat','Удерживайте, чтобы сравнить с открытым шаблоном')
        self.compare.pressed.connect(lambda:self.compare_view(True))
        self.compare.released.connect(lambda:self.compare_view(False))
        native = button('1:1',self.native_view,style='seg',tip='Показать экран без увеличения')
        native.setCheckable(True)
        live.addWidget(row(self.compare,native,button('',self.capture,'download','flat','Сохранить экран в PNG'),
                           None,self.frame_text,gap=5))
        self.filmstrip, gallery = panel(gap=12)
        gallery.addWidget(line())
        gallery.addWidget(label('ЭКРАНЫ ШАБЛОНА','cap'))
        strip, tiles = panel(True,gap=10)
        self.tiles = {}
        for key,title in TILES.items():
            t, item = panel(gap=5)
            b = button('',lambda k=key:self.pick_screen(k),style='tile',tip=title)
            b.setCheckable(True)
            b.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            b.setFixedHeight(79)
            caption = label(title,'sub')
            caption.setAlignment(Qt.AlignmentFlag.AlignCenter)
            item.addWidget(b)
            item.addWidget(caption)
            tiles.addWidget(t,1)
            self.tiles[key] = b
        gallery.addWidget(strip)
        live.addWidget(self.filmstrip)
        self.hint = label('','sub',True)
        self.hint.setMinimumHeight(36)
        live.addWidget(self.hint)
        tools, right = panel(style='tools',gap=0)
        tools.setFixedWidth(363)
        middle.addWidget(tools)
        self.heading = label('','title')
        right.addWidget(row(16,self.heading,None))
        self.heading.setFixedHeight(65)
        self.inspector = scroll(panel()[0])
        right.addWidget(self.inspector,1)

    def sync(self):
        self.setWindowTitle(f'{"• " if self.dirty else ""}{self.template.name} — BSI Studio 3.7')
        self.name.setText(self.template.name)
        self.name.setToolTip(self.template.name)
        self.state.setText('Не сохранено' if self.dirty else 'В библиотеке' if self.saved else 'Шаблон')
        self.state.setStyleSheet('color:#ffd492' if self.dirty else '')
        self.back.setEnabled(bool(self.undo_stack))
        self.forward.setEnabled(bool(self.redo_stack))
        self.draw()
        self.thumbnails.start(100)
        if self.page == 'palette':
            self.update_swatches()

    def changed(self):
        t, ref = self.template, self.clean
        return (ref is None or t.name != ref.name or t.media != ref.media or t.originals != ref.originals
                or t.profile.content() != ref.profile.content())

    def change(self, fn, refresh=False):
        before = deepcopy(self.template)
        try:
            fn()
        except Exception as exc:
            self.template = before
            self.rebuild()
            self.error(exc)
            return
        if (self.template.name == before.name and self.template.media == before.media and
                self.template.originals == before.originals and
                self.profile.content() == before.profile.content()):
            if refresh:
                self.rebuild()
            return
        self.autoload = False
        self.undo_stack.append(before)
        del self.undo_stack[:-35]
        # Template copies share immutable bytes. Bound older undo history when
        # several different high-resolution files are imported in one session.
        seen, total = set(), 0
        for n,entry in enumerate(reversed(self.undo_stack)):
            for blob in (*entry.media.values(), *(v.data for v in entry.originals.values())):
                if id(blob) not in seen:
                    total += len(blob)
                    seen.add(id(blob))
            if n and total > 192*1024*1024:
                del self.undo_stack[:-n]
                break
        self.redo_stack.clear()
        self.dirty = self.changed()
        if refresh:
            self.rebuild()
        self.sync()

    def history(self, source, dest):
        if source:
            dest.append(self.template)
            self.template = source.pop()
            self.template.profile.portrait = bool(self.orientation.currentIndex())
            self._drag = None
            self.dirty = self.changed()
            self.rebuild()
            self.sync()

    def undo(self):
        self.history(self.undo_stack,self.redo_stack)

    def redo(self):
        self.history(self.redo_stack,self.undo_stack)

    def tip(self):
        if self.page == 'palette':
            return 'Сравните «С обложкой» и «Без обложки». Пример не попадёт в музыкальные файлы.'
        if self.page == 'controls':
            return 'Размер над экраном меняет только предпросмотр. На плеер попадут настройки справа.'
        if self.page == 'music':
            return 'Перетащите аудиофайлы или папку на экран. Для замены обложки перетащите фото.'
        if self.page == 'layers':
            return 'Выберите слой на экране. Стрелки сдвигают его на 1 пиксель, Shift со стрелкой — на 10.'
        if self.page in ('home','player','boot'):
            return 'Перетащите фото или GIF сюда либо нажмите Ctrl+V.'
        if self.section in ('idle','np','boot'):
            return 'Перетащите сюда фото или GIF, чтобы добавить в шаблон.'
        return 'Откройте «Слои», чтобы изменить расположение элементов.'

    def note(self, text):
        self.hint.setText(text)
        self.notice.start(5000)

    def navigate(self, page):
        self.page = page
        if page in LINKS:
            self.select_screen(LINKS[page])
        elif page == 'layers' and self.section not in self.profile.layout.screens:
            self.select_screen(next(iter(self.profile.layout.screens)))
        else:
            self.select_screen(self.section)

    def orient(self, portrait):
        # The viewport belongs to the editor, not the undo history.
        self._drag = None
        self.viewport_orientation(portrait)
        self.select_screen(self.section)
        self.note('Поворот предпросмотра. Ориентацию плеера можно задать в разделе «Экран и USB».')

    def viewport_orientation(self, portrait):
        self.orientation.setCurrentIndex(int(portrait))
        self.profile.portrait = self.original.profile.portrait = portrait
        self.filmstrip.setVisible(self.height() >= (760 if portrait else 640))

    def pick_screen(self, key):
        if self.page in ('home','player','boot') or key == 'boot' and self.page == 'layers':
            self.page = {'idle':'home','np':'player','boot':'boot'}.get(key,'layers')
        self.select_screen(key)

    def select_screen(self, key):
        if self.page == 'layers' and key not in self.profile.layout.screens:
            self.note('Этот экран отсутствует в текущем макете.')
            key = next(iter(self.profile.layout.screens))
        self.section, self.index, self.frame = key, 0, 0
        self.screen_choice.setCurrentIndex(list(SCREENS).index(key))
        self.art_choice.setVisible(key in ('np','idle') or self.page == 'palette')
        self.keep_nav_visible()
        for k,b in self.nav.items():
            b.setChecked(k == self.page)
            b.setIcon(icon(k, GREEN if k == self.page else MUTED))
        for k,b in self.tiles.items():
            b.setChecked(k == key)
        self.hint.setText(self.tip())
        self.rebuild(reset=True)
        self.sync()

    def rebuild(self, reset=False):
        self.heading.setText(PAGES[self.page])
        bar = self.inspector.verticalScrollBar()
        offset = 0 if reset else bar.value()
        page, box = panel(padding=(21,2,21,24),gap=12)
        if self.page == 'music':
            box.addWidget(music_page(self))
        else:
            getattr(self, self.page+'_page')(box)
        box.addStretch()
        old = self.inspector.takeWidget()
        old.deleteLater()
        self.inspector.setWidget(page)
        if self.page == 'palette':
            self.update_swatches()
        bar.setValue(offset)

    def music_preview(self, image):
        self.track_art = image
        self.preview_art(image is not None)

    def preview_art(self, active):
        self.with_art = active
        self.art_choice.setCurrentIndex(0 if active else 1)
        self.frame = 0
        self.sync()

    def choose_sample(self):
        name, _ = QFileDialog.getOpenFileName(self, 'Пример обложки для предпросмотра', '',
                                              'Изображения (*.jpg *.jpeg *.png *.webp *.bmp)')
        if not name:
            return
        try:
            with Image.open(name) as source:
                image = ImageOps.exif_transpose(source).convert('RGB')
                self.sample_art = ImageOps.fit(image, (112, 112), Image.Resampling.LANCZOS)
        except (OSError, ValueError, Image.DecompressionBombError) as exc:
            self.error(exc)
            return
        self.preview_art(True)
        self.rebuild()
        self.note('Пример используется только в предпросмотре. Треки и шаблон не изменены.')

    def clear_sample(self):
        self.sample_art = None
        self.preview_art(True)
        self.rebuild()

    def art(self, profile=None):
        if self.sample_art is not None and self.page != 'music':
            return self.sample_art if self.with_art else None
        if self.track_art is not None and (profile or self.profile).settings.get('embedded_art') == 'off':
            return None
        return (self.track_art or self.album) if self.with_art else None

    def compare_view(self, active):
        self.comparing = active
        self.compare.setText('Оригинал' if active else 'До правок')
        self.draw()

    def native_view(self):
        self.canvas.native = not self.canvas.native
        self.canvas.update()

    def capture(self):
        im,_ = scene(self.template,self.section,self.art(),self.display_index)
        name,_ = QFileDialog.getSaveFileName(self,'Сохранить предпросмотр',self.section+'.png','PNG (*.png)')
        if name:
            try:
                im.resize(self.profile.size,Image.Resampling.NEAREST).save(name,format='PNG')
                self.note('Снимок экрана сохранён · '+Path(name).name)
            except OSError as exc:
                self.error(exc)

    def pause(self):
        self.playing = not self.playing
        self.run.setIcon(icon('pause' if self.playing else 'play'))
        self.run.setToolTip('Пауза предпросмотра' if self.playing else 'Продолжить предпросмотр')
        self.draw()

    def tick(self):
        if self.isMinimized() or not self.isVisible():
            return
        self.frame += 1
        self.draw()

    def draw(self):
        template = self.original if self.comparing else self.template
        art = self.art(template.profile)
        slot = slot_for(template.profile,self.section,art is not None)
        data = template.media.get(slot)
        count = data[5] if data and slot in SLOTS else 1
        period = interval(template.profile,slot) if count > 1 else 0
        self.run.setEnabled(bool(period))
        if self.playing and period:
            if not self.clock.isActive() or period != self.clock.interval():
                self.clock.start(period)
        else:
            self.clock.stop()
        self.display_index = index = (self.frame % count) if period else 0
        name = ('Анимация' if count>1 else 'Фото') if data else ''
        if slot and not data:
            name = 'Медиа плеера'
        elif not slot and self.section == 'np':
            name = 'Обложка трека' if art is not None else 'Нет обложки'
        if count > 1:
            name += f'   {index+1} / {count}'
        self.frame_text.setText(name)
        selected = self.active if self.page == 'layers' and not self.comparing else None
        im,self.bounds = scene(template,self.section,art,index,selected)
        self.canvas.panel_size = template.profile.size
        self.canvas.screen = pixmap(im)
        self.canvas.update()

    def draw_tiles(self):
        for key,b in self.tiles.items():
            im,_ = scene(self.template,key,self.art())
            size = max(68,min(120,b.width()-13))
            im.thumbnail((size, 64), Image.Resampling.LANCZOS)
            b.setIcon(QIcon(pixmap(im)))
            b.setIconSize(QSize(*im.size))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, 'thumbnails'):
            self.filmstrip.setVisible(event.size().height() >= (760 if self.profile.portrait else 640))
            self.thumbnails.start(100)
            QTimer.singleShot(0, self.keep_nav_visible)

    def keep_nav_visible(self):
        self.navigation.ensureWidgetVisible(self.nav[self.page], 0, 6)

    def confirm(self, title, body, details=None):
        dlg = QMessageBox(self)
        dlg.setWindowTitle('BSI Studio')
        dlg.setTextFormat(Qt.TextFormat.PlainText)
        dlg.setText(title)
        dlg.setInformativeText(body)
        if details:
            dlg.setDetailedText(details)
        yes = dlg.addButton('Установить' if details else 'Продолжить', QMessageBox.ButtonRole.AcceptRole)
        no = dlg.addButton('Отмена', QMessageBox.ButtonRole.RejectRole)
        dlg.setDefaultButton(no)
        dlg.exec()
        return dlg.clickedButton() is yes

    def error(self, exc):
        QMessageBox.warning(self, 'BSI Studio', str(exc) or 'Не удалось выполнить операцию.')

    def can_replace(self):
        return not self.dirty or self.confirm('Открыть другой шаблон?', 'Несохранённые изменения будут потеряны.')

    def load(self, template, saved=None):
        self.autoload = False
        preference = template.profile.settings.get('portrait')
        template.profile.portrait = self.profile.portrait if preference is None else preference == 'on'
        self._drag = None
        self.sample_art = None
        self.template, self.saved, self.dirty = template, saved, False
        self.original = deepcopy(template)
        self.clean = self.original
        self.viewport_orientation(template.profile.portrait)
        self.undo_stack.clear()
        self.redo_stack.clear()
        self.navigate('home')
        self.note('Шаблон открыт · '+template.name)

    def open_template(self, name=None):
        if self.can_replace():
            self.work('Открываю шаблон…',lambda: self.store.load(name) if name else starter(),
                      lambda result: self.load(result, name))

    def new_template(self, style):
        if self.can_replace():
            self.load(self.preset(style))

    @staticmethod
    def preset(style):
        t = starter()
        if style != 'Лунная ночь':
            t.name = style
            t.profile.colors.update(palette_values(PRESETS[style]))
            t.profile.settings.update(clock='24')
            t.profile.style.flags |= 16 if style == 'Хвоя' else 32
            for layout in (t.profile.landscape, t.profile.vertical):
                for item in layout.screens['np']:
                    if item.kind == 'cover':
                        item.attrs.pop('tint',None)
        return t

    def input_name(self, copy=False):
        name,ok = QInputDialog.getText(self,'BSI Studio','Название шаблона',
                                       text=self.template.name+(' — копия' if copy else ''))
        return name.strip() if ok else ''

    def rename(self):
        name = self.input_name()
        if name and name != self.template.name:
            self.change(lambda: setattr(self.template,'name',name))

    def save_as(self):
        name = self.input_name(True)
        if name:
            self.save(name)

    def save(self, name=None):
        name = name or self.template.name
        if name != self.saved and name.casefold() in {n.casefold() for n in self.store.names()}:
            if not self.confirm('Заменить шаблон в библиотеке?',name):
                return
        t = deepcopy(self.template)
        t.name = name
        def done(path):
            self.template.name = self.saved = name
            self.clean = deepcopy(self.template)
            self.dirty = self.autoload = False
            self.sync()
            if self.page == 'templates':
                self.rebuild()
            self.note(('Сохранено с оригиналами на ПК · ' if t.originals else 'Сохранено в библиотеке · ')+name)
        self.work('Сохраняю шаблон…',lambda: self.store.save(t),done)

    def delete(self, name):
        if self.confirm('Удалить из библиотеки?', name):
            try:
                self.store.delete(name)
                if self.saved == name:
                    self.saved = None
                    self.clean = None
                    self.dirty = True
                self.sync()
                self.rebuild()
            except OSError as exc:
                self.error(exc)

    def import_template(self):
        file,_ = QFileDialog.getOpenFileName(self,'Открыть шаблон','','BSI Studio (*'+EXTENSION+')')
        if file and self.can_replace():
            self.work('Загружаю шаблон…',lambda: Template.load(file),self.load)

    def export_template(self):
        file,_ = QFileDialog.getSaveFileName(self,'Экспорт шаблона',self.template.name+EXTENSION,
                                             'BSI Studio (*'+EXTENSION+')')
        if file:
            self.work('Упаковываю шаблон…',lambda: self.template.save(file),
                      lambda _:self.note('Готово · '+Path(file).name))

    def templates_page(self, box):
        add = box.addWidget
        add(label('Новый шаблон','h'))
        styles = choice({'Лунная ночь': 'Лунная ночь', **{name:name for name in PRESETS}},
                        'Лунная ночь', lambda _: None)
        add(row(styles,button('Создать',lambda:self.new_template(styles.currentData()),'plus')))
        add(row(button('Сохранить копию',self.save_as,'copy'),button('С плеера',self.read_player,'device')))
        add(row(button('Импорт',self.import_template,'download'),button('Экспорт',self.export_template,'upload')))
        add(label('Файл .bsitpl хранит весь шаблон вместе с изображениями и шрифтами.', 'sub',True))
        add(line())
        add(label('Мои шаблоны','h'))
        names = self.store.names()
        if not names:
            add(label('Нажмите «Сохранить», чтобы добавить первый шаблон в библиотеку.','sub',True))
        for name in names:
            b = button(name, lambda n=name:self.open_template(n),'templates')
            b.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            b.setToolTip(name)
            add(row(b,button('',lambda n=name:self.delete(n),'trash','flat','Удалить шаблон')))
        add(line())
        restore = button('Восстановить на плеере',self.restore,'undo')
        restore.setEnabled(bool(self.device and self.store.has_backup(self.device)))
        add(restore)
        add(label('Studio сохраняет предыдущие настройки на этом ПК перед каждой установкой.','sub', True))

    def work(self, message, fn, done, auto=False):
        if self.job:
            return
        self.job = self.pool.submit(fn), done, auto
        self.notice.stop()
        self.hint.setText(message)
        self.centralWidget().setEnabled(False)

    def poll(self):
        if self.job:
            future, done, auto = self.job
            if future.done():
                self.job = None
                self.centralWidget().setEnabled(True)
                self.hint.setText(self.tip())
                try:
                    done(future.result())
                except Exception as exc:
                    if auto:
                        self.note('Оформление не считано · '+str(exc))
                    else:
                        self.error(exc)
            return
        if self.scan and self.scan.done() and not QApplication.activeModalWidget():
            future,self.scan = self.scan,None
            try:
                self.set_devices(future.result())
            except Exception as exc:
                self.note('Не удалось проверить подключение · '+str(exc))

    def find_devices(self):
        if not self.scan and not self.job:
            self.scan = self.pool.submit(detect_devices)

    def set_devices(self, devices, selected=None):
        old = self.device
        self.devices = devices
        keep = next((d for d in devices if old and d.identity == old.identity),None)
        self.device = selected or keep or (devices[0] if len(devices)==1 else None)
        if not old or not self.device or old.identity != self.device.identity:
            self.firmware = ''
        self.device_status()
        if old and self.device and old.identity == self.device.identity:
            return
        if self.page == 'templates':
            self.rebuild()
        if hasattr(self, '_music'):
            self._music.changed.emit()
        if self.device:
            if self.autoload and not self.dirty:
                self.read_player(True)
            else:
                self.note('Плеер подключён. Текущий шаблон остался открыт.')
        elif old:
            self.note('Плеер отключён. Можно продолжать редактирование.')

    def device_status(self):
        d = self.device
        self.status.setText(f'●  Echo Mini   {d.root.drive}' if d else 'Выберите плеер' if self.devices else '○  Автономно')
        self.status.setStyleSheet('color:'+ (GREEN if d else MUTED))
        self.capacity.setText(((f'BSI {self.firmware}\n' if self.firmware else '') +
                               f'Свободно {d.free//1048576} МБ') if d
                              else f'Найдено устройств · {len(self.devices)}' if self.devices
                              else 'Ожидание USB-диска')
        self.capacity.setToolTip(f'Внутренняя память · {d.size//1048576} МБ' if d else '')
        self.connect_button.setText('Устройство' if d else 'Подключение')
        self.apply_button.setEnabled(d is not None)
        self.apply_button.setToolTip('Установить оформление' if d else 'Подключите плеер в режиме USB disk')

    def gallery(self):
        dlg = Gallery(self)
        dlg.exec()
        dlg.deleteLater()
        if self.page == 'templates':
            self.rebuild()

    def lyrics(self):
        music = getattr(self, '_music', None)
        dlg = Lyrics(self, music.track if music else None)
        dlg.exec()
        dlg.deleteLater()

    def updates(self):
        dlg = Updates(self)
        dlg.exec()
        dlg.deleteLater()

    def diagnostics(self):
        dlg = Diagnostics(self)
        if self.device:
            dlg.read_player()
        dlg.exec()
        dlg.deleteLater()

    def device_dialog(self):
        dlg = QDialog(self)
        dlg.setWindowTitle('Подключение плеера')
        dlg.setFixedWidth(422)
        box = QVBoxLayout(dlg)
        box.setContentsMargins(22,22,22,22)
        box.setSpacing(14)
        add = box.addWidget
        add(label('Echo Mini','title'))
        if not self.devices:
            add(label('Подключите плеер кабелем с передачей данных. В меню USB выберите «USB disk». '
                      'Studio распознаёт внутренний диск BSI автоматически.','',True))
        for d in self.devices:
            def select(device=d):
                dlg.accept()
                self.set_devices(self.devices,device)
            add(button(f'{d.model}   ·   {d.root.drive}   ·   {d.size//1048576} МБ',select,'device'))
        if self.device:
            add(label('Внутренняя память · '+self.device.label,'sub'))
            add(button('Считать текущий шаблон',lambda:(dlg.accept(),self.read_player()),'download'))
            if self.store.has_backup(self.device):
                add(button('Восстановить предыдущий',lambda:(dlg.accept(),self.restore()),'undo'))
        add(button('Обновить',lambda:(dlg.accept(),self.find_devices()),'refresh'))
        dlg.exec()
        dlg.deleteLater()

    def read_player(self, auto=False):
        if not self.device:
            self.device_dialog()
            return
        if not auto and not self.can_replace():
            return
        d = self.device
        self.autoload = False
        def read():
            t = Template.from_player(verify_device(d).mount)
            try:
                fw = detected(d)
            except OSError:
                fw = ''
            verify_device(d)
            return t, fw
        def ready(result):
            template, self.firmware = result
            self.device_status()
            self.load(template)
        self.work('Считываю оформление плеера…',read,ready,auto)

    def install(self):
        d = self.device
        if not d:
            return
        flags = self.profile.style.flags
        t = deepcopy(self.template)
        preference = t.profile.settings.get('portrait')
        if preference is not None:
            t.profile.portrait = preference == 'on'
        if flags & 16 and (not can_show_gif(t.profile) or 'character' not in t.media):
            self.error('Выберите фото или GIF в разделе «Плеер» и включите видимую обложку 92 × 92.')
            return
        if flags & 8 and 'photo' not in self.template.media:
            self.error('Выберите фото или GIF для главного экрана.')
            return
        # Never overwrite the inactive background on the device. Both variants
        # stay in the local template, so the user can switch back without a file.
        t.originals.clear()
        t.media.pop('home' if flags & 8 else 'photo',None)
        motion = [k for k in SLOTS if k in t.media and t.media[k][6] in COLOR_MOTION]
        conversion = []

        def prepare():
            if motion:
                try:
                    current = detected(d)
                    installed = version(current) if current else ()
                except (OSError, ValueError):
                    installed = ()
                color = installed >= version('1.8.0-dev')
                if installed < version('1.8.1-dev'):
                    from studio_media import compatible_animation
                    for slot in motion:
                        if not color or t.media[slot][6] == RGB_FULL:
                            t.media[slot] = compatible_animation(slot,t.media[slot],color=color)
                            conversion.append(slot)
            return self.store.preview(t,d,verify_device)

        def review(plan):
            old, new = plan
            if not new:
                self.finished(0)
                return
            created = sum(data is None for data in old.values())
            size = sum(map(len, new.values()))
            text = [f'«{t.name}»  →  {d.model} ({d.root.drive})',
                    f'Новых файлов — {created}, замен — {len(new)-created}. Запись — {size/1024:.1f} КБ.', '',
                    'Главная — ' + ('фото' if flags & 8 else 'анимация' if 'home' in t.media and t.media['home'][5]>1 else 'фон плеера'),
                    'Плеер — ' + MOTION[flags & 48]]
            for key in ('portrait', 'palette'):
                title, options = FIELDS[key]
                text.append(title + ' — ' + options.get(t.profile.settings.get(key), 'как на плеере'))
            if 'portrait' in t.profile.settings:
                text.append('Поворот из шаблона поддерживается с Gothic 1.7.')
            if any(t.media[k][6] == RGB_FULL for k in motion):
                text.append('Полное разрешение анимации — 320 × 170.')
            if conversion:
                if t.media[conversion[0]][6] in COLOR_MOTION:
                    text.append('Для 320 × 170 нужна Gothic 1.8.1-dev или новее. На плеер будут записаны '
                                'цветные копии 160 × 85. В шаблоне останется полное разрешение.')
                else:
                    text.append('Версия ниже Gothic 1.8 или неизвестна. Анимации будут установлены '
                                'в оттенках серого. Цвет и разрешение сохранятся в шаблоне.')
            text.extend(['', 'Studio сохранит резервную копию на ПК. Музыка и прошивка останутся без изменений.'])
            details = '\n'.join(f'{"Добавить" if old[k] is None else "Заменить"}   {k}   ·   {len(new[k]):,} Б'
                                for k in sorted(new))
            if self.confirm('Установить шаблон?', '\n'.join(text), details):
                self.autoload = False
                self.work('Устанавливаю шаблон. Не отключайте плеер…',
                          lambda: self.store.install(t, d, verify_device, approved=plan), self.finished)

        self.work('Сравниваю файлы с плеером…', prepare, review)

    def restore(self):
        d = self.device
        if d and self.confirm('Восстановить оформление?',f'На {d.root.drive} вернётся предыдущая версия. '
                              'Открытый шаблон останется в редакторе.'):
            self.work('Восстанавливаю оформление. Не отключайте плеер…',
                      lambda:self.store.restore(d,verify_device), self.finished)

    def finished(self, count):
        if self.scanner.isActive():
            self.find_devices()
        if self.page == 'templates':
            self.rebuild()
        QMessageBox.information(self,'BSI Studio',
            f'Изменено файлов · {count}.\nБезопасно извлеките накопитель и перезапустите плеер.'
            if count else 'Оформление уже совпадает. Запись не требовалась.')

    def closeEvent(self, event):
        music = getattr(self, '_music', None)
        if music and (music.busy or not music.can_discard()):
            if music.busy:
                self.note('Дождитесь завершения операции с треками или остановите её.')
            event.ignore()
            return
        if self.job or (self.dirty and not self.confirm('Закрыть Studio?', 'Несохранённые изменения будут потеряны.')):
            event.ignore()
            return
        self.scanner.stop()
        self.worker.stop()
        self.pool.shutdown(wait=False,cancel_futures=True)
        event.accept()


def self_test(win):
    from io import BytesIO
    from studio_crop import Crop
    from studio_template import encode_bsm
    from studio_scene import frames
    from studio_tracks import cache_item, jpeg
    from studio_diagnostics import parse_log
    from studio_font import validate_font, heading_font
    for page in PAGES:
        win.navigate(page)
        QApplication.processEvents()
    buf = BytesIO()
    Image.new('RGB',(16,16),'red').save(buf,format='GIF',save_all=True,duration=200,
            append_images=[Image.new('RGB',(16,16),'blue')])
    buf.seek(0)
    crop = Crop(win,buf,'home')
    crop.future.result(timeout=10)
    crop.ready()
    crop.stop()
    crop.seek.setValue(2)
    packed = encode_bsm('home',*load_media(BytesIO(crop.animation),'home',**crop.options()))
    if packed[6]!=RGB_FULL or frames('home',packed)[1].tobytes()!=crop.display_pixels().tobytes():
        raise RuntimeError('Animation preview mismatch')
    crop.reject()
    crop.deleteLater()
    win.navigate('layers')
    for portrait in (True, False):
        win.orient(portrait)
        for section in SECTIONS:
            win.select_screen(section)
            QApplication.processEvents()
            if win.canvas.screen.size() != QSize(*win.profile.size) * 2:
                raise RuntimeError('Preview size mismatch')
    validate_font(heading_font(Path(os.environ['WINDIR'])/'Fonts/segoeui.ttf',13),'GOTHIC.BIN')
    art = jpeg(IMAGES/'studio-play.png')
    if len(cache_item(art)[1]) != 6300 or len(cache_item(art,hd=True)[1]) != 31744:
        raise RuntimeError('Invalid thumbnail')
    for dialog in (Gallery, Lyrics, Updates):
        sub = dialog(win)
        if isinstance(sub, Gallery):
            sub.collection.setCurrentIndex(1)
            sub.reload()
            sub.thumbnail()
            if sub.tiles.count() != 5 or sub.tiles.item(0).icon().isNull():
                raise RuntimeError('Built-in gallery unavailable')
        sub.close()
        sub.deleteLater()
    dlg = Diagnostics(win)
    dlg.loaded(Path('ECHOLOG.TXT'), parse_log(b'1.000 sd: card in: 193M HC 4b FAT32, serial deadbeef\n'
                                              b'1.200 sd: write -33, lost 1, try RO\n'
                                              b'1.210 ui: toast Lists on Internal: SD read-only\n'))
    if dlg.current.state != 'ro' or 'deadbeef' in dlg.current.report() or dlg.timeline.topLevelItemCount() != 3:
        raise RuntimeError('Invalid SD diagnostic report')
    dlg.close()
    win.close()


if __name__ == '__main__':
    check = '--self-test' in sys.argv
    if check:
        os.environ['QT_QPA_PLATFORM'] = 'offscreen'
    app = QApplication(sys.argv)
    app.setStyle('Fusion')
    app.setApplicationName('BSI Studio')
    localize = QTranslator(app)
    if localize.load('qtbase_ru', QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
        app.installTranslator(localize)
    win = Studio(detect=not check)
    if check:
        self_test(win)
    else:
        win.show()
        sys.exit(app.exec())
