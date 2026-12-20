"""Check actual 512M simulator frames and export a contact sheet."""
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFont

out = Path(__file__).resolve().parents[1] / 'build/gothic'
screens = (
    ('splash', 'Заставка'), ('idle', 'Главная без треков'), ('recent', 'Главная после паузы'),
    ('home', 'Меню BSI'), ('library', 'Медиатека'), ('tracks', 'Все треки'),
    ('albums', 'Альбомы'), ('playlists', 'Плейлисты'), ('playlist_created', 'Создание плейлиста'),
    ('playlist_empty', 'Пустой плейлист'), ('play', 'Воспроизведение'), ('pause', 'Пауза'),
    ('resumed', 'Продолжение с главной'), ('lyrics', 'Текст песни'), ('queue', 'Очередь'),
    ('spectrum', 'Спектр'), ('settings', 'Настройки'), ('display', 'Настройки экрана'),
    ('brightness', 'Яркость'), ('playback_settings', 'Настройки воспроизведения'),
    ('eq_options', 'Эквалайзер'),
)
cols = 3
cell_w, cell_h = 336, 205
sheet = Image.new('RGB', (cell_w * cols, cell_h * ((len(screens) + cols - 1) // cols)), '#181019')
draw = ImageDraw.Draw(sheet)
try:
    labels = ImageFont.truetype('arial.ttf', 15)
except OSError:
    labels = ImageFont.truetype('DejaVuSans.ttf', 15)
frames = {}
for i, (name, label) in enumerate(screens):
    im = Image.open(out / (name + '.bmp')).convert('RGB')
    assert im.size == (320, 170), name
    frames[name] = im
    x, y = cell_w * (i % cols) + 8, cell_h * (i // cols) + 7
    draw.text((x, y), label, font=labels, fill='#fff2da')
    sheet.paste(im, (x, y + 22))

def changed(first, second, box):
    return ImageChops.difference(frames[first].crop(box), frames[second].crop(box)).getbbox()

assert changed('splash', 'idle', (96, 60, 224, 110)), 'boot logo'
assert changed('home', 'library', (5, 27, 309, 81)), 'library opened'
assert changed('idle', 'recent', (56, 114, 264, 149)), 'recent track'
assert changed('play', 'pause', (95, 115, 115, 134)), 'pause indicator'
assert not changed('play', 'pause', (138, 50, 309, 118)), 'metadata changed on pause'
assert not changed('play', 'resumed', (138, 50, 309, 118)), 'resume opened a different track'
for y in (71, 94, 114):
    assert len(frames['play'].crop((136, y-12, 310, y)).getcolors()) > 1, 'blank metadata'
for name in ('SPLASH.RGB', 'PHOTOS/Gothic.RGB'):
    assert (out / 'GILB' / name).stat().st_size == 320*170*2
sheet.save(out / 'preview.png')
print(f'{len(screens)} frames OK')
