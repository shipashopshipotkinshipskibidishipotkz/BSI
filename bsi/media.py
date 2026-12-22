"""Convert BSI photos and GIFs into bounded 4-bit grayscale streams."""
import argparse
from pathlib import Path
import struct
from tempfile import NamedTemporaryFile

from PIL import Image, ImageEnhance, ImageOps, ImageSequence


ROOT = Path(__file__).resolve().parents[1]
SLOTS = {
    'splash': (0, 'SPLASH.BSM', (160, 85), 100, 28),
    'home': (1, 'HOME.BSM', (160, 85), 200, 120),
    'character': (2, 'CHAR.BSM', (46, 46), 125, 120),
}


def raster(source, name, size, *, brightness=None, center=(0.5, 0.5), contain=False):
    source = ImageOps.exif_transpose(source).convert('RGBA')
    if contain:
        layer = ImageOps.contain(source, size, Image.Resampling.LANCZOS)
        image = Image.new('RGBA', size, (12, 12, 12, 255))
        image.alpha_composite(layer, tuple(round((s - l) * c) for s, l, c in zip(size, layer.size, center)))
    elif name == 'character' and size == (92, 92):
        # Native BSI character slot, centre square of the supplied animation.
        layer = ImageOps.fit(source, size, Image.Resampling.LANCZOS, centering=center)
        image = Image.new('RGBA', size, (12, 12, 12, 255))
        image.alpha_composite(layer)
    elif name == 'character':
        # Preserve the edges and proportions of pixel art.
        layer = ImageOps.contain(source, size, Image.Resampling.NEAREST)
        image = Image.new('RGBA', size, (12, 12, 12, 255))
        image.alpha_composite(layer, ((size[0] - layer.width) // 2, (size[1] - layer.height) // 2))
    else:
        image = Image.new('RGBA', size, (12, 12, 12, 255))
        image.alpha_composite(ImageOps.fit(source, size, Image.Resampling.LANCZOS, centering=center))
    image = image.convert('L')
    if brightness is None:
        brightness = 0.35 if name == 'home' else 1
    if brightness != 1:
        image = ImageEnhance.Brightness(image).enhance(brightness)
    gray = image.tobytes()
    return bytes((a >> 4) << 4 | (b >> 4) for a, b in zip(gray[::2], gray[1::2]))


def read_frames(source, name, native=False, **options):
    _, _, size, period, limit = SLOTS[name]
    if native:
        if name != 'character':
            raise ValueError('Native resolution is for CHAR.BSM only')
        size = (92, 92)
    with Image.open(source) as image:
        frames = []
        elapsed = 0
        last_frame = None
        for frame in ImageSequence.Iterator(image):
            elapsed += max(20, frame.info.get('duration') or period)
            end = min(limit, (elapsed + period // 2) // period) if getattr(image, 'is_animated', False) else 1
            last_frame = frame.copy()
            if end > len(frames):
                frames.extend([raster(last_frame, name, size, **options)] * (end - len(frames)))
            if len(frames) >= limit or elapsed >= limit * period:
                break
        if not frames:
            frames.append(raster(last_frame, name, size, **options))
    return frames


def convert(source, name, output, native=False):
    frames = read_frames(source, name, native)
    write_frames(name, output, frames, native)


def write_frames(name, output, frames, native=False):
    """Write native, already shaded 4-bit frames or converted photos."""
    slot, filename, (w, h), period, limit = SLOTS[name]
    if native:
        if name != 'character':
            raise ValueError(name)
        w = h = 92
    if not 1 <= len(frames) <= limit or any(len(f) != w*h//2 for f in frames):
        raise ValueError(f'Invalid frame data for {name}')
    target = output / filename
    tmp = None
    try:
        with NamedTemporaryFile(dir=output, delete=False) as stream:
            tmp = Path(stream.name)
            stream.write(struct.pack('<4sBBBB', b'BSM1', slot, len(frames), int(native), 0))
            for frame in frames:
                stream.write(frame)
        tmp.replace(target)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)
    print(f'{target.name}: {len(frames)} frames at {period} ms, {target.stat().st_size} bytes')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in SLOTS:
        parser.add_argument(f'--{name}', type=Path)
    parser.add_argument('--native-character', action='store_true', help='BSI 1.1+, 92px square centre crop')
    parser.add_argument('--output', type=Path, default=ROOT / 'build/gothic/media/BSI')
    args = parser.parse_args()
    sources = {name: getattr(args, name) for name in SLOTS if getattr(args, name)}
    if not sources:
        parser.error('specify --splash, --home or --character')
    if args.native_character and not args.character:
        parser.error('--native-character needs --character')
    args.output.mkdir(parents=True, exist_ok=True)
    for name, source in sources.items():
        convert(source, name, args.output, args.native_character and name == 'character')


if __name__ == '__main__':
    main()
