"""Track artwork tab. All track writes are to a new, user-named copy."""
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from threading import Event
import tkinter as tk
from tkinter import filedialog, messagebox

from PIL import ImageTk

from studio_tracks import FORMATS, artwork, copy_with_cover, jpeg, open_track, prepare_cache, square

BG, PANEL, FG, DIM, GREEN = '#101314', '#1b2022', '#f1f5f4', '#b0babb', '#b8f58f'


def caption(parent, title, size=14, color=FG):
    return tk.Label(parent, text=title, bg=PANEL, fg=color, font=('Segoe UI', -size),
                    anchor='w', justify='left')


def action(parent, title, callback, bright=False):
    return tk.Button(parent, text=title, command=callback, bd=0, relief='flat', cursor='hand2',
                     font=('Segoe UI', -14, 'bold'), padx=12, pady=9,
                     bg=GREEN if bright else '#303739', fg=BG if bright else FG,
                     activebackground='#dcffca', activeforeground=BG)


class ArtTab(tk.Frame):
    def __init__(self, parent, on_preview=None):
        super().__init__(parent, bg=BG, width=972, height=490)
        self.pack_propagate(False)
        self.pool = ThreadPoolExecutor(1)
        self.paths, self.cover = [], None
        self.stop = Event()
        self.progress = ''
        self.current = None
        self.on_preview = on_preview
        left = tk.Frame(self, bg=PANEL, width=418, padx=18, pady=16)
        left.pack(side='left', fill='y')
        left.pack_propagate(False)
        right = tk.Frame(self, bg=PANEL, padx=18, pady=16)
        right.pack(side='left', fill='both', expand=True, padx=(14, 0))
        caption(left, 'Музыка', 20).pack(fill='x')
        caption(left, 'MP3   FLAC   M4A   WAV   AIFF', 13, DIM).pack(fill='x', pady=(3, 10))
        row = tk.Frame(left, bg=PANEL)
        row.pack(fill='x')
        self.files = action(row, 'Выбрать треки…', self.choose)
        self.files.pack(side='left', expand=True, fill='x')
        self.folder = action(row, 'Открыть папку…', lambda: self.choose(True))
        self.folder.pack(side='left', padx=(8, 0), expand=True, fill='x')
        box = tk.Frame(left, bg=PANEL)
        box.pack(fill='both', expand=True, pady=12)
        self.list = tk.Listbox(box, bg=BG, fg=FG, font=('Segoe UI', -14), bd=0,
                               highlightthickness=0, activestyle='none', exportselection=False,
                               selectbackground=GREEN, selectforeground=BG)
        scroll = tk.Scrollbar(box, command=self.list.yview)
        scroll.pack(side='right', fill='y')
        self.list.configure(yscrollcommand=scroll.set)
        self.list.pack(fill='both', expand=True)
        self.list.bind('<<ListboxSelect>>', self.select)
        self.count = caption(left, 'Откройте трек или папку с музыкой.', 13, DIM)
        self.count.pack(fill='x')
        self.cache = action(left, 'Подготовить кэш для microSD…', self.warm)
        self.cache.pack(fill='x', pady=(10, 0))
        caption(right, 'Обложка трека', 20).pack(fill='x')
        body = tk.Frame(right, bg=PANEL)
        body.pack(fill='x', pady=(14, 12))
        self.canvas = tk.Canvas(body, width=200, height=200, bg=BG, highlightthickness=0)
        self.canvas.pack(side='left')
        bar = tk.Frame(body, bg=PANEL)
        bar.pack(side='left', fill='x', expand=True, padx=(16, 0))
        self.note = caption(bar, '', 14, DIM)
        self.note.pack(fill='x', pady=(0, 10))
        self.pick = action(bar, 'Выбрать фото…', self.picture)
        self.pick.pack(fill='x')
        self.reset = action(bar, 'Вернуть из тегов', self.select)
        self.reset.pack(fill='x', pady=8)
        self.save = action(bar, 'Сохранить копию…', self.export, True)
        self.save.pack(fill='x')
        self.track = caption(right, '', 14, GREEN)
        self.track.pack(fill='x')
        caption(right, 'Копия получит обложку JPEG 336 × 336. Аудио сохраняется\nбез перекодирования. Исходный файл останется на месте.',
                13, DIM).pack(fill='x', pady=(8, 18))
        caption(right, 'Быстрый показ обложек', 16).pack(fill='x')
        caption(right, 'Кэш создаётся из тегов всех треков слева. Для записи\nвыберите корень microSD. Плеер сможет взять миниатюры\nиз GILB/ART1 при включённом Embedded art.', 13, DIM).pack(fill='x', pady=6)
        self.preview(None)

    def enable(self, busy=False):
        for widget in (self.files, self.folder, self.list):
            widget.configure(state='disabled' if busy else 'normal')
        for widget in (self.pick, self.reset):
            widget.configure(state='normal' if self.current and not busy else 'disabled')
        self.save.configure(state='normal' if self.cover and not busy else 'disabled')
        self.cache.configure(state='normal' if self.paths and not busy else 'disabled')

    def preview(self, data, note='', prepared=False):
        self.canvas.delete('all')
        self.cover = None
        self.prepared = prepared
        self.enable()
        if data:
            thumb = square(BytesIO(data), 200)
            self.image = ImageTk.PhotoImage(thumb)
            self.canvas.create_image(0, 0, image=self.image, anchor='nw')
            self.cover = data
            if self.on_preview:
                self.on_preview(thumb.resize((56, 56)))
        else:
            self.canvas.create_text(100, 100, text='♫', fill=DIM, font=('Segoe UI', -48))
        self.note.configure(text=note or 'Нет обложки')
        self.enable()

    def run(self, fn, done, cancellable=False):
        self.enable(True)
        self.stop.clear()
        self.progress = 'Обработка…'
        if cancellable:
            self.cache.configure(state='normal', text='Остановить', command=self.stop.set)
        job = self.pool.submit(fn)

        def poll():
            if not job.done():
                self.count.configure(text=self.progress[:46])
                self.after(80, poll)
                return
            self.count.configure(text=f'Треков в списке — {len(self.paths)}')
            self.cache.configure(text='Подготовить кэш для microSD…', command=self.warm)
            self.enable()
            try:
                done(job.result())
            except Exception as exc:
                messagebox.showerror('Обложки', str(exc), parent=self)
        poll()

    def choose(self, folder=False):
        if folder:
            directory = filedialog.askdirectory(title='Музыка, включая вложенные папки')
            if directory:
                self.run(lambda: sorted(p for p in Path(directory).rglob('*')
                                        if p.suffix.lower() in FORMATS and p.is_file()), self.populate)
        else:
            names = filedialog.askopenfilenames(filetypes=[('Аудиофайлы', ' '.join('*'+s for s in FORMATS))])
            if names:
                self.populate(list(map(Path, names)))

    def populate(self, paths):
        self.paths = paths
        self.list.delete(0, 'end')
        self.current = None
        self.track.configure(text='')
        self.preview(None)
        self.count.configure(text=f'Треков в списке — {len(paths)}')
        if paths:
            self.list.insert('end', *(p.name for p in paths))
            self.list.selection_set(0)
            self.select()

    def select(self, event=None):
        indices = self.list.curselection()
        if not indices:
            return
        path = self.paths[indices[0]]
        self.current = path
        self.track.configure(text=str(path)[-59:])
        self.preview(None)
        self.run(lambda: artwork(open_track(path)),
                 lambda data: self.preview(data, f'В тегах · {len(data)/1024:.1f} КБ' if data else ''))

    def picture(self):
        name = filedialog.askopenfilename(filetypes=[('Фото', '*.png *.jpg *.jpeg *.bmp *.gif *.webp')])
        if name:
            self.run(lambda: jpeg(name), lambda data: self.preview(data, 'Новое фото · JPEG', True))

    def export(self):
        src, cover = self.current, self.cover
        name = filedialog.asksaveasfilename(title='Новая копия трека', initialdir=src.parent,
                                            initialfile=src.stem+' (BSI)'+src.suffix,
                                            defaultextension=src.suffix, confirmoverwrite=False)
        if name:
            dst = Path(name)
            def complete(_):
                self.paths.append(dst)
                self.list.insert('end', dst.name)
                self.list.selection_clear(0, 'end')
                self.list.selection_set('end')
                self.list.see('end')
                self.select()
            self.run(lambda: copy_with_cover(src, dst, cover if self.prepared else jpeg(BytesIO(cover))), complete)

    def warm(self):
        folder = filedialog.askdirectory(title='Корень microSD или папка для экспорта GILB/ART1')
        if not folder:
            return
        def progress(i, name):
            self.progress = f'{i} / {len(self.paths)}   {name}'
        def report(result):
            c, error = result
            detail = (f"Записано — {c['saved']}\nУже в кэше — {c['duplicate']}\nБез обложки — {c['missing']}"
                      f"\nСовпадение ячеек — {c['collision']}\nОшибок — {c['error']}\n{error}")
            messagebox.showinfo('Остановлено' if self.stop.is_set() else 'Кэш microSD', detail, parent=self)
        self.run(lambda: prepare_cache(self.paths, Path(folder), self.stop, progress), report, True)
