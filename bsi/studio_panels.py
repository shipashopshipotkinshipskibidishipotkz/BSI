"""Studio inspectors. All edits affect the in-memory template until installation."""
from pathlib import Path
from PIL import Image, ImageOps, ImageEnhance
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import QDialog, QVBoxLayout, QFileDialog, QColorDialog, QGridLayout

from studio_font import validate_font, heading_font
from studio_frames import Film
from studio_media import load_media
from studio_template import encode_bsm
from studio_theme import DISPLAY, ANIMATIONS, NAMES, Element, FONTS, Profile
from studio_scene import cover, can_show_gif, samples, frames
from studio_ui import label, button, row, line, panel, slider, number, choice, Toggle, pixmap

PRESETS = {
    'Графит': ('#0C0C0C', '#1B1B1B', '#262626', '#F4F4F4', '#EBEBEB', '#414141'),
    'Север': ('#091628', '#132B40', '#193A50', '#F2FAFF', '#84DBFF', '#245071'),
    'Хвоя': ('#0D1812', '#16261A', '#1C3223', '#F4FBE8', '#B8F58F', '#295133'),
    'Вишня': ('#190D14', '#281722', '#371F2A', '#FFF1EF', '#FF91AF', '#692B43'),
}
SLOTS_RU = dict(home='Анимированный фон', photo='Цветное фото', character='Фото или GIF', splash='Заставка')
MOTION = {0:'GIF, если нет обложки', 16:'GIF вместо обложки', 32:'Без GIF'}
FIELDS = {**DISPLAY, **ANIMATIONS}


def palette_values(values):
    base,gradient,surface,text,accent,selected = values
    return dict(background=base,background2=gradient,surface=surface,text=text,accent=accent,
                sel_bg=selected,header_bg=base,header_bg2=gradient,sel_bg2=gradient,bar_fill=accent)


def switch(name, value, fn):
    toggle = Toggle(bool(value),fn)
    toggle.setAccessibleName(name)
    return row(label(name),None,toggle)


def field(name, widget):
    caption = label(name)
    caption.setMinimumWidth(132)
    widget.setAccessibleName(name)
    return row(caption,widget)


class Crop(QDialog):
    """Edit a small first-frame proxy. Convert the complete source only on acceptance."""
    def __init__(self, parent, path, slot):
        super().__init__(parent)
        self.setWindowTitle(SLOTS_RU[slot])
        self.setFixedWidth(466)
        with Image.open(path) as src:
            if src.width*src.height > 32_000_000:
                raise ValueError('Выберите изображение до 32 мегапикселей.')
            self.original = ImageOps.exif_transpose(src).convert('RGBA')
            self.original.thumbnail((1280,1280))
            animated = getattr(src,'is_animated',False)
        self.slot = slot
        self.fit = False
        self.values = dict(light=42 if slot == 'home' else 100,x=50,y=50)
        box = QVBoxLayout(self)
        box.setContentsMargins(23,21,23,21)
        box.setSpacing(14)
        add = box.addWidget
        add(label('Кадрирование','title'))
        self.preview = label('')
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        add(self.preview)
        if animated:
            add(label('Для фото используется первый кадр.' if slot == 'photo' else
                      'Показан первый кадр. Параметры применятся ко всей анимации.','sub',True))
        add(choice({False:'Заполнить экран',True:'Вместить целиком'},False,self.resize_mode))
        for key,title in [('light','Яркость'),('x','По горизонтали'),('y','По вертикали')]:
            value = label(str(self.values[key])+'%','value')
            value.setFixedWidth(40)
            value.setAlignment(Qt.AlignmentFlag.AlignRight)
            control = slider(0,200 if key == 'light' else 100,self.values[key],
                             lambda n,k=key,v=value:self.adjust(k,n,v))
            add(row(label(title),control,value))
        add(row(button('Отмена',self.reject),button('В шаблон', self.accept,'plus','primary')))
        self.refresh()

    def resize_mode(self, value):
        self.fit = value
        self.refresh()

    def adjust(self, key, n, value):
        value.setText(str(n)+'%')
        self.values[key] = n
        self.refresh()

    def refresh(self):
        size = (92,92) if self.slot == 'character' else (320,170) if self.slot == 'photo' else (160,85)
        canvas = Image.new('RGBA',size,'#0c0c0c')
        center = self.values['x']/100, self.values['y']/100
        if self.fit:
            layer = ImageOps.contain(self.original,size)
            canvas.alpha_composite(layer,tuple(round((a-b)*c) for a,b,c in zip(size,layer.size,center)))
        else:
            canvas.alpha_composite(ImageOps.fit(self.original,size,centering=center))
        im = canvas.convert('RGB' if self.slot == 'photo' else 'L')
        im = ImageEnhance.Brightness(im).enhance(self.values['light']/100)
        if self.slot != 'photo':
            im = im.point([i//16*17 for i in range(256)])
        self.preview.setPixmap(pixmap(im.resize((230,230) if self.slot == 'character' else (416,221),
                                                Image.Resampling.NEAREST)))


class Panels:
    def setting(self, key, title=None):
        caption, choices = FIELDS[key]
        active = self.profile.settings.get(key)
        def select(value):
            if value is None:
                self.change(lambda:self.profile.settings.pop(key,None))
            else:
                self.change(lambda:self.profile.settings.update({key:value}))
        return field(title or caption,choice({None:'Как на плеере',**choices},active,select))

    def flag(self, bit, enabled, refresh=False):
        def set_value():
            style = self.profile.style
            style.flags = style.flags | bit if enabled else style.flags & ~bit
        self.change(set_value,refresh)

    def set_mode(self, mode):
        def update():
            self.profile.style.flags = (self.profile.style.flags & ~48) | mode
            if mode == 16:
                self.ensure_cover()
        self.change(update,True)

    def ensure_cover(self):
        item = cover(self.profile)
        if item is None:
            layout = self.profile.layout
            items = layout.screens.get('np')
            if not items:
                raise ValueError('В макете отсутствует экран плеера.')
            item = Element.parse('cover 22 42 92 noart=solid color=accent pause=1')
            idx = next(i for i,e in enumerate(layout.lines) if e is items[-1])
            layout.lines.insert(idx+1,item)
            items.append(item)
        item.hidden = False
        x,y,_ = item.nums
        item.nums[:] = min(228,x),min(78,y),92

    def apply_media(self, slot, data):
        def update():
            self.template.media[slot] = data
            style = self.profile.style
            if slot == 'photo':
                style.flags |= 8
            elif slot == 'home':
                style.flags &= ~8
                self.profile.settings['home'] = 'on'
            elif slot == 'character':
                self.ensure_cover()
                style.flags = (style.flags & ~48) | 16
                self.profile.settings['character'] = 'on'
            self.frame = 0
        self.change(update,True)

    def drop_media(self, file):
        path = Path(file)
        if path.suffix.lower() == '.bsitpl':
            if self.can_replace():
                from studio_template import Template
                self.work('Открываю шаблон…',lambda:Template.load(path),self.load)
            return
        if self.section == 'idle':
            slot = 'home' if path.suffix.lower() in ('.gif','.bsm') else 'photo'
        elif self.section == 'np':
            slot = 'character'
        elif self.section == 'boot':
            slot = 'splash'
        else:
            self.note('Для добавления фото откройте главную, плеер или заставку.')
            return
        self.choose_media(slot,path)

    def choose_media(self, slot, path=None):
        if not path:
            ext = '*.rgb' if slot == 'photo' else '*.bsm'
            file,_ = QFileDialog.getOpenFileName(self,SLOTS_RU[slot],'',
                         f'Изображения (*.gif *.jpg *.jpeg *.png *.bmp *.webp {ext})')
            if not file:
                return
            path = Path(file)
        opts = dict(light=100,x=50,y=50,fit=False)
        if path.suffix.lower() not in ('.rgb','.bsm'):
            try:
                crop = Crop(self,path,slot)
            except Exception as exc:
                self.error(exc)
                return
            accepted = crop.exec()
            crop.deleteLater()
            if not accepted:
                return
            opts.update(crop.values,fit=crop.fit)
        def convert():
            items,native = load_media(path,'home' if slot == 'photo' else slot,**opts,color=slot=='photo')
            return items[0] if slot == 'photo' else encode_bsm(slot,items,native)
        self.work('Подготавливаю изображение…',convert,lambda data:self.apply_media(slot,data))

    def edit_frames(self, slot):
        film = Film(self,slot)
        if film.exec():
            data = film.encoded()
            self.frame = 0
            self.change(lambda:self.template.media.update({slot:data}),True)
        film.deleteLater()

    def media_box(self, slot):
        data = self.template.media.get(slot)
        card, box = panel(style='box',padding=12,gap=10)
        thumb = label('')
        thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if data:
            images = frames(slot,data)
            w,h = images[0].size
            thumb.setPixmap(pixmap(images[0].resize((74,74) if w == h else (92,49),Image.Resampling.NEAREST)))
            summary = f'{w} × {h}  ·  {len(data)/1024:.0f} КБ'
            desc = 'Цвет RGB565' if slot == 'photo' else f'Кадров · {len(images)}'
        else:
            summary, desc = 'Медиа плеера','Без замены'
        info, col = panel(gap=3)
        col.addWidget(label(summary))
        col.addWidget(label(desc,'sub'))
        box.addWidget(row(thumb,info,None,gap=12))
        actions = [button('Заменить' if data else 'Добавить',lambda:self.choose_media(slot),'image')]
        if slot != 'photo':
            actions.append(button('Пример',lambda:self.apply_media(slot,samples()[slot])))
            if data:
                actions.append(button('',lambda:self.edit_frames(slot),'edit',tip='Кадры, обрезка и отражение'))
        if data:
            def discard():
                def remove():
                    self.template.media.pop(slot,None)
                    if slot == 'photo':
                        self.profile.style.flags &= ~8
                    if slot == 'character' and self.profile.style.flags & 16:
                        self.profile.style.flags &= ~48
                self.change(remove,True)
            actions.append(button('',discard,'trash','flat','Исключить из шаблона. Файл плеера сохранится.'))
        box.addWidget(row(*actions,gap=6))
        return card

    def home_page(self, box):
        add = box.addWidget
        flags = self.profile.style.flags
        photo = bool(flags & 8)
        add(label('Фон главного экрана','h'))
        add(choice({False:'GIF или чёрно-белое фото', True:'Цветное фото'},photo,lambda v:self.flag(8,v,True)))
        add(self.media_box('photo' if photo else 'home'))
        if photo:
            add(label('Фото сохраняется в полном разрешении экрана 320 × 170.','sub',True))
        else:
            add(self.setting('home'))
            add(self.setting('anim_speed','Скорость'))
        add(line())
        add(label('Карточка трека','h'))
        add(switch('Миниатюра обложки',not flags & 2,lambda on:self.flag(2,not on,True)))
        if not flags & 2:
            add(switch('Цветная миниатюра',flags & 4,lambda on:self.flag(4,on)))
            def coord(key, maximum):
                return number(0,maximum,getattr(self.profile.style,key),
                              lambda n:self.change(lambda:setattr(self.profile.style,key,n)))
            add(row(label('X'),coord('x',288),12,label('Y'),coord('y',138)))
        add(line())
        add(self.setting('clock'))
        add(self.setting('idle','Экран «Главная»'))
        add(button('Изменить слои',lambda:self.navigate('layers'),'layers'))

    def player_page(self, box):
        add = box.addWidget
        mode = self.profile.style.flags & 48
        add(label('Область обложки','h'))
        add(choice(MOTION,mode,self.set_mode))
        if mode:
            add(label('Режим доступен в BSI 1.3.1-dev и новее.','green',True))
        if mode != 32:
            if not can_show_gif(self.profile):
                add(button('Вернуть область 92 × 92',lambda:self.change(self.ensure_cover,True),'refresh'))
            add(self.media_box('character'))
            add(self.setting('character','Движение GIF'))
            add(self.setting('anim_speed','Скорость'))
            add(label('Отключение движения оставит первый кадр. «Без GIF» полностью убирает анимацию.','sub',True))
        add(line())
        add(label('Обложки треков','h'))
        add(self.setting('embedded_art','Брать из тегов'))
        item = cover(self.profile)
        if item:
            def attr(key,value):
                def update():
                    if value:
                        item.attrs[key] = value
                    else:
                        item.attrs.pop(key,None)
                self.change(update)
            add(switch('Цветные обложки',item.attrs.get('tint') != 'gray',
                       lambda on:attr('tint',None if on else 'gray')))
            add(switch('Значок паузы',item.attrs.get('pause')=='1',lambda on:attr('pause','1' if on else None)))
            add(switch('Однотонный фон без фото',item.attrs.get('noart')=='solid',
                       lambda on:attr('noart','solid' if on else None)))
        add(self.setting('tags'))
        add(button('Изменить слои',lambda:self.navigate('layers'),'layers'))
        add(button('Фото внутри аудиофайлов',lambda:self.navigate('music'),'music'))

    def boot_page(self, box):
        add = box.addWidget
        add(label('При включении','h'))
        add(self.media_box('splash'))
        add(switch('Логотип BSI',not self.profile.style.flags & 1,lambda on:self.flag(1,not on)))
        add(label('До 28 кадров по 100 мс. Анимация конвертируется на компьютере в 16 оттенков серого.','sub',True))

    def controls_page(self, box):
        add = box.addWidget
        add(label('Дисплей','h'))
        for key in ('brightness','screen_off','clock','idle','strip'):
            add(self.setting(key))
        add(line())
        add(label('Навигация','h'))
        for key in ('album_grid','tab_animation','scroll','text_speed','anim_speed'):
            add(self.setting(key))
        add(line())
        add(label('При подключении','h'))
        add(self.setting('usb','Режим USB'))
        add(label('Выберите «Спросить», чтобы сохранить быстрый доступ к USB-диску и режиму телефона. '
                  'Studio видит плеер только в режиме USB-диска.','sub',True))

    def type_page(self, box):
        add = box.addWidget
        add(label('Заголовки Gothic','h'))
        add(field('Размер, px', number(9,16,self.font_size,lambda n:setattr(self,'font_size',n))))
        add(label('Размер применяется при добавлении TTF или OTF. Для заголовков нужны латиница и кириллица.','sub',True))
        for key in FONTS:
            if key == 'CJK.BIN':
                add(line())
                add(label('Дополнительные символы','h'))
                add(label('Используется готовый шрифт CJK.BIN.','sub',True))
            data = self.profile.fonts.get(key)
            add(label(f'{key}  ·  {len(data)/1024:.0f} КБ' if data else 'Сохранить шрифт плеера','value'))
            add(button('Выбрать шрифт',lambda k=key:self.font_file(k),'type'))
            if data:
                add(button('Исключить из шаблона',lambda k=key:self.change(lambda:self.profile.fonts.pop(k),True),
                           'trash','flat'))
        add(line())
        add(label('Чтобы назначить шрифт отдельной надписи, выберите её в разделе «Слои».','sub',True))

    def font_file(self, key):
        ext = '*.bin' if key == 'CJK.BIN' else '*.ttf *.otf *.bin'
        path,_ = QFileDialog.getOpenFileName(self,'Выберите шрифт','',f'Шрифт ({ext})')
        if not path:
            return
        def convert():
            p = Path(path)
            if p.suffix.lower() == '.bin':
                with p.open('rb') as stream:
                    return validate_font(stream.read(8*1024*1024+1),key)
            return validate_font(heading_font(p,self.font_size),key)
        self.work('Подготавливаю шрифт…',convert,
                  lambda data:self.change(lambda:self.profile.fonts.update({key:data}),True))

    def apply_palette(self, values):
        self.change(lambda:self.profile.colors.update(palette_values(values)),True)

    def palette_page(self, box):
        add = box.addWidget
        colors = self.profile.colors
        grid = QGridLayout()
        for i,(name,values) in enumerate(PRESETS.items()):
            b = button(name,lambda v=values:self.apply_palette(v))
            b.setStyleSheet(f'color:{values[4]};background:{values[1]};border:1px solid {values[5]}')
            grid.addWidget(b,i//2,i%2)
        box.addLayout(grid)
        add(label('Выделение и отступы','h'))
        add(choice(dict(flat='Заливка',gradient='Градиент',outline='Контур'),
                   colors.get('sel_style','gradient' if 'sel_bg2' in colors else 'flat'),
                   lambda v:self.change(lambda:colors.update(sel_style=v))))
        for key,title in [('radius','Скругление'),('spacing','Отступ')]:
            add(field(title,number(0,64,int(colors.get(key,0)),lambda n,k=key:self.change(lambda:colors.update({k:str(n)})))))
        add(line())
        add(label('Цвета интерфейса','h'))
        for key,name in NAMES.items():
            value = colors.get(key)
            swatch = button(value or 'Задать',lambda k=key:self.pick_color(k))
            swatch.setFixedWidth(99)
            if value:
                fg = '#121417' if QColor(value).lightness() > 137 else '#ffffff'
                swatch.setStyleSheet(f'background:{value};color:{fg};font-family:Consolas')
            items = [label(name),None,swatch]
            if key in ('background2','header_bg2','sel_bg2','sel_line') and value:
                items.append(button('',lambda k=key:self.change(lambda:colors.pop(k),True),'trash','flat','Очистить'))
            add(row(*items,gap=4))
        add(button('Стандартные цвета',lambda:self.change(lambda:setattr(self.profile,'colors',Profile().colors),True),'undo'))

    def pick_color(self,key):
        colors = self.profile.colors
        result = QColorDialog.getColor(QColor(colors.get(key,'#FFFFFF')),self,NAMES[key])
        if result.isValid():
            self.change(lambda:colors.update({key:result.name().upper()}),True)
