"""Check actual 512M simulator frames and export a contact sheet."""
from pathlib import Path
from PIL import Image, ImageChops

out = Path(__file__).resolve().parents[1] / 'build/gothic'
sheet = Image.new('RGB', (640, 510))
frames = {}
for i, name in enumerate(('splash', 'idle', 'home', 'list', 'play', 'pause')):
    im = Image.open(out / (name + '.bmp')).convert('RGB')
    assert im.size == (320, 170), name
    frames[name] = im
    sheet.paste(im, (320 * (i % 2), 170 * (i // 2)))

def changed(first, second, box):
    return ImageChops.difference(frames[first].crop(box), frames[second].crop(box)).getbbox()

assert changed('splash', 'idle', (96, 60, 224, 110)), 'boot logo'
assert changed('home', 'list', (5, 27, 309, 81)), 'menu movement'
assert changed('play', 'pause', (105, 128, 124, 147)), 'pause indicator'
assert not changed('play', 'pause', (136, 47, 310, 110)), 'metadata changed on pause'
for y in (65, 88, 107):
    assert len(frames['play'].crop((136, y-12, 310, y)).getcolors()) > 1, 'blank metadata'
for name in ('SPLASH.RGB', 'PHOTOS/Gothic.RGB'):
    assert (out / 'GILB' / name).stat().st_size == 320*170*2
sheet.save(out / 'preview.png')
print('6 frames OK')
