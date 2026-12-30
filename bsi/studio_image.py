"""Shared, display-aware photo pipeline for the Studio preview and firmware assets."""
from functools import lru_cache
from io import BytesIO

from PIL import Image, ImageChops, ImageEnhance, ImageFilter, ImageOps

PANEL = (320, 170)
# Stationary 4x4 Bayer thresholds avoid frame-to-frame noise on animations.
BAYER = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))


def source_pixels(source):
    if source.width * source.height > 32_000_000:
        raise ValueError('Выберите изображение до 32 мегапикселей.')
    if source.getexif().get(274, 1) != 1:
        source = ImageOps.exif_transpose(source)
    if source.mode.startswith('I;16'):
        # Pillow's direct conversion clips all values above 255 to white.
        source = source.convert('I').point(lambda n: n*(1/257)).convert('L')
    if source.mode != 'RGBA' and ('transparency' in source.info or 'A' in source.getbands()):
        source = source.convert('RGBA')
    profile = source.info.get('icc_profile')
    if profile and source.mode in ('RGB','RGBA','CMYK','L'):
        try:
            from PIL import ImageCms
        except ImportError:
            pass  # Some standalone converters ship Pillow without LittleCMS.
        else:
            try:
                mode = 'RGBA' if source.mode == 'RGBA' else 'RGB'
                source = ImageCms.profileToProfile(source, BytesIO(profile),
                                                   ImageCms.createProfile('sRGB'), outputMode=mode)
                source.info.pop('icc_profile',None)
            except (ImageCms.PyCMSError, ValueError, OSError):
                pass  # Broken camera profile. Keep the decoded pixels usable.
    if source.mode not in ('RGB', 'RGBA', 'L'):
        return source.convert('RGB')
    return source


def geometry(original, size, contain, zoom):
    """Scaled size, in output pixels. Oversize regions are cropped before resizing."""
    sx, sy = (n / src for n, src in zip(size, original))
    factor = (min if contain else max)(sx, sy) * zoom / 100
    return tuple(max(1, round(length * factor)) for length in original)


def _place(source, size, center, contain, zoom, blur):
    dims = geometry(source.size, size, contain, zoom)
    crop, dest, layer_size = [], [], []
    for src, scaled, out, position in zip(source.size, dims, size, center):
        # Keep a subpixel crop box, especially for strong zoom on small originals.
        start = max(0, scaled-out) * position * src / scaled
        crop.append((start, min(src, start + min(out, scaled)*src/scaled)))
        dest.append(round(max(0, out-scaled)*position))
        layer_size.append(min(out, scaled))
    area = crop[0][0], crop[1][0], crop[0][1], crop[1][1]
    layer = source.resize(tuple(layer_size), Image.Resampling.LANCZOS, box=area, reducing_gap=3)
    if layer.size == size and layer.mode != 'RGBA':
        return layer.convert('RGB')
    if blur and layer.size != size:
        backdrop = _place(source, size, (0.5, 0.5), False, 100, False)
        base = backdrop.filter(ImageFilter.GaussianBlur(radius=max(2, min(size)/18)))
        base = ImageEnhance.Brightness(base).enhance(0.65)
    else:
        base = Image.new('RGB', size, '#0c0c0c')
    base.paste(layer, tuple(dest), layer.getchannel('A') if layer.mode == 'RGBA' else None)
    return base


def compose(source, size, *, brightness=1, center=(0.5, 0.5), contain=False, zoom=100,
            rotation=0, contrast=100, saturation=100, sharpness=0, blur=False):
    """Resize once with Lanczos. Rotate at final resolution, without another interpolation."""
    image = source_pixels(source)
    if rotation not in (0, 90, 180, 270) or zoom < 100:
        raise ValueError('Проверьте поворот и масштаб.')
    x, y = center
    aligned = {0: (x, y), 90: (y, 1-x), 180: (1-x, 1-y), 270: (1-y, x)}
    image = _place(image, size[::-1] if rotation % 180 else size, aligned[rotation], contain, zoom, blur)
    if rotation:
        image = image.transpose({90: Image.Transpose.ROTATE_270, 180: Image.Transpose.ROTATE_180,
                                 270: Image.Transpose.ROTATE_90}[rotation])
    for adjust, amount in ((ImageEnhance.Brightness, brightness), (ImageEnhance.Contrast, contrast/100),
                           (ImageEnhance.Color, saturation/100)):
        if amount != 1:
            image = adjust(image).enhance(amount)
    if sharpness:
        image = image.filter(ImageFilter.UnsharpMask(radius=0.8, percent=sharpness, threshold=3))
    return image


@lru_cache(maxsize=6)
def _levels(maximum, dither):
    """Thresholds at bin centres preserve pure black, white and flat primaries."""
    if not dither:
        return ((bytes((value*maximum+127)//255 for value in range(256)),),)
    return tuple(tuple(bytes((value*maximum*32 + (2*t+1)*255)//(255*32)
                             for value in range(256)) for t in row) for row in BAYER)


def _quantize(channel, maximum, dither):
    table = _levels(maximum, dither)
    if not dither:
        return channel.point(table[0][0])
    # Translate four rows at a time in C. The pattern stays anchored to screen coordinates.
    raw = channel.tobytes()
    width, height = channel.size
    result = bytearray(len(raw))
    for y in range(height):
        row = table[y % 4]
        for x in range(min(4, width)):
            stride = slice(y*width+x, (y+1)*width, 4)
            result[stride] = raw[stride].translate(row[x])
    return Image.frombytes('L', channel.size, bytes(result))


def pack_rgb565(image, dither=True):
    """Round to 5/6/5 bits and interleave low then high byte for the player's LCD."""
    r, g, b = image.convert('RGB').split()
    red, green, blue = (_quantize(c, m, dither) for c, m in ((r,31), (g,63), (b,31)))
    low = ImageChops.add(green.point([(v & 7) << 5 for v in range(256)]), blue)
    high = ImageChops.add(red.point([(v & 31) << 3 for v in range(256)]),
                          green.point([v >> 3 for v in range(256)]))
    return Image.merge('LA', (low, high)).tobytes()


def pack_gray(image, dither=False):
    gray = image.convert('L')
    if dither:
        levels = _quantize(gray, 15, True).tobytes()
        return bytes(a << 4 | b for a,b in zip(levels[::2],levels[1::2]))
    # Preserve the previous BSM converter's high-nibble mapping for hand-authored pixel art.
    raw = gray.tobytes()
    return bytes((a & 0xF0) | (b >> 4) for a,b in zip(raw[::2],raw[1::2]))
