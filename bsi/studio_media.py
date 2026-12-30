"""Image conversion for template media and raw Gothic resources."""
from pathlib import Path
from datetime import datetime
import shutil
from PIL import Image
from media import (SLOTS, RGB_STILL, RGB_MOTION, RGB_FULL, COLOR_MOTION, STILL_SIZES,
                   motion_size, motion_mode,
                   frame_size, read_frames, write_frames)
from studio_image import PANEL, compose, pack_rgb565


def compatible_animation(slot, data, *, color=False):
    """Make an install-only copy that older firmware can decode."""
    from studio_image import pack_gray
    from studio_template import decode_bsm, encode_bsm
    frames, mode = decode_bsm(slot,data)
    if mode not in COLOR_MOTION or (color and mode == RGB_MOTION):
        return data
    def convert(raw):
        image = unpack(raw,slot,mode)
        if mode == RGB_FULL:
            image = image.resize(motion_size(slot,RGB_MOTION), Image.Resampling.LANCZOS)
        return pack_rgb565(image,False) if color else pack_gray(image,True)
    return encode_bsm(slot, map(convert,frames), RGB_MOTION if color else slot=='character')


def color_photo(path, light, x, y, fit, dither=False, **adjustments):
    with Image.open(path) as source:
        rgb = compose(source,PANEL,brightness=light/100,center=(x/100, y/100),contain=fit,**adjustments)
        return pack_rgb565(rgb,dither)


def load_media(path, name, light, x, y, fit, color=False, motion=False, economy=False, **adjustments):
    slot = SLOTS[name][0]
    native = motion_mode(name,economy) if motion else name == 'character'
    suffix = path.suffix.lower() if isinstance(path, Path) else ''
    if color and name == 'home':
        if suffix == '.rgb':
            with path.open('rb') as f:
                data = f.read(108801)
            if len(data) != 108800:
                raise ValueError('Нужен файл RGB565LE размером 320 × 170.')
        else:
            data = color_photo(path, light, x, y, fit, **adjustments)
        return [data], False
    if suffix != '.bsm':
        if color and name in STILL_SIZES:
            dither = adjustments.pop('dither', False)
            with Image.open(path) as src:
                im = compose(src, STILL_SIZES[name], brightness=light/100,
                             center=(x/100,y/100), contain=fit, **adjustments)
            return [pack_rgb565(im,dither)],RGB_STILL
        return read_frames(path, name, native, brightness=light/100,
                           center=(x/100, y/100), contain=fit, **adjustments), native
    with path.open('rb') as stream:
        header = stream.read(8)
        if len(header) != 8 or header[:5] != b'BSM1' + bytes([slot]) or header[7]:
            raise ValueError('Проверьте формат BSM и выбранную вкладку.')
        native = header[6]
        stride = frame_size(name,native,header[5])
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
    if native in COLOR_MOTION:
        return Image.frombytes('RGB', motion_size(name,native), data, 'raw', 'BGR;16')
    if native == RGB_STILL:
        return Image.frombytes('RGB', STILL_SIZES[name], data, 'raw', 'BGR;16')
    if name == 'home' and len(data) == 108800:
        return Image.frombytes('RGB', (320, 170), data, 'raw', 'BGR;16')
    size = (92, 92) if native else SLOTS[name][2]
    raw = bytes(v*17 for b in data for v in (b >> 4, b & 15))
    return Image.frombytes('L', size, raw)
