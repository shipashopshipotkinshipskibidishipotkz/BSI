"""Read and write the text files used by Gothic. No external firmware tools required."""
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import re
import struct
from tempfile import NamedTemporaryFile

from studio_font import validate_font

ASSETS = Path(__file__).resolve().parent
THEME = 'GILB/THEMES/Gothic.txt'
LAYOUT = 'GILB/LAYOUTS/Gothic.txt'
PORTRAIT = 'GILB/PORTRAIT.TXT'
WIDE = (320, 170)
TALL = (170, 320)
MOTION = 'BSI/SETTINGS.TXT'
CONFIG = 'GILB.TXT'
LOOK = 'GILB/LOOK.TXT'
STYLE = 'BSI/STYLE.BIN'
PHOTO = 'GILB/PHOTOS/Gothic.RGB'
FONTS = ('GOTHIC.BIN', 'CJK.BIN')
# firmware/services/config.c reads at most sizeof(text) - 1 bytes.
LIMITS = {CONFIG: 1023, LOOK: 255, MOTION: 255, THEME: 1023, LAYOUT: 64*1024, PORTRAIT: 64*1024}
ON = {'on': 'Вкл.', 'off': 'Выкл.'}
SPEED = {'slow': 'Медленно', 'normal': 'Обычно', 'fast': 'Быстро'}
DISPLAY = {
    'brightness': ('Яркость', {str(i): str(i) for i in range(1, 9)}),
    'screen_off': ('Гашение экрана', {'10': '10 сек', '30': '30 сек', '60': '1 мин', '300': '5 мин', 'never': 'Никогда'}),
    'clock': ('Часы', {'12': '12 часов', '24': '24 часа', 'off': 'Скрыть'}),
    'idle': ('Главная', ON),
    'tab_animation': ('Переходы', ON),
    'album_grid': ('Альбомы', {'year': 'По году', 'name': 'По имени'}),
    'tags': ('Название трека', {'on': 'Из тегов', 'off': 'Имя файла'}),
    'strip': ('Отладочная строка', ON),
    'usb': ('Подключение USB', {'ask': 'Спросить', 'disk': 'USB-диск', 'dac': 'USB DAC',
                             'mobile': 'Телефон', 'charge': 'Зарядка'}),
}
ANIMATIONS = {
    'language': ('Язык меню', {'ru': 'Русский', 'en': 'English'}),
    'portrait': ('Ориентация', {'off': 'Горизонтально', 'on': 'Вертикально'}),
    'palette': ('Цвета обложки', ON),
    'scroll': ('Бегущая строка', ON),
    'text_speed': ('Скорость текста', SPEED),
    'home': ('Анимация фона', ON),
    'character': ('Движение GIF', ON),
    'anim_speed': ('Скорость анимации', SPEED),
    'embedded_art': ('Обложки из тегов', ON),
}
SECTIONS = dict(idle='Главная', np='Плеер', list='Списки', header='Заголовок', lyrics='Текст песни',
                next='Очередь', spectrum='Спектр', question='Диалог', slider='Регулятор',
                info='Информация', eq='Эквалайзер', rename='Ввод имени')
NAMES = dict(background='Фон', background2='Градиент фона', surface='Подложка', text='Текст',
             text_dim='Подпись', accent='Акцент', danger='Ошибка', success='Успех',
             header_bg='Верхняя панель', header_bg2='Градиент панели', divider='Разделитель',
             text_off='Неактивный текст', on_accent='На акценте', sel_bg='Выделение',
             sel_bg2='Градиент выбора', sel_text='Текст выбора', value='Значение',
             keybar_bg='Фон подсказок', key_text='Клавиша', key_hold='Удержание',
             key_press='Нажатие', bar_track='Дорожка', bar_fill='Заполнение',
             badge_bg='Фон метки', badge_text='Метка', hires='Hi-Res', warn='Предупреждение',
             scroll='Прокрутка', sel_line='Контур выбора')
FACES = ('s8', 'b13', 'm13', 't17', 'd28', 'px', 'gothic')
ROLES = ('text', 'text_dim', 'text_off', 'accent', 'on_accent', 'background', 'surface', 'divider',
         'sel_bg', 'sel_text', 'bar_fill', 'bar_track', 'badge_bg', 'badge_text', 'hires', 'danger',
         'success', 'warn', 'value', 'scroll', 'panel', 'tone')
ARITY = dict(text=3, cover=3, box=4, frame=4, bar=4, badge=2, mark=2, label=3, value=3,
             chev=2, select=4, scroll=1, part=0, title=0, icon=2, recent=2, row=1, height=1)
HIDDEN = '#studio-hide '


def read_text(folder, name, fallback=''):
    p = folder / name
    if not p.exists():
        return fallback
    with p.open('rb') as f:
        data = f.read(LIMITS[name]+1)
    if len(data) > LIMITS[name] or b'\0' in data:
        raise ValueError(f'{name} превышает лимит {LIMITS[name]} байт или содержит нулевые байты.')
    return data.decode('utf-8-sig')


def merge(text, updates):
    """Update known settings only. Preserve comments, playback state and unknown keys."""
    lines = text.splitlines()
    result = [s for s in lines if s.partition('=')[0] not in updates]
    result += [f'{k}={v}' for k, v in updates.items()]
    return ('\n'.join(result) + '\n').encode()


def rgb(value):
    if re.fullmatch('#[0-9A-Fa-f]{6}', value):
        return value.upper()
    n = int(value, 16 if value.lower().startswith('0x') else 10)
    if not 0 <= n <= 65535:
        raise ValueError('Цвет вне диапазона RGB565')
    return '#%02X%02X%02X' % ((n>>11)*255//31, ((n>>5)&63)*255//63, (n&31)*255//31)


def rgb565(value):
    n = int(value[1:], 16)
    return ((n>>19)<<11) | ((n>>10 & 63)<<5) | (n>>3 & 31)


def palette(text):
    result = {}
    aliases = dict(bg='background', glass='background', ink='text', highlight='sel_bg', ok='success')
    for line in text.splitlines():
        k, _, v = line.partition('=')
        k = k.strip().lower()
        k = aliases.get(k, k)
        if k in NAMES:
            result[k] = rgb(v.strip())
        elif k in ('spacing', 'radius') and 0 <= int(v) <= 64:
            result[k] = str(int(v))
        elif k == 'sel_style' and v.strip() in ('flat', 'gradient', 'outline'):
            result[k] = v.strip()
    return result


@dataclass
class Element:
    kind: str
    nums: list
    attrs: dict
    part: str = ''
    hidden: bool = False
    note: str = ''

    @classmethod
    def parse(cls, line):
        hidden = line.startswith(HIDDEN)
        body = line.removeprefix(HIDDEN).strip()
        kind = (body.split() or [''])[0]
        if kind not in ARITY:
            return None
        # The firmware's lexer accepts quoted labels, including spaces.
        tokens = re.findall(r'(?:[^\s"]+|"[^"]*")+', body)[1:]
        part = tokens.pop(0) if kind == 'part' and tokens else ''
        nums, attrs, note = [], {}, ''
        for i, t in enumerate(tokens):
            if t.startswith('#'):
                note = ' '.join(tokens[i:])
                break
            key, eq, value = t.partition('=')
            if eq:
                attrs[key] = value
            else:
                nums.append(int(t))
        if len(nums) != ARITY[kind]:
            raise ValueError('Проверьте координаты строки ' + line)
        return cls(kind, nums, attrs, part, hidden, note)

    def line(self):
        parts = [self.kind, self.part, *map(str, self.nums),
                 *(f'{k}={v}' for k, v in self.attrs.items()), self.note]
        return (HIDDEN if self.hidden else '') + ' '.join(filter(None, parts))

    def rect(self):
        if self.kind in ('part', 'title'):
            return int(self.attrs.get('x', 0)), int(self.attrs.get('y', 14)), 0, 0
        x, y, w, h = (self.nums + [0]*4)[:4]
        if self.kind == 'recent':
            return x, y, 32, 32
        return x, y, w, w if self.kind == 'cover' else h

    def validate(self, section, size=WIDE):
        width, height = size
        if self.kind == 'recent' and (section != 'idle' or size != TALL):
            raise ValueError('Миниатюра доступна на вертикальном главном экране')
        if len(self.line().encode()) > 159:
            raise ValueError('Строка длиннее 159 байт')
        for key in ('at', 'gap', 'x', 'y', 'ix', 'iy'):
            if key in self.attrs and not -128 <= int(self.attrs[key]) <= 320:
                raise ValueError('Недопустимый параметр ' + key)
        if self.kind in ('row', 'height'):
            lo, hi = (20, 32) if self.kind == 'height' else (18, 42) if section == 'list' else (10, 60)
            if not lo <= self.nums[0] <= hi:
                raise ValueError(f'Высота должна быть от {lo} до {hi}')
            return
        x, y, w, h = self.rect()
        if not ((-1 if self.kind == 'badge' else 0) <= x < width and 0 <= y < height and
                0 <= w <= width-x and 0 <= h <= height-y):
            raise ValueError(f'Элемент выходит за границы {width} × {height}')
        if len(self.nums) >= 3 and not w or len(self.nums) == 4 and not h:
            raise ValueError('Размер должен быть положительным')
        if self.kind == 'cover' and w < 24:
            raise ValueError('Минимальный размер обложки — 24')
        limit = 270 if size == TALL else 138
        if section == 'spectrum' and self.kind == 'bar' and (w < 72 or h < 16 or y+h > limit):
            raise ValueError(f'Спектр должен быть не меньше 72 × 16 и заканчиваться до строки {limit}')
        if section == 'eq' and self.kind == 'bar' and (w < 100 or h < 24):
            raise ValueError('Эквалайзеру нужно не менее 100 × 24')


class Layout:
    def __init__(self, text, size=WIDE):
        self.size = size
        self.lines = []
        self.screens = {}
        section = None
        for line in text.splitlines():
            if line.startswith('['):
                section = line[1:].partition(']')[0]
                if section in SECTIONS:
                    if section in self.screens:
                        raise ValueError('Раздел повторяется — ' + section)
                    self.screens[section] = []
            e = Element.parse(line) if section in SECTIONS else None
            if e:
                self.screens[section].append(e)
            self.lines.append(e or line)
        if not all(self.screens.values()) or not self.screens:
            raise ValueError('В макете есть пустые разделы или отсутствуют элементы.')

    def encode(self):
        for screen, elements in self.screens.items():
            active = [e for e in elements if not e.hidden and e.kind not in ('row', 'height')]
            text_bytes = sum(len(e.attrs['text'].strip('"').encode()) + 1 for e in active if 'text' in e.attrs)
            if text_bytes > (160 if screen == 'np' else 48):
                raise ValueError('Слишком длинные надписи — ' + SECTIONS[screen])
            if len(active) > dict(np=32, header=12, list=12).get(screen, 16):
                raise ValueError('Слишком много элементов — ' + SECTIONS[screen])
            if not active or screen == 'list' and not any(e.kind == 'label' for e in active):
                raise ValueError('Не оставляйте пустой экран или список без названий.')
            for e in elements:
                try:
                    e.validate(screen, self.size)
                except ValueError as exc:
                    raise ValueError(f'{SECTIONS[screen]} · {e.kind} — {exc}') from exc
        return ('\n'.join(x.line() if isinstance(x, Element) else x for x in self.lines) + '\n').encode()


def replace_bytes(path, data):
    tmp = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile(dir=path.parent, delete=False) as f:
            tmp = Path(f.name)
            f.write(data)
        tmp.replace(path)
    finally:
        if tmp:
            tmp.unlink(missing_ok=True)


def install(folder, files):
    """Back up the changed files as one tree and restore those already written on failure."""
    backup = folder / 'BSI-Backups' / datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    old = {}
    changes = {}
    for name, data in files.items():
        dest = folder / name
        if not dest.resolve().is_relative_to(folder.resolve()):
            raise ValueError('Файл за пределами выбранной папки')
        if dest.exists():
            if dest.stat().st_size > 8*1024*1024:
                raise ValueError('Неожиданный размер ' + name)
            prior = dest.read_bytes()
            if prior == data:
                continue
            old[name] = prior
        changes[name] = data
    for name, data in old.items():
        target = backup / name
        if not target.resolve().is_relative_to(folder.resolve()):
            raise ValueError('Архив за пределами выбранной папки')
        replace_bytes(target, data)
    done = []
    try:
        for name, data in changes.items():
            replace_bytes(folder / name, data)
            done.append(name)
    except OSError:
        for name in reversed(done):
            if name in old:
                replace_bytes(folder / name, old[name])
            else:
                (folder / name).unlink(missing_ok=True)
        raise
    return len(changes), backup if old else None


@dataclass
class Style:
    x: int = 58
    y: int = 112
    flags: int = 0

    @classmethod
    def load(cls, folder):
        p = folder / STYLE
        if not p.exists():
            return cls()
        with p.open('rb') as f:
            data = f.read(9)
        if len(data) != 8 or data[:4] != b'BST1':
            raise ValueError('Неверный формат STYLE.BIN')
        style = cls(*struct.unpack('<4xHBB', data))
        style.encode()
        return style

    def encode(self):
        # Bits 4 and 5 are mutually exclusive (prefer GIF / never show GIF).
        if not (0 <= self.x <= 288 and 0 <= self.y <= 138 and 0 <= self.flags < 48):
            raise ValueError('Проверьте положение миниатюры и параметры STYLE.BIN')
        return struct.pack('<4sHBB', b'BST1', self.x, self.y, self.flags)


class Profile:
    def __init__(self, folder=None):
        self.colors = palette(read_text(ASSETS, THEME))
        self.preserve_existing = folder is None
        self.settings = {}
        self.fonts = {}
        self.heading = None
        self.style = Style.load(folder) if folder else Style()
        self.style_mask = 63 if folder and (folder / STYLE).exists() else 0
        self.style_coords = {'x', 'y'} if self.style_mask else set()
        self.extra = []
        layout = read_text(ASSETS, LAYOUT)
        if folder:
            if not any((folder / f).exists() for f in (THEME, LAYOUT, PORTRAIT, MOTION, CONFIG, STYLE)):
                raise ValueError('Выберите корень диска или папку с оформлением Gothic.')
            text = read_text(folder, THEME)
            imported = palette(text)
            if text:
                # Optional gradient keys are deliberately absent from flat themes.
                for key in ('background2', 'header_bg2', 'sel_bg2'):
                    if key not in imported:
                        self.colors.pop(key, None)
            self.colors.update(imported)
            self.extra = [line for line in text.splitlines() if
                          line.partition('=')[0].strip().lower() not in self.colors]
            layout = read_text(folder, LAYOUT, layout)
            for name, fields in ((MOTION, ANIMATIONS), (CONFIG, DISPLAY)):
                for line in read_text(folder, name).splitlines():
                    key, _, val = line.partition('=')
                    if key == 'screen_off' and val == '0':
                        val = 'never'
                    if key in fields and val in fields[key][1]:
                        self.settings[key] = val
            for name in FONTS:
                path = folder / 'GILB' / name
                if path.exists():
                    with path.open('rb') as f:
                        self.fonts[name] = validate_font(f.read(8*1024*1024), name)
        # A template may omit the device preference entirely. Editing either
        # layout never adds a preference to the template by itself.
        self.portrait = self.settings.get('portrait') == 'on'
        self.landscape = Layout(layout)
        default = read_text(ASSETS, PORTRAIT)
        self.has_vertical = bool(folder and (folder / PORTRAIT).exists())
        self.vertical = Layout(read_text(folder, PORTRAIT) if self.has_vertical else default, TALL)

    @property
    def layout(self):
        return self.vertical if self.portrait else self.landscape

    @property
    def size(self):
        return self.layout.size

    def content(self):
        """Persistent editor values, independent of the selected viewport."""
        return (self.settings, self.colors, self.extra, self.fonts, self.style,
                self.landscape.lines, self.vertical.lines, self.has_vertical)

    def files(self, folder):
        for a, b in [('background', 'text'), ('background', 'accent'), ('danger', 'success'),
                     ('accent', 'on_accent'), ('sel_text', 'sel_bg')]:
            if rgb565(self.colors[a]) == rgb565(self.colors[b]):
                raise ValueError(f'После перевода в RGB565 совпадают цвета «{NAMES[a]}» и «{NAMES[b]}».')
        # Firmware treats sel_bg2 as an implicit gradient. Explicit sel_style must come last.
        ordered = dict(self.colors)
        if 'sel_style' in ordered:
            ordered['sel_style'] = ordered.pop('sel_style')
        data = {THEME: merge('\n'.join(self.extra), ordered), LAYOUT: self.landscape.encode()}
        vertical = self.vertical.encode()
        # Opening a legacy template must leave a custom portrait layout on the player intact.
        if self.has_vertical or vertical != read_text(ASSETS, PORTRAIT).encode():
            data[PORTRAIT] = vertical
        if self.preserve_existing:
            if (folder / THEME).exists() and self.colors == palette(read_text(ASSETS, THEME)):
                del data[THEME]
            if (folder / LAYOUT).exists() and data[LAYOUT] == read_text(ASSETS, LAYOUT).replace('\r\n', '\n').encode():
                del data[LAYOUT]
        for name, values in ((MOTION, ANIMATIONS), (CONFIG, DISPLAY)):
            changes = {k: v for k, v in self.settings.items() if k in values}
            if changes:
                if any(v not in values[k][1] for k, v in changes.items()):
                    raise ValueError('Неверное значение настройки.')
                data[name] = merge(read_text(folder, name), changes)
        for name, font in self.fonts.items():
            data['GILB/' + name] = validate_font(font, name)
        if self.style_coords or self.style_mask:
            dest = Style.load(folder)
            for key in self.style_coords:
                setattr(dest, key, getattr(self.style, key))
            dest.flags = (dest.flags & ~self.style_mask) | (self.style.flags & self.style_mask)
            data[STYLE] = dest.encode()
        data[LOOK] = merge(read_text(folder, LOOK), dict(look='modern', theme='Gothic'))
        for name, limit in LIMITS.items():
            if len(data.get(name, b'')) > limit:
                raise ValueError(f'{name} превышает лимит {limit} байт.')
        return data
