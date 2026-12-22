"""Offline Windows editor for BSI Gothic media."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
import shutil
import tkinter as tk
from tkinter import filedialog, messagebox

from PIL import Image, ImageDraw, ImageFont, ImageTk

from media import SLOTS, read_frames, write_frames
from nocturne import storkyrkan

BG, PANEL, FG, DIM, GREEN = '#101314', '#1b2022', '#f1f5f4', '#b0babb', '#b8f58f'
NAMES = dict(splash='Заставка', home='Главная', character='Персонаж')
ASSETS = Path(__file__).resolve().parent / 'docs/images'
if not ASSETS.exists():
    ASSETS = ASSETS.parent.parent.parent / 'docs/images'
HINT = {
    'splash': 'Логотип BSI добавляет прошивка. Заставка длится до 2,8 с.',
    'home': 'В теме Gothic часы и меню накладываются поверх фона.',
    'character': 'Во время воспроизведения обложка трека имеет приоритет.',
}


def load_media(path, name, light, x, y, fit):
    slot, _, size, _, limit = SLOTS[name]
    native = name == 'character'
    if path.suffix.lower() != '.bsm':
        return read_frames(path, name, native, brightness=light/100,
                           center=(x/100, y/100), contain=fit), native
    with path.open('rb') as stream:
        header = stream.read(8)
        if (len(header) != 8 or header[:5] != b'BSM1' + bytes([slot])
                or not 1 <= header[5] <= limit or header[6] > int(native) or header[7]):
            raise ValueError('Проверьте формат BSM и выбранную вкладку.')
        native = bool(header[6])
        stride = 92*46 if native else size[0]*size[1]//2
        data = stream.read(header[5]*stride+1)
        if len(data) != header[5]*stride:
            raise ValueError('Размер BSM не совпадает с заголовком.')
        return [data[i:i+stride] for i in range(0, len(data), stride)], native


def save_media(folder, name, frames, native):
    folder = folder if folder.name.upper() == 'BSI' else folder / 'BSI'
    folder.mkdir(exist_ok=True)
    file = folder / SLOTS[name][1]
    backup = None
    if file.exists():
        backup = folder / (file.stem + datetime.now().strftime('-%Y%m%d-%H%M%S-%f.bak'))
        shutil.copyfile(file, backup)
    write_frames(name, folder, frames, native)
    return file, backup


def unpack(data, name, native):
    size = (92, 92) if native else SLOTS[name][2]
    raw = bytes(v*17 for b in data for v in (b >> 4, b & 15))
    return Image.frombytes('L', size, raw)


def label(parent, text, size=10, color=FG, bold=False):
    return tk.Label(parent, text=text, bg=parent['bg'], fg=color,
                    font=('Segoe UI', -size*4//3, 'bold' if bold else 'normal'))


def button(parent, text, action, primary=False):
    return tk.Button(parent, text=text, command=action, relief='flat', bd=0, cursor='hand2',
                     font=('Segoe UI', -14, 'bold'), padx=15, pady=9,
                     bg=GREEN if primary else '#303739', fg=BG if primary else FG,
                     activebackground='#dcffca', activeforeground=BG)


class Studio:
    def __init__(self, root):
        self.root = root
        root.title('BSI Studio   /   Echo Mini')
        root.configure(bg=BG, padx=24, pady=20)
        self.pool = ThreadPoolExecutor(1)
        self.pending = self.job = None
        self.sources, self.settings = {}, {}
        self.name = None
        self.playing = True
        self.demo = storkyrkan(0).point(lambda v: min(255, v*17))
        with Image.open(ASSETS/'bsi-player.png') as im:
            self.player = im.convert('L')
        top = tk.Frame(root, bg=BG)
        top.pack(fill='x', pady=(0, 20))
        label(top, 'BSI', 20, GREEN, True).pack(side='left')
        label(top, ' Studio', 20, FG, True).pack(side='left')
        label(top, 'ECHO MINI   /   GOTHIC', 10, DIM, True).pack(side='right')
        tabs = tk.Frame(root, bg=BG)
        tabs.pack(fill='x', pady=(0, 14))
        self.tabs = {}
        for key, title in NAMES.items():
            b = button(tabs, title, lambda k=key: self.switch(k))
            b.pack(side='left', padx=(0, 6))
            self.tabs[key] = b
        body = tk.Frame(root, bg=BG)
        body.pack()
        left = tk.Frame(body, bg=PANEL, padx=16, pady=16)
        left.pack(side='left', fill='y')
        right = tk.Frame(body, bg=PANEL, width=286, height=490)
        right.pack(side='left', padx=(14, 0), fill='y')
        right.pack_propagate(False)
        self.screen = tk.Label(left, bg='black', bd=0)
        self.screen.pack()
        controls = tk.Frame(left, bg=PANEL)
        controls.pack(fill='x', pady=(14, 6))
        self.play = button(controls, 'Пауза', self.toggle)
        self.play.pack(side='left')
        self.counter = label(controls, '', 10, DIM)
        self.counter.pack(side='left', padx=12)
        self.overlay = tk.BooleanVar(value=True)
        self.check(controls, 'Макет интерфейса', self.overlay, self.draw).pack(side='right')
        self.hint = label(left, '', 11)
        self.hint.pack(anchor='w', pady=(12, 0))
        self.info = label(left, '', 10, DIM)
        self.info.pack(anchor='w', pady=(6, 0))
        self.file = label(right, '', 11, FG, True)
        self.file.pack(pady=(18, 8))
        button(right, 'Открыть файл…', self.choose).pack(fill='x', padx=18)
        label(right, 'GIF   PNG   JPG   WEBP   BSM', 9, DIM).pack(pady=(6, 13))
        self.sliders = []
        for title, maximum in [('Яркость, %', 200), ('По горизонтали, %', 100), ('По вертикали, %', 100)]:
            s = tk.Scale(right, label=title, from_=0, to=maximum, orient='horizontal',
                         bg=PANEL, fg=FG, troughcolor=BG, activebackground=GREEN,
                         highlightthickness=0, bd=0, sliderrelief='flat', sliderlength=16,
                         width=10, font=('Segoe UI', -13), command=self.schedule)
            s.pack(fill='x', padx=18, pady=3)
            self.sliders.append(s)
        self.fit = tk.BooleanVar()
        self.pad = self.check(right, 'Вместить целиком', self.fit, self.schedule)
        self.pad.pack(anchor='w', padx=15, pady=8)
        self.save = button(right, 'Сохранить…', self.export, True)
        self.save.pack(side='bottom', fill='x', padx=18, pady=18)
        label(root, 'Выберите корень внутренней памяти или папку на ПК. При замене старый файл сохранится рядом как .bak.',
              10, DIM).pack(anchor='w', pady=(14, 0))
        self.switch('splash')
        self.tick()
        root.resizable(False, False)

    def check(self, parent, title, var, action):
        return tk.Checkbutton(parent, text=title, variable=var, command=action, bg=PANEL,
                              fg=FG, selectcolor=BG, activebackground=PANEL,
                              activeforeground=GREEN, font=('Segoe UI', -14))

    def values(self):
        return (*(s.get() for s in self.sliders), self.fit.get())

    def switch(self, name):
        if self.name:
            self.settings[self.name] = self.values()
        self.name = name
        for key, tab in self.tabs.items():
            tab.configure(bg=GREEN if key == name else '#303739', fg=BG if key == name else FG)
        values = self.settings.get(name, (35 if name == 'home' else 100, 50, 50, False))
        for s, value in zip(self.sliders, values):
            s.configure(state='normal')
            s.set(value)
        self.fit.set(values[-1])
        self.hint.configure(text=HINT[name])
        self.save.configure(text='Сохранить ' + SLOTS[name][1] + '…')
        self.schedule()

    def choose(self):
        path = filedialog.askopenfilename(filetypes=[('Изображения и BSI', '*.gif *.png *.jpg *.jpeg *.webp *.bmp *.bsm')])
        if path:
            self.sources[self.name] = Path(path)
            self.schedule()

    def schedule(self, *_):
        if self.pending:
            self.root.after_cancel(self.pending)
        if self.job:
            self.job.cancel()
            self.job = None
        self.frames = []
        self.index = 0
        self.save.configure(state='disabled')
        self.play.configure(state='disabled')
        path = self.sources.get(self.name)
        for widget in [*self.sliders, self.pad]:
            widget.configure(state='normal' if path and path.suffix.lower() != '.bsm' else 'disabled')
        self.file.configure(text=path.name if path and len(path.name)<28 else '…'+path.name[-25:] if path else 'Пример оформления')
        self.info.configure(text='Обработка…' if path else 'Откройте файл для замены изображения.')
        self.draw()
        self.pending = self.root.after(180, self.start) if path else None

    def start(self):
        self.pending = None
        self.job = self.pool.submit(load_media, self.sources[self.name], self.name, *self.values())
        self.poll(self.job)

    def poll(self, job):
        if job is not self.job:
            return
        if not job.done():
            self.root.after(40, self.poll, job)
            return
        self.job = None
        try:
            self.frames, self.native = job.result()
        except Exception as exc:
            self.info.configure(text='Не удалось открыть файл. Выберите другой.')
            messagebox.showerror('Ошибка чтения', str(exc))
            return
        _, _, size, period, limit = SLOTS[self.name]
        w, h = (92, 92) if self.native else size
        n = len(self.frames)
        note = '  ·  достигнут лимит кадров' if n == limit else ''
        self.info.configure(text=f'{w} × {h}   ·   16 оттенков   ·   {period} мс/кадр   ·   {(8+n*len(self.frames[0]))/1024:.1f} КБ{note}')
        self.save.configure(state='normal')
        self.play.configure(state='normal' if n > 1 else 'disabled')
        self.draw()

    def toggle(self):
        self.playing = not self.playing
        self.play.configure(text='Пауза' if self.playing else 'Пуск')

    def tick(self):
        if self.playing and len(self.frames)>1:
            self.index = (self.index+1) % len(self.frames)
            self.draw()
        self.root.after(SLOTS[self.name][3], self.tick)

    def draw(self):
        im = unpack(self.frames[self.index], self.name, self.native) if self.frames else self.demo
        self.counter.configure(text=f'Кадр {self.index+1} / {len(self.frames)}' if self.frames else 'Демо')
        if self.name == 'character':
            base = self.player.copy() if self.overlay.get() else Image.new('L', (320, 170))
            base.paste(im.resize((92, 92), Image.Resampling.NEAREST), (22, 42) if self.overlay.get() else (114, 39))
        else:
            base = im.resize((320, 170), Image.Resampling.NEAREST)
            d = ImageDraw.Draw(base)
            if self.overlay.get() and self.name == 'splash':
                d.rectangle((103, 60, 216, 109), fill=8, outline=205)
                d.text((160, 84), 'BSI', 255, font=ImageFont.truetype('segoeuib.ttf', 28), anchor='mm')
            elif self.overlay.get():
                for y, title, size in [(62, '4:17 AM', 26), (87, 'Tuesday 22 December', 13),
                                       (120, 'No recent tracks', 14), (161, 'Home       Player       Library       Playlists       Settings', 11)]:
                    if y == 120:
                        d.rectangle((51,107,268,150), fill=32)
                    if y == 161:
                        d.rectangle((0,154,319,169), fill=8)
                    d.text((160,y), title, 255, font=ImageFont.truetype('segoeui.ttf', size), anchor='mm')
        self.photo = ImageTk.PhotoImage(base.resize((640, 340), Image.Resampling.NEAREST))
        self.screen.configure(image=self.photo)

    def export(self):
        folder = filedialog.askdirectory(title='Корень внутренней памяти, папка BSI или папка на ПК')
        if folder and self.frames:
            try:
                file, backup = save_media(Path(folder), self.name, self.frames, self.native)
            except OSError as exc:
                messagebox.showerror('Ошибка записи', str(exc))
                return
            messagebox.showinfo('Готово', f'Сохранено в {file}' + (f'\nКопия прежнего файла — {backup.name}' if backup else ''))


if __name__ == '__main__':
    root = tk.Tk()
    Studio(root)
    root.mainloop()
