"""Theme, layout and display panels shared by BSI Studio's tabs."""
from pathlib import Path
import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox, simpledialog, ttk

from PIL import Image, ImageFont, ImageTk

from studio_theme import (DISPLAY, ANIMATIONS, NAMES, SECTIONS, FACES, ROLES, FONTS, CONFIG,
                          Element, Profile, install, rgb)
from studio_font import heading_font, validate_font
from studio_preview import render

BG, PANEL, FG, DIM, GREEN = '#101314', '#1b2022', '#f1f5f4', '#b0babb', '#b8f58f'
INPUT = '#303739'
TAB_NAMES = dict(colors='Палитра', layout='Макет', display='Экран и шрифты')
PRESETS = {
    'Графит': ('#0C0C0C', '#1B1B1B', '#262626', '#F4F4F4', '#EBEBEB', '#414141'),
    'Север': ('#091628', '#132B40', '#193A50', '#F2FAFF', '#84DBFF', '#245071'),
    'Хвоя': ('#0D1812', '#16261A', '#1C3223', '#F4FBE8', '#B8F58F', '#295133'),
    'Вишня': ('#190D14', '#281722', '#371F2A', '#FFF1EF', '#FF91AF', '#692B43'),
}
KIND = dict(text='Текст', box='Плашка', select='Выделение', bar='Шкала', frame='Рамка', label='Метка',
            cover='Обложка', title='Заголовок', part='Индикатор', value='Значение', mark='Значок',
            icon='Иконка', scroll='Прокрутка', chev='Стрелка', row='Высота строки', height='Высота панели')


def label(parent, text, color=DIM, size=13, bold=False):
    return tk.Label(parent, text=text, fg=color, bg=parent['bg'], justify='left', anchor='w',
                    font=('Segoe UI', -size, 'bold' if bold else 'normal'))


def button(parent, text, action, primary=False):
    return tk.Button(parent, text=text, command=action, bg=GREEN if primary else INPUT,
                     fg=BG if primary else FG, activebackground='#dcffca', activeforeground=BG,
                     relief='flat', bd=0, cursor='hand2', font=('Segoe UI', -13, 'bold'), padx=10, pady=6)


def combo(parent, values, index, select, width=15):
    widget = ttk.Combobox(parent, values=list(values), width=width, state='readonly',
                          font=('Segoe UI', -13), height=14)
    widget.current(index)
    widget.bind('<<ComboboxSelected>>', lambda ev: select(widget.current()))
    widget.bind('<MouseWheel>', lambda ev: 'break')
    return widget


def number(parent, value, low, high, action):
    v = tk.StringVar(value=str(value))
    last = value
    def update(*_):
        nonlocal last
        try:
            n = int(v.get())
        except ValueError:
            return
        if low <= n <= high and n != last:
            last = n
            action(n)
    spin = tk.Spinbox(parent, textvariable=v, from_=low, to=high, width=5,
                      bg=INPUT, fg=FG, buttonbackground=DIM, relief='flat', bd=3, insertbackground=FG,
                      font=('Consolas', -14))
    v.trace_add('write', update)
    for evt in ('<Return>', '<FocusOut>'):
        spin.bind(evt, lambda ev: v.set(str(last)))
    return spin


def titled(parent, text, y, x=16):
    label(parent, text, FG, 15, True).place(x=x, y=y)


class Editor(tk.Frame):
    def __init__(self, parent, demo, art, import_images):
        super().__init__(parent, bg=BG, width=972, height=490)
        self.profile = Profile()
        self.demo = demo
        self.art = art
        self.import_images = import_images
        self.section = 'np'
        self.tab = 'colors'
        self.active = None
        self.drag = None
        self.options = tk.Frame(self, bg=PANEL)
        self.options.place(x=686, y=0, width=286, height=490)
        self.left = tk.Frame(self, bg=PANEL)
        self.left.place(x=0, y=0, width=672, height=490)
        self.canvas = tk.Label(self.left, bg=BG, bd=0)
        self.canvas.bind('<Button-1>', self.press)
        self.canvas.bind('<B1-Motion>', self.move)
        self.canvas.bind('<ButtonRelease-1>', self.release)
        self.screen = None
        self.style_vars = []

    def show(self, tab):
        self.tab = tab
        for child in self.left.winfo_children():
            if child != self.canvas:
                child.destroy()
        self.canvas.place_forget()
        for child in self.options.winfo_children():
            child.destroy()
        self.drag = self.active = None
        left = self.left
        button(left, 'Открыть папку…', self.load).place(x=16, y=439)
        button(left, 'Сбросить тему', self.reset).place(x=168, y=439)
        button(left, 'Сохранить оформление…', self.export, True).place(x=438, y=439, width=218)
        if tab == 'display':
            self.settings()
            return
        titles = [SECTIONS[s] for s in SECTIONS if s in self.profile.layout.screens]
        self.sections = [s for s in SECTIONS if s in self.profile.layout.screens]
        if self.section not in self.sections:
            self.section = self.sections[0]
        self.screen = combo(left, titles, self.sections.index(self.section), self.select_screen)
        self.screen.place(x=16, y=13, width=177, height=27)
        note = 'Нажмите на элемент и перетащите его' if tab == 'layout' else 'Макет экрана   /   320 × 170'
        label(left, note).place(x=206, y=16)
        if tab == 'layout':
            actions = tk.Menubutton(left, text='Слои  ▾', bg=INPUT, fg=FG, cursor='hand2',
                                    font=('Segoe UI', -13, 'bold'))
            actions.place(x=543, y=13, width=113, height=28)
            menu = tk.Menu(actions, tearoff=False)
            actions.configure(menu=menu)
            for name, operation in [('Добавить текст…', 'text'), ('Добавить рамку', 'frame'),
                                    ('Добавить плашку', 'box'), ('Дублировать', 'copy'),
                                    ('Изменить надпись…', 'edit'), ('На слой выше', 'up'),
                                    ('На слой ниже', 'down'), ('Удалить', 'delete')]:
                menu.add_command(label=name, command=lambda op=operation: self.layer(op))
        self.canvas.place(x=16, y=53, width=640, height=340)
        self.canvas.configure(cursor='fleur' if tab == 'layout' else 'arrow')
        self.status = label(left, '')
        self.status.place(x=16, y=401, width=640)
        if tab == 'colors':
            self.colors()
        else:
            self.select_screen(self.sections.index(self.section))
        self.draw()

    def draw(self):
        if self.tab == 'display':
            return
        image, self.bounds = render(self.profile, self.section, self.demo, self.art, self.active)
        self.photo = ImageTk.PhotoImage(image)
        self.canvas.configure(image=self.photo)
        note = 'Предпросмотр приблизительный. Цвета плеера округляются до RGB565.'
        if self.active:
            note = self.active.line()[:82]
        self.status.configure(text=note)

    def select_screen(self, index):
        self.section = self.sections[index]
        if self.tab == 'layout':
            self.element(0)
        self.draw()

    def press(self, event):
        if self.tab != 'layout':
            return
        x, y = event.x//2, event.y//2
        for (x1, y1, x2, y2), e in reversed(self.bounds):
            if x1 <= x <= x2 and y1 <= y <= y2:
                self.element(next(i for i, item in enumerate(self.profile.layout.screens[self.section]) if item is e))
                if len(e.nums) >= 2:
                    self.drag = x, y, *e.rect()
                return

    def move(self, event):
        if not self.drag:
            return
        x, y, left, top, w, h = self.drag
        self.active.nums[:2] = [min(320-max(w, 1), max(0, left+event.x//2-x)),
                                min(170-max(h, 1), max(0, top+event.y//2-y))]
        self.draw()

    def release(self, event):
        if self.drag:
            self.drag = None
            self.element(self.index)

    def layer(self, action):
        screen, item = self.section, self.active
        layout = self.profile.layout
        items = layout.screens[screen]
        before = items[:]
        index = self.index
        def locate(obj):
            return next(i for i, line in enumerate(layout.lines) if line is obj)
        if action in ('text', 'edit'):
            if screen in ('list', 'header') or (action == 'edit' and 'text' not in item.attrs):
                messagebox.showinfo('Надпись', 'Для надписи выберите статический текст на экране с полем text.')
                return
            value = simpledialog.askstring('Надпись', 'Текст на экране', parent=self,
                                           initialvalue=item.attrs['text'].strip('"') if action == 'edit' else '')
            if not value:
                return
            if '"' in value or not value.isprintable():
                messagebox.showerror('Надпись', 'Уберите двойные кавычки и управляющие символы.')
                return
            new = Element.parse(item.line()) if action == 'edit' else Element.parse('text 20 60 160 font=gothic')
            new.attrs['text'] = f'"{value}"'
        elif action in ('box', 'frame'):
            new = Element.parse(f'{action} 8 4 80 14 color=accent')
        elif action == 'copy':
            if item.kind in ('row', 'height', 'title', 'part', 'scroll', 'cover'):
                messagebox.showinfo('Слои', 'Этот элемент задаётся один раз.')
                return
            new = Element.parse(item.line())
        if action == 'delete':
            if len(items) == 1 or not messagebox.askyesno('Удалить слой', item.line() + '?'):
                return
            items.pop(index)
            index = min(index, len(items)-1)
        elif action in ('up', 'down'):
            dest = index + (1 if action == 'up' else -1)
            if not 0 <= dest < len(items):
                return
            items[index], items[dest] = items[dest], items[index]
            index = dest
        elif action == 'edit':
            items[index] = new
        else:
            index += 1
            items.insert(index, new)
        try:
            layout.encode()
        except ValueError as exc:
            items[:] = before
            messagebox.showerror('Слои', str(exc))
            return
        # Preserve comments, other sections and the actual drawing order.
        positions = [locate(e) for e in before]
        for i, e in zip(positions, items):
            layout.lines[i] = e
        if len(items) > len(before):
            layout.lines.insert(positions[-1]+1, items[-1])
        elif len(items) < len(before):
            layout.lines.pop(positions[-1])
        self.element(index)

    def element(self, index):
        parent = self.options
        for widget in parent.winfo_children():
            widget.destroy()
        elements = self.profile.layout.screens[self.section]
        self.index = index
        self.active = e = elements[index]
        titles = []
        for i, item in enumerate(elements, 1):
            name = item.part or item.attrs.get('field') or item.attrs.get('kind') or item.attrs.get('text', '')
            titles.append(f'{i:02}   {KIND.get(item.kind, item.kind)}  {name}')
        titled(parent, 'Элемент', 13)
        combo(parent, titles, index, self.element).place(x=16, y=44, width=254, height=27)
        pos = 84
        if e.kind not in ('row', 'height'):
            visible = tk.BooleanVar(value=not e.hidden)
            def toggle():
                e.hidden = not visible.get()
                self.draw()
            tk.Checkbutton(parent, text='Показать', variable=visible, command=toggle, bg=PANEL,
                           activebackground=PANEL, fg=FG, activeforeground=GREEN, selectcolor=BG,
                           font=('Segoe UI', -13)).place(x=12, y=pos)
            pos += 35
        def put(key, value):
            if isinstance(key, int):
                e.nums[key] = value
            elif value == '—':
                e.attrs.pop(key, None)
            else:
                e.attrs[key] = str(value)
            self.draw()
        values = [('X', 0, 0, 319), ('Y', 1, 0, 169), ('Ширина', 2, 1, 320), ('Высота', 3, 1, 170)][:len(e.nums)]
        if e.kind in ('row', 'height'):
            lo, hi = (20, 32) if e.kind == 'height' else (18, 42) if self.section == 'list' else (10, 60)
            values = [('Высота', 0, lo, hi)]
        if e.kind == 'cover':
            values[2] = ('Размер', 2, 24, 170)
        if e.kind == 'title':
            values = [('X', 'x', 0, 319), ('Y', 'y', 1, 32), ('X иконки', 'ix', 0, 319), ('Y иконки', 'iy', 0, 32)]
        if e.kind == 'part':
            values = [('Отступ', 'gap', 0, 64), ('Y', 'y', 1, 32)]
        for i, (title, key, low, high) in enumerate(values):
            value = e.nums[key] if isinstance(key, int) else int(e.attrs.get(key, 14 if key == 'y' else 0))
            x, y = 16+i%2*130, pos+i//2*58
            label(parent, title).place(x=x, y=y)
            number(parent, value, low, high, lambda n, k=key: put(k, n)).place(x=x, y=y+22, width=119)
        pos += 58*((len(values)+1)//2)+6
        options = []
        if e.kind not in ('height', 'row'):
            options.append(('Цвет', 'color', ROLES))
        if e.kind in ('text', 'title', 'part', 'value', 'label'):
            options.append(('Шрифт', 'font', FACES))
        if e.kind == 'text':
            options.append(('Положение', 'align', ('l', 'c', 'r')))
            if self.section == 'np' and 'field' in e.attrs:
                options.append(('Данные', 'field', ('title','artist','album','year','queue','elapsed','remaining',
                                                      'total','kbps','facts','next','codec','format')))
        if e.kind == 'cover':
            options.extend([('Оттенок', 'tint', ('gray', '1')), ('Пауза', 'pause', ('1', '0'))])
        if e.kind == 'bar':
            options.append(('Дорожка', 'track', ROLES))
            if self.section == 'np':
                options.append(('Стиль', 'style', ('steps', 'line', 'outline')))
        if e.kind == 'label':
            options.append(('Жирный', 'bold', FACES))
        if e.kind in ('value', 'label', 'mark', 'chev', 'title'):
            options.append(('Выбор', 'on', ROLES))
        for title, key, choices in options:
            opts = ('—', *choices)
            current = e.attrs.get(key, '—')
            labels = {'l': 'Слева', 'r': 'Справа', 'c': 'Центр', '1': 'Тема', 'gray': 'Моно',
                      '—': 'Цветная' if key == 'tint' else 'По умолчанию'}
            if key == 'pause':
                labels.update({'1': 'Вкл.', '0': 'Выкл.'})
            label(parent, title).place(x=16, y=pos+3)
            combo(parent, [labels.get(v, v) for v in opts], opts.index(current) if current in opts else 0,
                  lambda i, k=key, vs=opts: put(k, vs[i])).place(x=104, y=pos, width=165, height=26)
            pos += 35
        if e.kind == 'cover':
            label(parent, 'Для персонажа нужен размер 92 × 92.').place(x=14, y=pos)
        button(parent, 'Вернуть исходный экран', self.restore_screen).place(x=16, y=439, width=254)
        self.draw()

    def restore_screen(self):
        original = Profile().layout
        current = self.profile.layout
        lines = current.lines
        start = next(i for i, x in enumerate(lines) if isinstance(x, str) and x.startswith('['+self.section+']'))
        end = next((i for i in range(start+1, len(lines)) if isinstance(lines[i], str)
                    and lines[i].startswith('[')), len(lines))
        current.screens[self.section] = original.screens[self.section]
        lines[start+1:end] = [*current.screens[self.section], '']
        self.element(0)

    def colors(self):
        parent = self.options
        titled(parent, 'Цвета Gothic', 13)
        for i, (name, values) in enumerate(PRESETS.items()):
            def preset(v=values):
                for key, val in zip(('background','background2','surface','text','accent','sel_bg'), v):
                    self.profile.colors[key] = val
                self.profile.colors['header_bg'] = v[0]
                self.profile.colors['header_bg2'] = self.profile.colors['sel_bg2'] = v[1]
                self.draw()
                self.colors_refresh()
            button(parent, name, preset).place(x=16+i%2*130, y=45+i//2*36, width=124, height=31)
        self.list = tk.Listbox(parent, bg=BG, fg=FG, selectbackground=GREEN, selectforeground=BG, bd=0,
                               highlightthickness=0, activestyle='none', font=('Segoe UI', -13), exportselection=False)
        self.list.place(x=16, y=125, width=235, height=218)
        scroll = ttk.Scrollbar(parent, orient='vertical', command=self.list.yview)
        scroll.place(x=251, y=125, width=18, height=218)
        self.list.configure(yscrollcommand=scroll.set)
        self.list.bind('<<ListboxSelect>>', lambda ev: self.select_color())
        self.list.bind('<Double-Button-1>', lambda ev: self.choose_color())
        self.swatch = button(parent, 'Выбрать', self.choose_color)
        self.swatch.place(x=16, y=352, width=108, height=31)
        self.hex = tk.Entry(parent, bg=INPUT, fg=FG, font=('Consolas', -14), bd=0, insertbackground=FG)
        self.hex.place(x=131, y=352, width=82, height=31)
        self.hex.bind('<Return>', lambda ev: self.change_color(self.hex.get()))
        button(parent, 'OK', lambda: self.change_color(self.hex.get())).place(x=219, y=352, width=50, height=31)
        label(parent, 'Градиент').place(x=16, y=386)
        self.gradients = {}
        for i, (key, title) in enumerate([('background2', 'Фон'), ('header_bg2', 'Заголовок')]):
            var = tk.BooleanVar(value=key in self.profile.colors)
            self.gradients[key] = var
            def toggle(k=key, v=var):
                if v.get():
                    self.profile.colors[k] = Profile().colors[k]
                else:
                    self.profile.colors.pop(k, None)
                self.colors_refresh()
                self.draw()
            tk.Checkbutton(parent, text=title, variable=var, command=toggle, bg=PANEL, fg=FG,
                           selectcolor=BG, activebackground=PANEL, activeforeground=GREEN,
                           font=('Segoe UI', -13)).place(x=12+i*115, y=408)
        styles = ('flat', 'gradient', 'outline')
        def style(i):
            if i == 1:
                self.profile.colors.setdefault('sel_bg2', self.profile.colors['surface'])
            self.profile.colors.update(sel_style=styles[i])
            self.draw()
        label(parent, 'Выделение').place(x=16, y=451)
        default = 'gradient' if 'sel_bg2' in self.profile.colors else 'flat'
        combo(parent, ['Сплошное', 'Градиент', 'Контур'], styles.index(self.profile.colors.get('sel_style', default)),
              style).place(x=115, y=448, width=154, height=26)
        self.colors_refresh()

    def colors_refresh(self):
        for key, var in self.gradients.items():
            var.set(key in self.profile.colors)
        i = (self.list.curselection() or [0])[0]
        self.list.delete(0, 'end')
        for k, title in NAMES.items():
            value = self.profile.colors.get(k, self.profile.colors['accent'])
            self.list.insert('end', '  '+title+'    '+value)
            self.list.itemconfig('end', bg=value, fg='#101314' if Image.new('RGB',(1,1),value).convert('L').getpixel((0,0)) > 130 else FG)
        self.list.selection_set(i)
        self.list.see(i)
        self.select_color()

    def select_color(self):
        if not self.list.curselection():
            return
        self.key = list(NAMES)[self.list.curselection()[0]]
        v = self.profile.colors.get(self.key, self.profile.colors['accent'])
        self.hex.delete(0, 'end')
        self.hex.insert(0, v)
        self.swatch.configure(bg=v, fg=self.list.itemcget(self.list.curselection()[0], 'fg'))

    def choose_color(self):
        value = colorchooser.askcolor(self.profile.colors.get(self.key, '#FFFFFF'))[1]
        if value:
            self.change_color(value)

    def change_color(self, value):
        try:
            self.profile.colors[self.key] = rgb(value.strip())
        except ValueError:
            messagebox.showerror('Цвет', 'Введите цвет вида #B8F58F.')
            return
        self.colors_refresh()
        self.draw()

    def settings(self):
        left, right = self.left, self.options
        for x, title, opts in [(16, 'Экран и кнопки', DISPLAY), (345, 'Анимация и обложки', ANIMATIONS)]:
            titled(left, title, 13, x)
            for i, (key, (name, choices)) in enumerate(opts.items()):
                y = 48+36*i
                label(left, name).place(x=x, y=y+3)
                keys = [None, *choices]
                def pick(j, k=key, values=keys):
                    if j:
                        self.profile.settings[k] = values[j]
                    else:
                        self.profile.settings.pop(k, None)
                combo(left, ['Не менять', *choices.values()], keys.index(self.profile.settings.get(key)),
                      pick).place(x=x+147, y=y, width=158, height=26)
        titled(left, 'Обложка на главной', 266, 345)
        for i, k in enumerate(('x', 'y')):
            label(left, k.upper()).place(x=345+i*157, y=302)
            def change(n, key=k):
                if n != getattr(self.profile.style, key):
                    setattr(self.profile.style, key, n)
                    self.profile.style_coords.add(key)
            number(left, getattr(self.profile.style, k), 0, (288,138)[i], change).place(x=370+i*157, y=300, width=110)
        self.style_vars = []
        for i, title in enumerate(('Скрыть логотип BSI на заставке', 'Скрыть миниатюру на главной',
                                   'Цветная миниатюра', 'Фон Gothic.RGB вместо HOME.BSM')):
            bit = 1 << i
            var = tk.BooleanVar(value=bool(self.profile.style.flags & bit))
            self.style_vars.append(var)
            def toggle(b=bit, v=var):
                self.profile.style.flags = (self.profile.style.flags & ~b) | (b if v.get() else 0)
                self.profile.style_mask |= b
            tk.Checkbutton(left, text=title, variable=var, command=toggle, bg=PANEL, fg=FG,
                           selectcolor=BG, activebackground=PANEL, activeforeground=GREEN,
                           font=('Segoe UI', -13)).place(x=340, y=329+24*i)
        label(left, '«Не менять» сохраняет значение на плеере.\nВыбор телефона и параметры миниатюры\nтребуют новой прошивки.').place(x=16, y=378)
        titled(right, 'Шрифты Gothic', 13)
        label(right, 'Заголовки • TTF / OTF / BIN\nНужны латиница и кириллица.').place(x=16, y=49)
        self.font_size = 13
        label(right, 'Размер, пикс.').place(x=16, y=104)
        number(right, self.font_size, 9, 16, lambda n: setattr(self, 'font_size', n)).place(x=148, y=101, width=120)
        for i, name in enumerate(FONTS):
            y = 145 + i*157
            if i:
                label(right, 'Символы и теги • CJK.BIN').place(x=16, y=y-37)
            button(right, 'Открыть '+name+'…' if i else 'Подготовить заголовки…',
                   lambda n=name: self.font(n)).place(x=16, y=y, width=252)
            if name in self.profile.fonts:
                label(right, f'{name}   ·   {len(self.profile.fonts[name])//1024} КБ', GREEN).place(x=16, y=y+38)
                def discard(n=name):
                    self.profile.fonts.pop(n)
                    if n == 'GOTHIC.BIN':
                        self.profile.heading = None
                    self.show('display')
                button(right, 'Не экспортировать', discard).place(x=16, y=y+64)
            else:
                label(right, 'Сохранить шрифт плеера').place(x=16, y=y+38)
        label(right, 'Размер применяется при открытии\nTTF или OTF. Изменения шрифтов\nвидны после перезагрузки.').place(x=16, y=414)

    def font(self, name):
        files = '*.bin' if name == 'CJK.BIN' else '*.ttf *.otf *.bin'
        path = filedialog.askopenfilename(filetypes=[('Шрифт', files)])
        if not path:
            return
        try:
            p = Path(path)
            face = None
            if p.suffix.lower() == '.bin':
                with p.open('rb') as f:
                    data = validate_font(f.read(8*1024*1024), name)
            else:
                data = heading_font(p, self.font_size)
                face = ImageFont.truetype(path, self.font_size)
            if name == 'GOTHIC.BIN':
                self.profile.heading = face
            self.profile.fonts[name] = data
            self.show('display')
        except Exception as exc:
            messagebox.showerror('Ошибка шрифта', f'{exc}\nВыберите другой шрифт или уменьшите размер.')

    def load(self):
        path = filedialog.askdirectory(title='Корень плеера или папка с оформлением Gothic')
        if path:
            try:
                profile = Profile(Path(path))
                profile.layout.encode()
                self.profile = profile
                self.import_images(Path(path))
                self.show(self.tab)
            except (OSError, ValueError) as exc:
                messagebox.showerror('Ошибка импорта', str(exc))

    def reset(self):
        if messagebox.askyesno('Сброс', 'Вернуть базовую палитру и макет Gothic в редакторе?'):
            self.profile = Profile()
            self.profile.preserve_existing = False
            self.show(self.tab)

    def export(self):
        path = filedialog.askdirectory(title='Выберите корень диска или папку на ПК')
        if not path:
            return
        folder = Path(path)
        try:
            data = self.profile.files(folder)
            prompt = 'Применить Gothic и записать файлы?\n\n' + '\n'.join(data)
            if CONFIG in data and not (folder / CONFIG).exists():
                prompt += '\n\nНовый GILB.TXT содержит только выбранные настройки. Не заменяйте им существующий конфиг.'
            if not messagebox.askyesno('Сохранить оформление', prompt+'\n\nЗаменяемые файлы сохранятся в BSI-Backups.'):
                return
            count, backup = install(folder, data)
            messagebox.showinfo('Оформление сохранено', f'Изменено файлов — {count}.\n{folder}' +
                                (f'\nКопия — {backup}' if backup else ''))
        except (OSError, ValueError) as exc:
            messagebox.showerror('Ошибка экспорта', str(exc))
