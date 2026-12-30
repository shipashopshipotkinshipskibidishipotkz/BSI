"""Layer inspector and direct manipulation of the Gothic layout."""
from copy import deepcopy

from PyQt6.QtWidgets import QGridLayout, QInputDialog, QMenu

from studio_theme import Element, FACES, NAMES, Profile, ROLES, SECTIONS
from studio_ui import Toggle, button, choice, label, line, number, row


KIND = dict(text='Текст', box='Плашка', select='Выделение', bar='Шкала', frame='Рамка', label='Метка',
            cover='Обложка', title='Заголовок', part='Индикатор', value='Значение', mark='Значок',
            icon='Иконка', scroll='Прокрутка', chev='Стрелка', row='Высота строки', height='Высота панели',
            recent='Миниатюра', badge='Метка качества')
FIELDS = dict(title='Трек', artist='Исполнитель', album='Альбом', year='Год', queue='Номер в очереди',
              elapsed='Прошло', remaining='Осталось', total='Длительность', kbps='Битрейт',
              facts='Аудиоформат', next='Следующий трек', codec='Кодек', format='Разрядность и частота',
              progress='Прогресс', level='Уровень', clock='Часы', date='Дата', battery='Батарея',
              song='Трек и исполнитель', percent='Заряд в процентах', volume='Громкость', play='Позиция',
              output='Выход', lock='Блокировка', line1='Первая строка', line2='Вторая строка',
              lyric='Строка песни', nolyrics='Нет текста', upnext='Следующий трек', upnum='Номер',
              endqueue='Конец очереди', label='Название', value='Значение', note='Подсказка',
              min='Минимум', max='Максимум', spectrum='Спектр', eq='Эквалайзер', band='Частота',
              entry='Ввод', hint='Подсказка', letter='Буква')
SOURCES = dict(np='title artist album year queue elapsed remaining total kbps facts next codec format',
               idle='clock date battery song title artist elapsed', spectrum='title artist album',
               question='line1 line2', slider='label value min max note', info='label value',
               lyrics='lyric nolyrics title artist album song', next='upnum upnext endqueue title artist album song')
UNIQUE = ('row', 'height', 'title', 'part', 'scroll', 'cover', 'recent')
COLORS = {key: NAMES.get(key, {'tone': 'Тон', 'panel': 'Панель'}.get(key, key)) for key in ROLES}
FONTS = {f: f.upper() if f != 'gothic' else 'Gothic' for f in FACES}


def _title(e):
    name = e.part or e.attrs.get('field') or e.attrs.get('kind') or e.attrs.get('text', '')
    title = KIND.get(e.kind, e.kind)
    if name:
        title += ' · ' + FIELDS.get(name, name)
    return ('Скрыт · ' if e.hidden else '') + title


def _dimensions(e, section, size):
    width, height = size
    if e.kind in ('row', 'height'):
        lo, hi = (20, 32) if e.kind == 'height' else (18, 42) if section == 'list' else (10, 60)
        return [('Высота', 0, lo, hi)]
    if e.kind == 'title':
        return [('X', 'x', 0, width-1), ('Y', 'y', 1, 32), ('X иконки', 'ix', 0, width-1), ('Y иконки', 'iy', 0, 32)]
    if e.kind == 'part':
        return [('Отступ', 'gap', 0, 64), ('Y', 'y', 1, 32)]
    dims = [('X', 0, -1 if e.kind == 'badge' else 0, width-1), ('Y', 1, 0, height-1),
            ('Ширина', 2, 1, width), ('Высота', 3, 1, height)][:len(e.nums)]
    if e.kind == 'cover':
        dims[2] = ('Размер', 2, 24, 170)
    if e.attrs.get('field') in ('lyric', 'letter', 'upnum', 'upnext'):
        dims.append(('Смещение', 'at', -8, 8))
    return dims


def _options(e, section):
    if e.kind in ('height', 'row', 'recent'):
        return
    if e.kind == 'text' and 'field' in e.attrs and section in SOURCES:
        yield 'Данные', 'field', {key: FIELDS[key] for key in SOURCES[section].split()}
    yield 'Цвет', 'color', COLORS
    if e.kind in ('text', 'title', 'part', 'value', 'label'):
        yield 'Шрифт', 'font', FONTS
    if e.kind == 'text':
        yield 'Положение', 'align', {'l': 'Слева', 'c': 'По центру', 'r': 'Справа'}
    if e.kind == 'cover':
        yield 'Обложка', 'tint', {'gray': 'Чёрно-белая', '1': 'Цвет темы'}
        yield 'Знак паузы', 'pause', {'1': 'Вкл.', '0': 'Выкл.'}
    if e.kind == 'bar':
        yield 'Дорожка', 'track', COLORS
        if section == 'np':
            yield 'Стиль', 'style', {'steps': 'Ступени', 'line': 'Линия', 'outline': 'Контур'}
    if e.kind == 'label':
        yield 'Жирный', 'bold', FONTS
    if e.kind in ('value', 'label', 'mark', 'chev', 'title'):
        yield 'Выбор', 'on', COLORS


class LayerEditor:
    _drag = None

    @property
    def active(self):
        if self.page == 'layers':
            items = self.profile.layout.screens.get(self.section, [])
            if 0 <= self.index < len(items):
                return items[self.index]
        return None

    def element(self, index):
        self.index = index
        self.rebuild()
        self.draw()

    def layers_page(self, box):
        items = self.profile.layout.screens.get(self.section)
        if not items:
            box.addWidget(label('В этом макете нет выбранного экрана.', 'sub', True))
            box.addWidget(choice({k: SECTIONS[k] for k in self.profile.layout.screens}, None, self.select_screen))
            return
        self.index = max(0, min(self.index, len(items)-1))
        e = items[self.index]
        titles = {i: f'{i+1:02}   {_title(item)}' for i, item in enumerate(items)}
        box.addWidget(row(label(SECTIONS[self.section].upper(), 'cap'), None,
                          label(f'Слой {self.index+1} из {len(items)}', 'sub')))
        box.addWidget(choice(titles, self.index, self.element))

        add = button('Добавить', lambda: None, 'plus')
        menu = QMenu(add)
        if self.section not in ('list', 'header'):
            menu.addAction('Надпись…', lambda: self.layer('text'))
        if self.section in SOURCES:
            menu.addAction('Текст из данных', lambda: self.layer('field'))
        menu.addAction('Рамка', lambda: self.layer('frame'))
        menu.addAction('Плашка', lambda: self.layer('box'))
        if self.section == 'np' and not any(i.kind == 'cover' for i in items):
            menu.addAction('Обложка', lambda: self.layer('cover'))
        add.setMenu(menu)
        duplicate = button('', lambda: self.layer('copy'), 'copy', tip='Дублировать слой')
        duplicate.setEnabled(e.kind not in UNIQUE)
        delete = button('', lambda: self.layer('delete'), 'trash', tip='Удалить слой')
        delete.setEnabled(len(items) > 1 and e.kind != 'recent')
        order = []
        for action, glyph, hint, enabled in (('up', '↑', 'На слой выше', self.index < len(items)-1),
                                              ('down', '↓', 'На слой ниже', self.index > 0)):
            move = button(glyph, lambda op=action: self.layer(op), tip=hint)
            move.setFixedSize(34, 34)
            move.setStyleSheet('font-size:18px;padding:2px')
            move.setEnabled(enabled)
            order.append(move)
        box.addWidget(row(add, duplicate, *order, delete, gap=5))
        if e.kind not in ('row', 'height', 'recent'):
            show = Toggle(not e.hidden, lambda value: self.change(lambda: setattr(e, 'hidden', not value), True))
            show.setAccessibleName('Показывать слой')
            box.addWidget(row(label('Показывать слой'), None, show))
        if 'text' in e.attrs:
            box.addWidget(button('Изменить надпись', lambda: self.layer('edit'), 'edit'))
        box.addWidget(line())
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        for i, (title, key, low, high) in enumerate(_dimensions(e, self.section, self.profile.size)):
            value = e.nums[key] if isinstance(key, int) else int(e.attrs.get(key, 14 if key == 'y' else 0))
            spin = number(low, high, value, lambda n, k=key: self._set_layer(k, n))
            spin.setAccessibleName(title)
            grid.addWidget(label(title, 'sub'), i//2*2, i%2)
            grid.addWidget(spin, i//2*2 + 1, i%2)
        box.addLayout(grid)
        if e.kind == 'cover':
            box.addWidget(label('Для своего фото или GIF нужен размер 92 × 92.', 'sub', True))
        for title, key, choices in _options(e, self.section):
            if key == 'tint' and self.profile.style.flags & 16:
                # This setting only affects album art, never a custom image.
                continue
            if key != 'field':
                choices = {None: 'Цветная' if key == 'tint' else 'По умолчанию', **choices}
            control = choice(choices, e.attrs.get(key), lambda v, k=key: self._set_layer(k, v))
            control.setAccessibleName(title)
            caption = label(title)
            caption.setFixedWidth(88)
            box.addWidget(row(caption, control))
        box.addWidget(line())
        box.addWidget(button('Сбросить этот экран', self.restore_screen, 'undo', 'flat'))

    def _set_layer(self, key, value):
        e = self.active
        def update():
            if isinstance(key, int):
                e.nums[key] = value
            elif value is None:
                e.attrs.pop(key, None)
            else:
                e.attrs[key] = str(value)
        self.change(update, refresh=key == 'field')
        try:
            e.validate(self.section, self.profile.size)
        except ValueError as exc:
            self.note(str(exc))

    def constrained_position(self, element, x, y):
        width, height = self.profile.size
        if self.section == 'spectrum' and element.kind == 'bar':
            height = 270 if self.profile.portrait else 138
        _, _, w, h = element.rect()
        left = -1 if element.kind == 'badge' else 0
        return [max(left, min(width-max(1,w), x)), max(0, min(height-max(1,h), y))]

    def nudge(self, dx, dy):
        e = self.active
        if not e or e.hidden or len(e.nums) < 2 or self._drag or self.comparing:
            return
        pos = self.constrained_position(e, e.nums[0]+dx, e.nums[1]+dy)
        if pos != e.nums[:2]:
            def move():
                e.nums[:2] = pos
            self.change(move, refresh=True)

    def pointer(self, kind, x, y):
        if self.page != 'layers' or getattr(self, 'comparing', False):
            self._drag = None
            return
        if kind == 'press':
            self._drag = None
            for (x1, y1, x2, y2), e in reversed(self.bounds):
                if x1 <= x <= x2 and y1 <= y <= y2:
                    items = self.profile.layout.screens[self.section]
                    self.element(next(i for i, item in enumerate(items) if item is e))
                    if len(e.nums) >= 2:
                        self._drag = e, x, y, e.rect()
                    break
        elif self._drag and self.active is self._drag[0]:
            e, x0, y0, (left, top, _, _) = self._drag
            pos = self.constrained_position(e, left+x-x0, top+y-y0)
            if kind == 'move':
                e.nums[:2] = pos
                self.draw()
            elif kind == 'release':
                # Preview is transient. One complete drag is a single undo step.
                self._drag = None
                e.nums[:2] = [left, top]
                if pos != [left, top]:
                    def commit():
                        e.nums[:2] = pos
                    self.change(commit, refresh=True)
                else:
                    self.draw()

    def layer(self, action):
        e = self.active
        if not e:
            return
        layout = self.profile.layout
        items = layout.screens[self.section]
        new = None
        text_layer = 'text 8 60 154 font=gothic' if self.profile.portrait else 'text 20 60 160 font=gothic'
        if action in ('text', 'edit'):
            initial = e.attrs['text'].strip('"') if action == 'edit' else ''
            value, ok = QInputDialog.getText(self, 'Надпись', 'Текст на экране', text=initial)
            if not ok or not value:
                return
            if '"' in value or not value.isprintable():
                self.note('Уберите двойные кавычки и управляющие символы.')
                return
            new = deepcopy(e) if action == 'edit' else Element.parse(text_layer)
            new.attrs['text'] = f'"{value}"'
        elif action == 'field':
            new = Element.parse(text_layer + ' field=' + SOURCES[self.section].split()[0])
        elif action == 'cover':
            new = Element.parse('cover 22 42 92 noart=solid color=accent pause=1')
        elif action in ('box', 'frame'):
            new = Element.parse(f'{action} 8 4 80 14 color=accent')
        elif action == 'copy':
            if e.kind in UNIQUE:
                return
            new = deepcopy(e)
        elif action == 'delete':
            if len(items) == 1 or not self.confirm('Удалить слой', f'Удалить «{_title(e)}»?'):
                return
        elif action in ('up', 'down'):
            dest = self.index + (1 if action == 'up' else -1)
            if not 0 <= dest < len(items):
                return
        else:
            return

        def apply():
            # Keep the original comments and any unrecognized lines between known elements.
            index = self.index
            lines = layout.lines
            pos = next(i for i, item in enumerate(lines) if item is e)
            if action == 'delete':
                items.pop(index)
                lines.pop(pos)
                self.index = min(index, len(items)-1)
            elif action in ('up', 'down'):
                other = next(i for i, item in enumerate(lines) if item is items[dest])
                items[index], items[dest] = items[dest], items[index]
                lines[pos], lines[other] = lines[other], lines[pos]
                self.index = dest
            elif action == 'edit':
                items[index] = lines[pos] = new
            else:
                items.insert(index+1, new)
                lines.insert(pos+1, new)
                self.index = index+1
        self.change(apply, refresh=True)

    def restore_screen(self):
        if not self.confirm('Сбросить экран', f'Вернуть исходный макет «{SECTIONS[self.section]}»?'):
            return
        def reset():
            current = self.profile.layout
            lines = current.lines
            start = next(i for i, x in enumerate(lines) if isinstance(x, str) and x.startswith(f'[{self.section}]'))
            end = next((i for i in range(start+1, len(lines)) if isinstance(lines[i], str)
                        and lines[i].startswith('[')), len(lines))
            defaults = Profile()
            defaults.portrait = self.profile.portrait
            current.screens[self.section] = defaults.layout.screens[self.section]
            lines[start+1:end] = [*current.screens[self.section], '']
            self.index = 0
        self.change(reset, refresh=True)
