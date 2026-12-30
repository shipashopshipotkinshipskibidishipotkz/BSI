"""Native-resolution photo and animation editor shared by Studio and the music inspector."""
from io import BytesIO
from pathlib import Path
from threading import Event

from PIL import Image
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QImage
from PyQt6.QtWidgets import QDialog, QLabel, QVBoxLayout, QSizePolicy

from media import SLOTS, STILL_SIZES, RGB_STILL, motion_mode, motion_size, timed_frames
from studio_template import Original, SOURCE_LIMIT
from studio_image import PANEL, compose, geometry, pack_rgb565, source_pixels
from studio_media import unpack
from studio_ui import label, button, row, line, panel, slider, choice, Toggle, pixmap, icon

LABELS = {'home':'Фон главной', 'photo':'Фон главной', 'splash':'Заставка',
          'cover':'Обложка трека', 'character':'Изображение плеера'}
FIT = {'crop':'Заполнить', 'fit':'Вписать целиком', 'blur':'Размытые поля'}


def timeline(data, slot, cancelled):
    """Index the same sampled frames as the writer, off the UI thread."""
    with Image.open(BytesIO(data)) as src:
        indices = []
        for frame,count in timed_frames(src,slot):
            if cancelled.is_set():
                break
            indices.extend([frame.tell()]*count)
        return indices


class _Preview(QLabel):
    def wheelEvent(self, event):
        zoom = self.editor.controls['zoom']
        zoom.setValue(zoom.value() + round(event.angleDelta().y()/12))
        event.accept()

    def mouseDoubleClickEvent(self, event):
        for key in ('x','y','zoom'):
            self.editor.controls[key].setValue(self.editor.initial[key])

    def __init__(self, editor):
        super().__init__()
        self.editor = editor
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.offset = None

    def mousePressEvent(self, e):
        self.offset = e.position(), self.editor.values.copy()
        self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseReleaseEvent(self, e):
        self.offset = None
        self.setCursor(Qt.CursorShape.OpenHandCursor)

    def mouseMoveEvent(self, e):
        if self.offset is None:
            return
        start, values = self.offset
        diff = e.position()-start
        src = self.editor.original.size
        if self.editor.rotation % 180:
            src = src[::-1]
        size = self.pixmap().size()
        target = size.width(), size.height()
        if self.editor.overlay:
            if self.editor.slot == 'character':
                scale = size.width()/self.editor.parent().profile.size[0]
                target = (round(92*scale),)*2
            elif self.editor.parent().profile.portrait:
                target = size.height(), size.width()
        dims = geometry(src,target,self.editor.fit,values['zoom'])
        for key, drag, extent, layer in zip(('x','y'), (diff.x(),diff.y()),target,dims):
            if layer != extent:
                self.editor.controls[key].setValue(round(values[key]+100*drag/(extent-layer)))


class Crop(QDialog):
    """Adjust high-resolution originals. The preview uses the same packers as export."""
    def __init__(self, parent, path, slot):
        super().__init__(parent)
        self.setWindowTitle(LABELS[slot])
        self.compact = self.screen().availableGeometry().height() < 735
        self.resize(918,540 if self.compact else 584)
        self.saved = path.settings if isinstance(path,Original) else None
        self.raw_source = None
        if isinstance(path,Original):
            path = BytesIO(path.data)
        if isinstance(path,str):
            path = Path(path)
        if isinstance(path,(Path,BytesIO)) and slot != 'cover':
            if isinstance(path,Path):
                with path.open('rb') as f:
                    self.raw_source = f.read(SOURCE_LIMIT+1)
            else:
                self.raw_source = path.getvalue()
            if len(self.raw_source)>SOURCE_LIMIT:
                raise ValueError('Выберите исходный файл до 64 МБ.')
            path = BytesIO(self.raw_source)
        self.existing = isinstance(path,(Image.Image,tuple))
        self.animated = isinstance(path,tuple)
        self.reader = None
        self.indices = [0]
        self.animation = None
        if self.animated:
            self.animation = path
            self.indices = list(range(len(path)))
            self.original = path[0]
        elif isinstance(path,QImage):
            if path.width()*path.height()>32_000_000:
                raise ValueError('Выберите изображение до 32 мегапикселей.')
            rgba = path.convertToFormat(QImage.Format.Format_RGBA8888)
            raw = rgba.constBits().asstring(rgba.sizeInBytes())
            self.original = Image.frombytes('RGBA',(rgba.width(),rgba.height()),raw)
            if slot != 'cover':
                stream = BytesIO()
                self.original.save(stream,'PNG')
                self.raw_source = stream.getvalue()
                if len(self.raw_source)>SOURCE_LIMIT:
                    raise ValueError('Размер картинки из буфера превышает 64 МБ.')
        elif isinstance(path, Image.Image):
            self.original = source_pixels(path).copy()
        else:
            with Image.open(path) as src:
                self.original = source_pixels(src).copy()
                self.animated = bool(getattr(src,'is_animated',False)) and slot != 'cover'
            if self.animated:
                self.animation = self.raw_source
                self.reader = Image.open(BytesIO(self.animation))
        self.home = slot in ('home','photo')
        self.target = 'home' if self.home else slot
        self.slot = 'photo' if self.home and not self.animated else self.target
        self.rgb_still = self.slot in STILL_SIZES and not self.animated
        self.motion = self.animated
        self.rotation = 0
        self.fit = False
        self.values = {}
        self.controls = {}
        self.rows = {}
        self.dithering = False
        self.native_view = False
        self.order = self.saved['order'] if self.saved else []
        self.mirror = self.saved['mirror'] if self.saved else False
        self.default_economy = self.existing and self.original.size == (160,85)
        self.economy = self.saved['economy'] if self.saved else self.default_economy
        self.overlay = self.home or slot == 'splash'
        self.large = True
        self.refresh_timer = QTimer(self)
        self.refresh_timer.setSingleShot(True)
        self.refresh_timer.timeout.connect(self.refresh)
        box = QVBoxLayout(self)
        margin = 12 if self.compact else 20
        box.setContentsMargins(23,margin,23,margin)
        box.setSpacing(9 if self.compact else 15)
        origin = 'В шаблоне' if self.existing else 'Оригинал'
        source_size = f'{origin}  ·  {self.original.width} × {self.original.height}'
        box.addWidget(row(label(LABELS[slot],'title'),None,label(source_size,'sub')))
        body, columns = panel(True,gap=24)
        box.addWidget(body,1)
        left, gallery = panel(gap=7 if self.compact else 11)
        left.setFixedWidth(456)
        columns.addWidget(left)
        self.info = label('','green')
        if self.animated and self.target in ('home','splash'):
            self.quality = choice({False:'Максимум · 320 × 170',True:'Экономия · 160 × 85'},
                                  self.economy,self.set_quality)
            self.quality.setAccessibleName('Качество анимации')
            self.quality.setSizePolicy(QSizePolicy.Policy.Fixed,QSizePolicy.Policy.Fixed)
            self.quality.setFixedWidth(212)
            gallery.addWidget(row(self.info,None,self.quality))
        else:
            self.quality = None
            gallery.addWidget(self.info)
        card, stage = panel(style='box',padding=13)
        self.preview = _Preview(self)
        stage.addWidget(self.preview)
        gallery.addWidget(card,1)
        self.playback = QTimer(self)
        self.playback.timeout.connect(self.advance)
        if self.animated:
            from studio_scene import interval
            self.period = interval(parent.profile, self.target) or SLOTS[self.target][3]
            self.play = button('', self.toggle_play, 'play', tip='Воспроизвести или приостановить')
            self.seek = slider(1,1,1,self.show_frame)
            self.seek.setAccessibleName('Кадр анимации')
            self.seek.sliderPressed.connect(self.stop)
            self.counter = label('…','value')
            self.counter.setMinimumWidth(60)
            self.as_photo = button('Взять кадр',self.freeze,'image',tip='Сохранить текущий кадр как фото')
            self.as_photo.setCheckable(True)
            self.track = row(self.play,self.seek,self.counter,self.as_photo)
            self.track.setEnabled(False)
            gallery.addWidget(self.track)
            if self.reader:
                self.cancelled = Event()
                self.future = parent.pool.submit(timeline,self.animation,self.target,self.cancelled)
                self.loader = QTimer(self)
                self.loader.timeout.connect(self.ready)
                self.loader.start(40)
        self.view = button('',self.toggle_view)
        self.scale = button('1:1',self.toggle_scale,tip='Показать без увеличения')
        self.scale.setCheckable(True)
        self.scale.setFixedWidth(50)
        self.scale.setVisible(slot != 'cover')
        if self.home:
            self.dimmed = False
            self.dim = button('Затемнить фон',self.dim_background)
            gallery.addWidget(row(self.view,self.dim,self.scale))
        else:
            gallery.addWidget(row(self.view,self.scale))
        self.note = label('','sub',True)
        self.note.setMinimumHeight(36 if self.compact else 40)
        gallery.addWidget(self.note)
        right, tools = panel(gap=8)
        columns.addWidget(right,1)
        tools.addWidget(label('Кадрирование','h'))
        self.framing = choice(FIT,'crop',self.set_framing)
        self.framing.setAccessibleName('Кадрирование')
        tools.addWidget(row(self.framing,
                      button('',lambda:self.turn(-90),'undo',tip='Повернуть влево'),
                      button('',lambda:self.turn(90),'redo',tip='Повернуть вправо')))
        downscaled = max(self.original.size) > (560 if slot == 'cover' else 320)
        sharpen = 22 if downscaled and (self.slot in ('photo','cover') or self.rgb_still) and not self.existing else 0
        self.initial = dict(zoom=100,x=50,y=50,light=100,
                            contrast=100,saturation=100,sharpness=sharpen)
        for key,title,low,high in [('zoom','Масштаб',100,400),('x','По горизонтали',0,100),
                                  ('y','По вертикали',0,100),('light','Яркость',0,200),
                                  ('contrast','Контраст',0,200),('saturation','Насыщенность',0,200),
                                  ('sharpness','Резкость',0,150)]:
            if key == 'light':
                tools.addWidget(line())
                tools.addWidget(label('Цвет и детали','h'))
            self.values[key] = self.initial[key]
            amount = label(str(self.values[key])+'%','value')
            amount.setFixedWidth(40)
            amount.setAlignment(Qt.AlignmentFlag.AlignRight|Qt.AlignmentFlag.AlignVCenter)
            caption = label(title)
            caption.setFixedWidth(114)
            control = slider(low,high,self.values[key],lambda n,k=key,v=amount:self.adjust(k,n,v))
            control.setAccessibleName(title)
            control.setMinimumHeight(26)
            self.controls[key] = control
            self.rows[key] = row(caption,control,amount)
            tools.addWidget(self.rows[key])
        self.dither = Toggle(self.dithering,self.toggle_dither)
        self.dither.setAccessibleName('Сгладить градиенты')
        dither_control = row(label('Сгладить градиенты'),None,self.dither)
        dither_control.setToolTip('Смешать соседние оттенки мелким узором, чтобы уменьшить видимые полосы.')
        dither_control.setVisible(slot != 'cover')
        tools.addWidget(dither_control)
        tools.addStretch()
        box.addWidget(line())
        self.apply = button('Применить',self.accept,'save','primary')
        self.apply.setDefault(True)
        box.addWidget(row(button('Сбросить',self.reset,'refresh','flat'),None,
                          button('Отмена',self.reject), self.apply))
        if self.saved:
            self.rotation = self.saved['rotation']
            self.set_framing(self.saved['framing'])
            self.dither.setChecked(self.saved['dither'])
            self.toggle_dither(self.dither.isChecked())
            for key,control in self.controls.items():
                control.setValue(self.saved['values'][key])
        if self.animated:
            if self.reader:
                self.apply.setEnabled(False)
            else:
                self.enable_timeline()
        self.describe()
        self.refresh()

    def done(self, result):
        self.refresh_timer.stop()
        self.playback.stop()
        if self.reader:
            self.loader.stop()
            self.cancelled.set()
            self.future.cancel()
            self.reader.close()
            self.reader = None
        super().done(result)

    def ready(self):
        if not self.future.done():
            return
        self.loader.stop()
        try:
            self.indices = self.future.result()
            if self.order:
                self.indices = [self.indices[i] for i in self.order]
            if not self.indices:
                raise ValueError('Пустая анимация.')
        except Exception as exc:
            self.note.setText('Не удалось прочитать анимацию. ' + str(exc))
            self.apply.setEnabled(False)
            return
        self.enable_timeline()

    def enable_timeline(self):
        self.apply.setEnabled(True)
        self.track.setEnabled(True)
        self.seek.setRange(1,len(self.indices))
        self.show_frame(1)
        self.describe()
        if self.saved and self.saved['frame']:
            self.seek.setValue(self.saved['frame'])
            self.as_photo.setChecked(True)
            self.freeze()
        elif len(self.indices)>1:
            self.toggle_play()

    def stop(self):
        self.playback.stop()
        self.play.setIcon(icon('play'))

    def toggle_play(self):
        if self.playback.isActive():
            self.stop()
        else:
            self.playback.start(self.period)
            self.play.setIcon(icon('pause'))

    def advance(self):
        self.seek.setValue(1+self.seek.value()%len(self.indices))

    def show_frame(self, number):
        try:
            if self.reader:
                self.reader.seek(self.indices[number-1])
                self.original = source_pixels(self.reader).copy()
            else:
                self.original = self.animation[number-1]
            self.counter.setText(f'{number} / {len(self.indices)}')
            self.refresh()
        except (ValueError, EOFError, OSError) as exc:
            self.stop()
            self.apply.setEnabled(False)
            self.note.setText(str(exc))

    def freeze(self):
        self.stop()
        self.motion = not self.as_photo.isChecked()
        self.slot = 'photo' if self.home and not self.motion else self.target
        self.rgb_still = self.slot in STILL_SIZES and not self.motion
        self.play.setEnabled(self.motion and len(self.indices)>1)
        if self.quality:
            self.quality.setVisible(self.motion)
        self.as_photo.setText('  Взять кадр' if self.motion else '  К анимации')
        tip = 'Сохранить текущий кадр как фото' if self.motion else 'Вернуть все кадры'
        self.as_photo.setToolTip(tip)
        self.as_photo.setAccessibleName(tip)
        self.describe()
        self.refresh()

    def schedule(self):
        if not self.refresh_timer.isActive():
            self.refresh_timer.start(28)

    def turn(self, angle):
        self.rotation = (self.rotation+angle) % 360
        self.schedule()

    def toggle_dither(self, value):
        self.dithering = value
        self.schedule()

    def set_quality(self, economy):
        self.economy = economy
        self.quality.setCurrentIndex(int(economy))
        self.describe()
        self.schedule()

    def toggle_scale(self):
        self.native_view = self.scale.isChecked()
        self.schedule()

    def toggle_view(self):
        if self.slot == 'cover':
            self.large = not self.large
        else:
            self.overlay = not self.overlay
        self.describe()
        self.schedule()

    def dim_background(self):
        light = self.controls['light']
        if self.dimmed:
            light.setValue(self.prior_light)
        else:
            self.prior_light = light.value()
            light.setValue(max(1,min(60,round(light.value()*0.6))))
            self.dimmed = True
            self.dim.setText('Вернуть яркость')

    def describe(self):
        if self.slot == 'cover':
            self.info.setText('Обложка трека  ·  560 × 560')
            self.view.setText('Масштаб 1:1' if self.large else 'Увеличить')
        else:
            self.view.setText('Скрыть интерфейс' if self.overlay else 'Показать на плеере')
            size = (motion_size(self.slot,motion_mode(self.slot,self.economy)) if self.motion
                    else STILL_SIZES.get(self.slot,PANEL))
            title = 'Анимация' if self.motion else 'Фото'
            if self.motion and len(self.indices)>1:
                title += f'  ·  {len(self.indices)*self.period/1000:.2f} с'
            if self.quality and self.motion:
                mib = (8+len(self.indices)*size[0]*size[1]*2)/1048576
                self.info.setText(f'{len(self.indices)*self.period/1000:.2f} с  ·  {mib:.2f} МиБ')
            else:
                self.info.setText(f'{title}  ·  {size[0]} × {size[1]}')
        note = 'Перетащите изображение мышью. Колесо меняет масштаб, двойной щелчок возвращает кадр в центр.'
        if self.animated and not self.motion:
            note = 'В шаблон попадёт выбранный кадр. Перемещайте ползунок, чтобы найти другой момент.'
        elif self.motion and len(self.indices) == SLOTS[self.slot][4]:
            note = f'Достигнут лимит в {len(self.indices)} кадров. В шаблон попадёт показанный отрезок.'
        elif self.existing:
            note = 'Изменения применятся ко всем кадрам.' if self.motion else 'Для сильного увеличения лучше открыть исходное фото.'
        self.note.setText(note)

    def set_framing(self, mode):
        self.framing.setCurrentIndex(list(FIT).index(mode))
        self.fit = mode != 'crop'
        self.schedule()

    def adjust(self, key, value, caption):
        self.values[key] = value
        if self.home and key == 'light':
            self.dimmed = False
            self.dim.setEnabled(value>1)
            self.dim.setText('Затемнить фон')
        caption.setText(str(value)+'%')
        self.schedule()

    def reset(self):
        self.rotation = 0
        self.set_framing('crop')
        if self.animated:
            self.as_photo.setChecked(False)
            self.freeze()
            self.seek.setValue(1)
        if self.quality:
            self.set_quality(self.default_economy)
        self.dither.setChecked(False)
        self.toggle_dither(self.dither.isChecked())
        for key,value in self.initial.items():
            self.controls[key].setValue(value)
        self.refresh()

    def settings(self):
        return dict(values=self.values.copy(), rotation=self.rotation, framing=self.framing.currentData(),
                    dither=self.dithering, economy=self.economy, order=self.order, mirror=self.mirror,
                    frame=self.seek.value() if self.animated and not self.motion else 0)

    def source(self):
        if self.raw_source is not None:
            return Original(self.raw_source,self.settings())

    def unmodified(self):
        if self.saved:
            return self.settings() == self.saved
        return (self.initial == self.values and self.motion == self.animated and
                self.economy == self.default_economy and not self.dithering and not self.rotation and not self.fit)

    def options(self):
        values = dict(self.values,fit=self.fit,rotation=self.rotation,dither=self.dithering,
                      blur=self.framing.currentData() == 'blur')
        if self.motion:
            values.update(motion=True,economy=self.economy)
        return values

    def preview_image(self, size):
        if isinstance(size,int):
            size = size,size
        opts = self.options()
        opts.pop('dither')
        opts.pop('motion',None)
        opts.pop('economy',None)
        return compose(self.original,size,brightness=opts.pop('light')/100,
                       center=(opts.pop('x')/100,opts.pop('y')/100),contain=opts.pop('fit'),**opts)

    def encoded_photo(self):
        size = STILL_SIZES[self.slot] if self.rgb_still else PANEL
        image = self.preview_image(size)
        if self.mirror:
            image = image.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        return pack_rgb565(image,self.dithering)

    def display_pixels(self):
        if self.rgb_still:
            return unpack(self.encoded_photo(),self.slot,RGB_STILL)
        if self.slot == 'cover':
            return self.preview_image(560).resize((92,92),Image.Resampling.LANCZOS)
        if self.slot == 'photo':
            return unpack(self.encoded_photo(),'home',False)
        mode = motion_mode(self.slot,self.economy)
        data = pack_rgb565(self.preview_image(motion_size(self.slot,mode)),self.dithering)
        im = unpack(data,self.slot,mode)
        return im.transpose(Image.Transpose.FLIP_LEFT_RIGHT) if self.mirror else im

    def refresh(self):
        self.refresh_timer.stop()
        dims = self.original.size[::-1] if self.rotation % 180 else self.original.size
        target = (92,92) if self.slot in ('character','cover') else PANEL
        scaled = geometry(dims,target,self.fit,self.values['zoom'])
        for key,a,b in zip(('x','y'),scaled,target):
            self.rows[key].setEnabled(a!=b)
        if self.slot == 'cover' and self.large:
            # Show the edited source at high quality, without blowing up the tiny LCD image.
            pic = self.preview_image(560).resize((230,230),Image.Resampling.LANCZOS)
            self.preview.setPixmap(pixmap(pic))
            return
        im = self.display_pixels()
        if self.overlay:
            from studio_scene import preview_media
            parent = self.parent()
            im = preview_media(parent.profile,self.target,im,parent.art())[0]
            portrait_size = (115,216) if self.compact else (148,279)
            size = portrait_size if parent.profile.portrait else (416,221)
        elif self.slot in ('cover','character'):
            size = (230,230) if self.large else (92,92)
        else:
            size = (416,221)
        if self.native_view:
            size = self.editor_size() if self.overlay else target
        if self.overlay:
            im = im.resize(self.editor_size(),Image.Resampling.NEAREST)
        elif self.slot not in ('cover','character') and im.size != PANEL:
            im = im.resize(PANEL,Image.Resampling.NEAREST)
        self.preview.setPixmap(pixmap(im if im.size==size else im.resize(size,Image.Resampling.LANCZOS)))

    def editor_size(self):
        return self.parent().profile.size
