"""Native-resolution photo and animation editor shared by Studio and the music inspector."""
from PIL import Image
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import QDialog, QLabel, QVBoxLayout

from media import SLOTS, STILL_SIZES, RGB_STILL
from studio_image import PANEL, compose, geometry, pack_gray, pack_rgb565, source_pixels
from studio_media import unpack
from studio_ui import label, button, row, line, panel, slider, choice, Toggle, pixmap

LABELS = {'home':'Фон главной', 'photo':'Фон главной', 'splash':'Заставка',
          'cover':'Обложка трека', 'character':'Изображение плеера'}
MODES = {'photo':'Цветное фото  ·  320 × 170', 'home':'Монохром / GIF  ·  160 × 85'}
FIT = {'crop':'Заполнить', 'fit':'Вписать целиком', 'blur':'Размытые поля'}


class _Preview(QLabel):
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
        dims = geometry(src,target,self.editor.fit,values['zoom'])
        for key, drag, extent, layer in zip(('x','y'), (diff.x(),diff.y()),target,dims):
            if layer != extent:
                self.editor.controls[key].setValue(round(values[key]+100*drag/(extent-layer)))


class Crop(QDialog):
    """Adjust high-resolution originals. The preview uses the same packers as export."""
    def __init__(self, parent, path, slot):
        super().__init__(parent)
        self.setWindowTitle(LABELS[slot])
        self.resize(820,546)
        self.existing = isinstance(path, Image.Image)
        if self.existing:
            self.original = source_pixels(path).copy()
            self.animated = False
        else:
            with Image.open(path) as src:
                self.animated = bool(getattr(src,'is_animated',False))
                self.original = source_pixels(src).copy()
        self.home = slot in MODES
        # Both drag/drop and Replace follow the image's actual content, including animated WebP.
        if self.home:
            slot = 'home' if self.animated else 'photo'
        self.slot = slot
        self.initial_slot = slot
        self.rgb_still = slot in STILL_SIZES and not self.animated
        self.rotation = 0
        self.fit = False
        self.values = {}
        self.controls = {}
        self.rows = {}
        self.dithering = not self.existing and (slot == 'photo' or self.rgb_still)
        self.overlay = False
        self.large = True
        self.refresh_timer = QTimer(self)
        self.refresh_timer.setSingleShot(True)
        self.refresh_timer.timeout.connect(self.refresh)
        box = QVBoxLayout(self)
        box.setContentsMargins(23,20,23,20)
        box.setSpacing(15)
        source_size = f'Оригинал  ·  {self.original.width} × {self.original.height}'
        box.addWidget(row(label(LABELS[slot],'title'),None,label(source_size,'sub')))
        body, columns = panel(True,gap=24)
        box.addWidget(body,1)
        left, gallery = panel(gap=11)
        left.setFixedWidth(370)
        columns.addWidget(left)
        self.info = label('','green')
        gallery.addWidget(self.info)
        card, stage = panel(style='box',padding=13)
        self.preview = _Preview(self)
        stage.addWidget(self.preview)
        gallery.addWidget(card,1)
        self.view = button('Показать интерфейс' if self.home else 'Масштаб 1:1',
                           self.toggle_view,'layers' if self.home else 'image')
        self.view.setVisible(slot != 'splash')
        gallery.addWidget(self.view)
        self.note = label('','sub',True)
        self.note.setMinimumHeight(40)
        gallery.addWidget(self.note)
        right, tools = panel(gap=8)
        columns.addWidget(right,1)
        if self.home:
            self.output = choice(MODES,slot,self.set_mode)
            self.output.setAccessibleName('Формат фона')
            self.output.setVisible(not self.existing)
            tools.addWidget(self.output)
        if slot in STILL_SIZES:
            self.still_mode = choice({True:'Цветное фото  ·  BSI 1.3.2-dev',False:'Монохром / GIF'},
                                     self.rgb_still,self.set_still)
            self.still_mode.setVisible(not self.existing)
            tools.addWidget(self.still_mode)
        self.framing = choice(FIT,'crop',self.set_framing)
        self.framing.setAccessibleName('Кадрирование')
        tools.addWidget(row(self.framing,
                      button('',lambda:self.turn(-90),'undo',tip='Повернуть влево'),
                      button('',lambda:self.turn(90),'redo',tip='Повернуть вправо')))
        downscaled = max(self.original.size) > (560 if slot == 'cover' else 320)
        sharpen = 22 if downscaled and (slot in ('photo','cover') or self.rgb_still) and not self.existing else 0
        self.initial = dict(zoom=100,x=50,y=50,light=58 if slot=='home' else 100,
                            contrast=100,saturation=100,sharpness=sharpen)
        for key,title,low,high in [('zoom','Масштаб',100,400),('x','По горизонтали',0,100),
                                  ('y','По вертикали',0,100),('light','Яркость',0,200),
                                  ('contrast','Контраст',0,200),('saturation','Насыщенность',0,200),
                                  ('sharpness','Резкость',0,150)]:
            if key == 'light':
                tools.addWidget(line())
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
        box.addWidget(row(button('Сбросить',self.reset,'refresh','flat'),None,
                          button('Отмена',self.reject),
                          button('Применить' if slot=='cover' else 'В шаблон', self.accept,'plus','primary')))
        self.set_mode(slot)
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

    def toggle_view(self):
        if self.home:
            self.overlay = not self.overlay
            self.view.setText('Скрыть интерфейс' if self.overlay else 'Показать интерфейс')
        else:
            self.large = not self.large
            self.view.setText('Масштаб 1:1' if self.large else 'Увеличить')
        self.schedule()

    def set_still(self, enabled):
        self.rgb_still = enabled
        self.still_mode.setCurrentIndex(0 if enabled else 1)
        self.dither.setChecked(enabled and not self.existing)
        self.toggle_dither(self.dither.isChecked())
        self.set_mode(self.slot)

    def set_mode(self, slot):
        if slot != self.slot:
            if self.values['light'] == (58 if self.slot == 'home' else 100):
                self.controls['light'].setValue(58 if slot == 'home' else 100)
            self.dither.setChecked(slot == 'photo' and not self.existing)
            self.toggle_dither(self.dither.isChecked())
        self.slot = slot
        self.rows['saturation'].setVisible(slot in ('photo','cover') or self.rgb_still)
        if self.home:
            self.output.setCurrentIndex(list(MODES).index(slot))
        self.info.setText({'photo':'320 × 170   ·   Цвет RGB565',
                           'home':'160 × 85   ·   16 оттенков серого',
                           'splash':'160 × 85   ·   16 оттенков серого',
                           'character':'92 × 92   ·   16 оттенков серого',
                           'cover':'Фото 560 × 560   ·   Вид в плеере 92 × 92'}[slot])
        if self.rgb_still:
            w,h = STILL_SIZES[slot]
            self.info.setText(f'{w} × {h}   ·   Цвет RGB565')
        if self.animated:
            note = ('Для фотографии будет взят первый кадр.' if slot in ('photo','cover') or self.rgb_still else
                    'Показан первый кадр. Настройки применятся ко всей анимации.')
        elif self.existing:
            note = 'Редактируется уже сохранённое фото. Для крупного кадрирования лучше открыть оригинал.'
        else:
            note = 'Перетащите фото в области просмотра, чтобы выбрать фрагмент.'
        self.note.setText(note)
        self.schedule()

    def set_framing(self, mode):
        self.framing.setCurrentIndex(list(FIT).index(mode))
        self.fit = mode != 'crop'
        self.schedule()

    def adjust(self, key, value, caption):
        self.values[key] = value
        caption.setText(str(value)+'%')
        self.schedule()

    def reset(self):
        self.rotation = 0
        self.set_framing('crop')
        self.set_mode(self.initial_slot)
        if self.slot in STILL_SIZES:
            self.set_still(not self.animated)
        self.dither.setChecked((self.slot == 'photo' or self.rgb_still) and not self.existing)
        self.toggle_dither(self.dither.isChecked())
        for key,value in self.initial.items():
            self.controls[key].setValue(value)
        self.refresh()

    def options(self):
        values = dict(self.values,fit=self.fit,rotation=self.rotation,dither=self.dithering,
                      blur=self.framing.currentData() == 'blur')
        if self.slot not in ('photo','cover') and not self.rgb_still:
            values['saturation'] = 100
        return values

    def preview_image(self, size):
        if isinstance(size,int):
            size = size,size
        opts = self.options()
        opts.pop('dither')
        return compose(self.original,size,brightness=opts.pop('light')/100,
                       center=(opts.pop('x')/100,opts.pop('y')/100),contain=opts.pop('fit'),**opts)

    def encoded_photo(self):
        size = STILL_SIZES[self.slot] if self.rgb_still else PANEL
        return pack_rgb565(self.preview_image(size),self.dithering)

    def display_pixels(self):
        if self.rgb_still:
            return unpack(self.encoded_photo(),self.slot,RGB_STILL)
        if self.slot == 'cover':
            return self.preview_image(560).resize((92,92),Image.Resampling.LANCZOS)
        if self.slot == 'photo':
            return unpack(self.encoded_photo(),'home',False)
        native = self.slot == 'character'
        size = (92,92) if native else SLOTS[self.slot][2]
        return unpack(pack_gray(self.preview_image(size),self.dithering),self.slot,native)

    def refresh(self):
        self.refresh_timer.stop()
        if self.slot == 'cover' and self.large:
            # Show the edited source at high quality, without blowing up the tiny LCD image.
            pic = self.preview_image(560).resize((230,230),Image.Resampling.LANCZOS)
            self.preview.setPixmap(pixmap(pic))
            return
        im = self.display_pixels()
        if self.home and self.overlay:
            from studio_preview import render
            parent = self.parent()
            if hasattr(parent,'profile') and hasattr(parent,'art'):
                im = render(parent.profile,'idle',im,parent.art())[0].resize(PANEL,Image.Resampling.NEAREST)
        if self.slot in ('cover','character'):
            size = (184,184) if self.large else (92,92)
        else:
            size = PANEL
        self.preview.setPixmap(pixmap(im.resize(size,Image.Resampling.NEAREST)))
