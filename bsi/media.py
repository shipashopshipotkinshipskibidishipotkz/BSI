"""Bounded BSM1 streams. Native RGB565 stills and legacy grayscale animations."""
import argparse
from pathlib import Path
import struct
from tempfile import NamedTemporaryFile

from PIL import Image, ImageOps, ImageSequence
from studio_image import compose, pack_gray


ROOT = Path(__file__).resolve().parents[1]
SLOTS = {
    'splash': (0, 'SPLASH.BSM', (160, 85), 100, 28),
    'home': (1, 'HOME.BSM', (160, 85), 200, 120),
    'character': (2, 'CHAR.BSM', (46, 46), 125, 120),
}
RGB_STILL = 2
STILL_SIZES = {'splash': (320,170), 'character': (92,92)}


def frame_size(name, mode, count):
    _, _, (w,h), _, limit = SLOTS[name]
    if 1 <= count <= limit:
        if not mode:
            return w*h//2
        if mode == 1 and name == 'character':
            return 92*46
        if mode == RGB_STILL and count == 1 and name in STILL_SIZES:
            w,h = STILL_SIZES[name]
            return w*h*2
    raise ValueError('Неверный формат или число кадров BSM.')


def raster(source, name, size, *, brightness=None, center=(0.5, 0.5), contain=False,
           dither=False, **adjustments):
    if name == 'character' and size == (46, 46) and not contain:
        # Legacy CLI-only pixel art. Studio always uses the native 92px slot.
        source = ImageOps.exif_transpose(source).convert('RGBA')
        layer = ImageOps.contain(source, size, Image.Resampling.NEAREST)
        image = Image.new('RGBA', size, (12, 12, 12, 255))
        image.alpha_composite(layer, ((size[0] - layer.width) // 2, (size[1] - layer.height) // 2))
        source = image
    if brightness is None:
        brightness = 0.35 if name == 'home' else 1
    image = compose(source,size,brightness=brightness,center=center,contain=contain,**adjustments)
    return pack_gray(image,dither)


def read_frames(source, name, native=False, **options):
    _, _, size, period, limit = SLOTS[name]
    if native:
        if name != 'character':
            raise ValueError('Native resolution is for CHAR.BSM only')
        size = (92, 92)
    with Image.open(source) as image:
        frames = []
        elapsed = 0
        for frame in ImageSequence.Iterator(image):
            elapsed += max(20, frame.info.get('duration') or period)
            end = min(limit, (elapsed + period // 2) // period) if getattr(image, 'is_animated', False) else 1
            # Keep the first frame visible in both the crop dialog and a frozen GIF.
            if not frames:
                end = max(1,end)
            if end > len(frames):
                frames.extend([raster(frame, name, size, **options)] * (end - len(frames)))
            if len(frames) >= limit or elapsed >= limit * period:
                break
    return frames


def convert(source, name, output, native=False):
    frames = read_frames(source, name, native)
    write_frames(name, output, frames, native)


def write_frames(name, output, frames, native=False):
    """Write native, already shaded 4-bit frames or converted photos."""
    slot, filename, _, period, _ = SLOTS[name]
    stride = frame_size(name,native,len(frames))
    if any(len(f) != stride for f in frames):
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
