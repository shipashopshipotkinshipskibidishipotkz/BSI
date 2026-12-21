"""Run from the repository root in Linux/WSL. Requires GCC, Pillow and FFmpeg."""
from io import BytesIO
from pathlib import Path
import random
import struct
import subprocess as sp
from tempfile import TemporaryDirectory

from PIL import Image, ImageChops, ImageStat

def check(*args):
    sp.run(args, check=True)

def be(n):
    return struct.pack('>I', n)

def sync(n):
    return bytes((n >> i) & 127 for i in [21, 14, 7, 0])

def frame(data, v=3, front=3):
    body = b'\x00image/jpeg\0' + bytes([front]) + b'\0' + data
    return b'APIC' + (sync if v == 4 else be)(len(body)) + b'\0\0' + body

def tag(body, v=3):
    return b'ID3' + bytes([v, 0, 0]) + sync(len(body)) + body

def jpeg(im, **kw):
    buf = BytesIO()
    im.save(buf, 'JPEG', **kw)
    return buf.getvalue()

with TemporaryDirectory() as tmp:
    d = Path(tmp)
    cc = ['cc', '-std=c11', '-O2', '-g', '-Wall', '-Werror', '-Ifirmware', '-Ifirmware/drivers',
          '-fsanitize=address,undefined', '-fno-sanitize-recover=all', '-no-pie']
    check(*cc, '-Wno-int-to-pointer-cast', '-ffunction-sections', '-fdata-sections', '-Wl,--gc-sections', 'bsi/test-mobile.c', '-o', d/'mobile')
    check(d/'mobile')
    check(*cc, 'firmware/services/cover.c', 'bsi/test-cover.c', '-o', d/'cover')
    expected = []
    def fixture(name, data, ref=None):
        (d/name).write_bytes(data)
        if ref is not None:
            expected.append((name, ref))

    im = Image.new('RGB', (517, 517))
    im.putdata([(x * 255 // 517, y * 255 // 517, (x + y) // 5) for y in range(517) for x in range(517)])
    jpg = jpeg(im)
    (d/'front.jpg').write_bytes(jpg)
    for ext in ('mp3', 'flac', 'm4a'):
        check('ffmpeg', '-loglevel', 'error', '-f', 'lavfi', '-i', 'sine=duration=1', '-i', d/'front.jpg',
              '-map', '0:a', '-map', '1:v', '-c:v', 'copy', '-disposition:v', 'attached_pic', d/f'song.{ext}')
        expected.append((f'song.{ext}', im))
    im.save(d/'source.png')
    check('ffmpeg', '-loglevel', 'error', '-i', d/'source.png', '-frames:v', '1', d/'ffmpeg.jpg')
    fixture('ffmpeg', tag(frame((d/'ffmpeg.jpg').read_bytes())), im)
    pic = b'\0JPG\x03\0' + jpg
    fixture('pic22', tag(b'PIC' + be(len(pic))[1:] + pic, 2), im)
    for v in (3, 4):
        fixture(f'front{v}', tag(frame(jpeg(Image.new('RGB', (56, 56))), v, 4) + frame(jpg, v), v), im)
    for sub in range(3):
        fixture(f'sub{sub}', tag(frame(jpeg(im, subsampling=sub, optimize=True))), im)
    fixture('gray', tag(frame(jpeg(im.convert('L')))), im.convert('L').convert('RGB'))
    for mode in ('RGB', 'RGBA', 'L'):
        for level in (0, 1, 9):
            png = BytesIO()
            sample = im.convert(mode)
            sample.save(png, 'PNG', compress_level=level)
            fixture(f'png-{mode}-{level}', tag(frame(png.getvalue())), sample.convert('RGB'))
    # Randomly change compressed bytes without changing the container length.
    rng = random.Random(72)
    for i in range(60):
        buf = bytearray(png.getvalue())
        buf[rng.randrange(35, len(buf))] ^= 0x81
        fixture(f'mut-z{i}', tag(frame(buf)))
    fixture('bad-png', tag(frame(png.getvalue()[:-50])))
    fixture('bad-progressive', tag(frame(jpeg(im, progressive=True))))
    fixture('bad-huge', tag(frame(jpeg(Image.new('RGB', (2049, 20))))))
    fixture('bad-truncated', tag(frame(jpg[:-50])))
    fixture('bad-short', tag(frame(jpg))[:50])
    fixture('bad-length', b'fLaC\x86\xff\xff\xff' + bytes(25))
    fixture('bad-mp4', be(8) + b'ftyp' + be(0xffffffff) + b'moov')
    for i in range(120):
        buf = bytearray(jpg)
        for _ in range(4):
            buf[rng.randrange(min(700, len(buf)))] ^= rng.randrange(256)
        fixture(f'mut-{i}', tag(frame(buf)))
    raw = sp.check_output([d/'cover', *(d/name for name, _ in expected), *d.glob('bad-*'), *d.glob('mut-*')], timeout=30)
    assert len(raw) == len(expected)*6272
    for i, (name, ref) in enumerate(expected):
        colors = struct.unpack_from('<3136H', raw, i*6272)
        out = Image.new('RGB', (56, 56))
        out.putdata([((c >> 11)*8, ((c >> 5) & 63)*4, (c & 31)*8) for c in colors])
        err = ImageStat.Stat(ImageChops.difference(out, ref.resize(out.size))).mean
        assert max(err) < 8, (name, err)
    print(f'{len(expected)} thumbnail comparisons, malformed files and 180 mutations OK')
