"""Run from the repository root in Linux/WSL. Requires GCC, Pillow and FFmpeg."""
from io import BytesIO
from pathlib import Path
import random
import struct
import subprocess as sp
from tempfile import TemporaryDirectory

from PIL import Image, ImageChops, ImageStat, ImageDraw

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
    # M4A moov at EOF after a large mdat. Also exercise padded RIFF and
    # big-endian AIFF ID3 chunks, including the SD cache on a repeated read.
    def atom(key, data):
        return be(len(data)+8) + key + data
    body = atom(b'data', bytes(8)+jpg)
    for key in (b'covr', b'ilst', b'meta', b'udta', b'moov'):
        body = atom(key, (bytes(4) if key == b'meta' else b'') + body)
    payload = bytes(1024 * 1024)
    fixture('far-song.m4a', atom(b'ftyp', b'M4A ') + atom(b'mdat', payload) + body, im)
    for form, kind, order in [(b'RIFF', b'WAVE', 'little'), (b'FORM', b'AIFF', 'big')]:
        def chunk(key, data):
            return key + len(data).to_bytes(4, order) + data + bytes(len(data)%2)
        main = kind + chunk(b'JUNK', b'a') + chunk(b'data' if kind == b'WAVE' else b'SSND', payload)
        fixture('bad-no-tag-' + kind.decode(), chunk(form, main))
        fixture('far-song.' + kind.decode(), chunk(form, main + chunk(b'id3 ', tag(frame(jpg)))), im)
        fixture('bad-short-' + kind.decode(), chunk(form, kind+chunk(b'ID3 ', b'ID3')))
    body = frame(jpg, 4)[10:]
    fixture('dli', tag(b'APIC' + sync(len(body)+4) + b'\x00\x01' + sync(len(body)) + body, 4), im)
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
    for mode in ('RGB', 'RGBA', 'LA', 'P', 'L'):
        for level in (0, 1, 9):
            png = BytesIO()
            # Keep indices inside the 16 KiB verbatim DEFLATE window.
            sample = im.resize((120, 120)).quantize(256, dither=Image.Dither.NONE) if mode == 'P' else im.convert(mode)
            sample.save(png, 'PNG', compress_level=level)
            fixture(f'png-{mode}-{level}', tag(frame(png.getvalue())), sample.convert('RGB'))
            if mode == 'P':
                indexed = png.getvalue()
    # Randomly change compressed bytes without changing the container length.
    rng = random.Random(72)
    for i in range(60):
        buf = bytearray(png.getvalue())
        buf[rng.randrange(35, len(buf))] ^= 0x81
        fixture(f'mut-z{i}', tag(frame(buf)))
    fixture('bad-png', tag(frame(png.getvalue()[:-50])))
    for sub in range(3):
        fixture(f'progressive{sub}', tag(frame(jpeg(im, progressive=True, subsampling=sub))), im)
    fixture('progressive-gray', tag(frame(jpeg(im.convert('L'), progressive=True))), im.convert('L').convert('RGB'))
    fixture('bad-progressive', tag(frame(jpeg(im, progressive=True)[:360])))
    fixture('bad-palette', tag(frame(indexed.replace(b'PLTE', b'junk', 1))))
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
    # Diagonals and thin concentric rings expose aliasing that a gradient cannot.
    detail = Image.new('RGB',(336,336),'#1e2544')
    pen = ImageDraw.Draw(detail)
    for x in range(-336,336,11):
        pen.line((x,0,x+336,335),fill='#fdf2d2',width=4)
    for radius in range(125,2,-9):
        pen.ellipse((168-radius,168-radius,168+radius,168+radius),fill='#903442',outline='#cef5ef',width=4)
    for fmt in ('PNG','JPEG'):
        stream = BytesIO()
        # Isolate resampling from the decoder's bounded DEFLATE window.
        detail.save(stream,fmt,quality=95,subsampling=0,compress_level=0)
        fixture('fine-'+fmt,tag(frame(stream.getvalue())),Image.open(stream).convert('RGB'))
    raw = sp.check_output([d/'cover', *(d/name for name, _ in expected), *d.glob('bad-*'), *d.glob('mut-*')], timeout=30)
    assert len(raw) == len(expected)*6272
    for i, (name, ref) in enumerate(expected):
        colors = struct.unpack_from('<3136H', raw, i*6272)
        out = Image.new('RGB', (56, 56))
        out.putdata([((c >> 11)*8, ((c >> 5) & 63)*4, (c & 31)*8) for c in colors])
        if name.startswith('fine-'):
            err = ImageStat.Stat(ImageChops.difference(out,ref.resize(out.size,Image.Resampling.LANCZOS))).mean
            print(name,'mean absolute channel errors',*[round(x,2) for x in err])
            assert max(err) < 19, (name,err)
            continue
        err = ImageStat.Stat(ImageChops.difference(out, ref.resize(out.size))).mean
        assert max(err) < 8, (name, err)
    print(f'{len(expected)} thumbnail comparisons, malformed files and 180 mutations OK')
