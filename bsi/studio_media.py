"""Image conversion for template media and raw Gothic resources."""
from pathlib import Path
from datetime import datetime
import shutil
from PIL import Image, ImageOps, ImageEnhance
from media import SLOTS, read_frames, write_frames


def color_photo(path, light, x, y, fit):
    with Image.open(path) as source:
        im = ImageOps.exif_transpose(source).convert('RGBA')
    base = Image.new('RGBA', (320, 170), '#0C0C0C')
    if fit:
        layer = ImageOps.contain(im, base.size, Image.Resampling.LANCZOS)
        base.alpha_composite(layer, (round((320-layer.width)*x/100), round((170-layer.height)*y/100)))
    else:
        base.alpha_composite(ImageOps.fit(im, base.size, Image.Resampling.LANCZOS, centering=(x/100, y/100)))
    rgb = ImageEnhance.Brightness(base.convert('RGB')).enhance(light/100)
    return bytes(c for r,g,b in rgb.getdata() for c in ((g & 28)<<3 | b>>3, (r & 248) | g>>5))


def load_media(path, name, light, x, y, fit, color=False):
    slot, _, size, _, limit = SLOTS[name]
    native = name == 'character'
    if color and name == 'home':
        if path.suffix.lower() == '.rgb':
            with path.open('rb') as f:
                data = f.read(108801)
            if len(data) != 108800:
                raise ValueError('Нужен файл RGB565LE размером 320 × 170.')
        else:
            data = color_photo(path, light, x, y, fit)
        return [data], False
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
    if name == 'home' and len(data) == 108800:
        return Image.frombytes('RGB', (320, 170), data, 'raw', 'BGR;16')
    size = (92, 92) if native else SLOTS[name][2]
    raw = bytes(v*17 for b in data for v in (b >> 4, b & 15))
    return Image.frombytes('L', size, raw)
