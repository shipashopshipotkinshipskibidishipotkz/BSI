"""Embedded front covers, compact ART1 thumbnails and dual-resolution ART2 records."""
from io import BytesIO
import os
from pathlib import Path
import shutil
import struct
from tempfile import NamedTemporaryFile

from mutagen.aiff import AIFF
from mutagen.flac import FLAC, Picture
from mutagen.id3 import APIC
from mutagen.mp3 import MP3
from mutagen.mp4 import MP4, MP4Cover
from mutagen.wave import WAVE
from PIL import Image, ImageOps
from studio_image import compose, pack_rgb565

FORMATS = {'.mp3': MP3, '.flac': FLAC, '.m4a': MP4, '.wav': WAVE, '.aif': AIFF, '.aiff': AIFF}


def open_track(path):
    return FORMATS[path.suffix.lower()](path)


def artwork(track):
    if isinstance(track, MP4):
        return bytes((track.tags or {}).get('covr', [b''])[0])
    if isinstance(track, FLAC):
        pics = track.pictures
    else:
        pics = track.tags.getall('APIC') if track.tags else []
    if not pics:
        return b''
    return next((p.data for p in pics if p.type == 3), pics[0].data)


def square(source, side):
    with Image.open(source) as im:
        if im.width * im.height > 32_000_000:
            raise ValueError('Выберите фото до 32 мегапикселей.')
        im.draft('RGB', (side, side))
        im = ImageOps.exif_transpose(im).convert('RGBA')
        layer = ImageOps.fit(im, (side, side), Image.Resampling.LANCZOS)
        out = Image.new('RGB', (side, side), '#101314')
        out.paste(layer, mask=layer.getchannel('A'))
        return out


FRONT_SIZE = 560
HD_START = 6656


def jpeg(source):
    """Keep chroma detail on cover lettering, even after JPEG conversion."""
    if isinstance(source, Image.Image):
        im = source.convert('RGB') if source.size == (FRONT_SIZE, FRONT_SIZE) else compose(source,(FRONT_SIZE,)*2)
    else:
        with Image.open(source) as image:
            im = compose(image,(FRONT_SIZE,)*2)
    stream = BytesIO()
    im.save(stream, 'JPEG', quality=95, subsampling=0, progressive=False, optimize=True)
    return stream.getvalue()


def set_front(track, data):
    if isinstance(track, FLAC):
        other = [p for p in track.pictures if p.type != 3]
        pic = Picture()
        pic.type, pic.mime, pic.data = 3, 'image/jpeg', data
        with Image.open(BytesIO(data)) as front:
            pic.width, pic.height = front.size
        pic.depth = 24
        track.clear_pictures()
        track.add_picture(pic)
        for pic in other:
            track.add_picture(pic)
    elif isinstance(track, MP4):
        if track.tags is None:
            track.add_tags()
        track.tags['covr'] = [MP4Cover(data, imageformat=MP4Cover.FORMAT_JPEG)] + track.tags.get('covr', [])[1:]
    else:
        if track.tags is None:
            track.add_tags()
        other = [p for p in track.tags.getall('APIC') if p.type != 3]
        desc = 'BSI'
        while any(p.desc == desc for p in other):
            desc += ' '
        track.tags.setall('APIC', [APIC(mime='image/jpeg', type=3, desc=desc, data=data)] + other)
    track.save()


def copy_with_cover(src, dst, data):
    """Only save a new file. Never edit the original track, even on failure."""
    if dst.suffix.lower() != src.suffix.lower():
        raise ValueError('Сохраните исходное расширение аудиофайла.')
    if dst.exists():
        raise FileExistsError('Выберите новое имя. Studio сохраняет отдельную копию.')
    with NamedTemporaryFile(dir=dst.parent, suffix=src.suffix, delete=False) as tmp:
        path = Path(tmp.name)
    try:
        shutil.copyfile(src, path)
        set_front(open_track(path), data)
        if artwork(open_track(path)) != data:
            raise ValueError('Не удалось проверить обложку в копии.')
        # Windows rename fails atomically on existing destinations.
        if os.name == 'nt':
            path.rename(dst)
        else:
            dst.hardlink_to(path)
    finally:
        path.unlink(missing_ok=True)


def checksum(data, h=2166136261):
    for value in data:
        h = ((h ^ value) * 16777619) & 0xffffffff
    return h


def _address(data, hd):
    if not 4 <= len(data) <= 2**21 or data[:2] not in (b'\xff\xd8', b'\x89P'):
        raise ValueError('Для кэша нужна обложка JPEG или PNG до 2 МиБ.')
    span = max(0, len(data) - 256)
    samples = [checksum(data[i:i+256]) for i in (0, span//2, span)]
    key = struct.pack('<4s4I', b'BSA1', len(data), *samples)
    h = checksum(key)
    slot = (h ^ (h >> 16)) & 1023
    name = Path('GILB', 'ART2' if hd else 'ART1', f'{slot >> 5:02X}', f'{slot & 31:02X}.BIN')
    return name,key,h


def cache_pixels(data, hd):
    """Produce the same RGB565 planes for the inspector and the cache writer."""
    if hd:
        with Image.open(BytesIO(data)) as source:
            front = compose(source,(112,112),sharpness=28)
        small = pack_rgb565(front.resize((56,56), Image.Resampling.LANCZOS))
        return small, pack_rgb565(front)
    rgb = square(BytesIO(data), 56)
    pixels = struct.pack('<3136H', *((r >> 3) << 11 | (g >> 2) << 5 | (b >> 3)
                                     for r, g, b in rgb.getdata()))
    return pixels, None


def cache_item(data, hd=False):
    """Match firmware/services/cover.c cache_lookup and cover_save exactly."""
    name,key,h = _address(data,hd)
    small, large = cache_pixels(data, hd)
    if hd:
        # The key hash is identical to ART1. Each plane is independently
        # checksummed so a bad large picture cannot take down Home or Grid.
        prefix = (b'BSA2' + key[4:] + struct.pack('<II',len(small),checksum(small,h)) +
                  small + struct.pack('<I',checksum(large,h)))
        return name, prefix.ljust(HD_START,b'\0') + large
    return name, key + struct.pack('<II', len(small), checksum(small, h)) + small


def prepare_cache(paths, root, stop, progress, hd=False, verify=None):
    seen = {}
    counts = dict(saved=0, duplicate=0, collision=0, missing=0, error=0)
    first_error = ''
    for i, path in enumerate(paths):
        if stop.is_set():
            break
        progress(i+1, path.name)
        try:
            data = artwork(open_track(path))
            if not data:
                counts['missing'] += 1
                continue
            # Detect shared album art before doing any image decoding or resizing.
            name, key, _ = _address(data,hd)
            if name in seen:
                counts['duplicate' if seen[name] == key else 'collision'] += 1
                continue
            _, blob = cache_item(data,hd)
            if stop.is_set():
                break
            if verify:
                verify()
            target = root / name
            if not target.resolve().is_relative_to(root.resolve()):
                raise ValueError('Кэш выходит за пределы выбранной папки.')
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                with target.open('rb') as current:
                    if current.read(4) != blob[:4]:
                        raise ValueError('Посторонний файл в каталоге кэша.')
                    if current.read(len(blob)) == blob[4:]:
                        seen[name] = key
                        counts['duplicate'] += 1
                        continue
            with NamedTemporaryFile(dir=target.parent, delete=False) as tmp:
                temp = Path(tmp.name)
            try:
                temp.write_bytes(blob)
                if verify:
                    verify()
                temp.replace(target)
            finally:
                temp.unlink(missing_ok=True)
            counts['saved'] += 1
            seen[name] = key
        except Exception as exc:
            counts['error'] += 1
            if not first_error:
                first_error = f'{path.name} — {exc}'
    return counts, first_error
