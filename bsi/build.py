"""Build the local BSI theme with a user-supplied Japanese font. No device I/O."""
from pathlib import Path
import argparse
from math import cos, radians, sin
import shutil
import struct
import sys

from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))
from gilb_cjkfont import BLOCKS, build as build_bdf

OUT = HERE.parent / "build/gothic/GILB"


def make_font(path, target, ranges, size, max_height, required):
    with TTFont(path, fontNumber=0) as tt:
        codes = set(tt.getBestCmap())
    font = ImageFont.truetype(str(path), size)
    ranges = [(a, b) for a, b in ranges if any(c in codes for c in range(a, b + 1))]
    record_size = 8 + 2 * max_height
    table = bytearray(b'GCJK1\0\0\0' + struct.pack('<II', len(ranges), record_size))
    data = bytearray()
    found = set()
    for a, b in ranges:
        table.extend(struct.pack('<III', a, b, 16 + 12 * len(ranges) + len(data)))
        for c in range(a, b + 1):
            glyph = None
            if c in codes:
                mask, (left, top) = font.getmask2(chr(c), mode='1', anchor='ls')
                advance = round(font.getlength(chr(c)))
                ink = mask.getbbox()
                if ink and target == 'CJK.BIN' and 0x400 <= c <= 0x4FF:
                    mask = mask.crop((ink[0], 0, ink[2], mask.size[1]))
                    left, advance = 0, mask.size[0] + 1
                    ink = mask.getbbox()
                if ink:
                    x0, y0, x1, y1 = ink
                    if x1 - x0 <= 16 and y1 - y0 <= max_height:
                        w, h = x1 - x0, y1 - y0
                        stride = mask.size[0]
                        rows = [sum((mask[y*stride+x] > 0) << (15-x+x0)
                                    for x in range(x0, x1)) for y in range(y0, y1)]
                        glyph = struct.pack(f'<BBBbb3x{max_height}H', advance, w, h, left+x0,
                                            top+y0, *rows, *([0] * (max_height-h)))
                elif c == 0x20:
                    glyph = bytes([advance]) + bytes(record_size - 1)
            if glyph and glyph[0]:
                found.add(chr(c))
                data.extend(glyph)
            else:
                data.extend(bytes(record_size))
    missing = set(required) - found
    if missing:
        raise ValueError('Missing glyphs: ' + ''.join(sorted(missing)))
    (OUT / target).write_bytes(table + data)
    print(target, len(found), 'glyphs,', len(table + data), 'bytes')


def rgb565(image):
    return b''.join(struct.pack('<H', (r>>3)<<11 | (g>>2)<<5 | b>>3) for r,g,b in image.getdata())


def demo_cover():
    image = Image.new('RGB', (112, 112), '#130e15')
    d = ImageDraw.Draw(image)
    colors = ['#76324b', '#a84856', '#522843', '#6f534c', '#9c614f', '#4d344c']
    gold, lead = '#e0a76c', '#281722'
    for radius in (51, 47, 42):
        d.ellipse((56-radius, 56-radius, 56+radius, 56+radius), outline=gold)
    for i in range(12):
        a = i * 30 + 15
        point = lambda radius, delta: (56 + radius*cos(radians(a+delta)), 56 + radius*sin(radians(a+delta)))
        d.polygon([point(7, 0), point(25, -14), point(45, 0), point(25, 14)],
                  fill=colors[i % len(colors)], outline=lead)
        d.polygon([point(18, 0), point(28, -6), point(40, 0), point(28, 6)],
                  fill=colors[(i+2) % len(colors)], outline=gold)
    d.ellipse((47, 47, 65, 65), fill='#41152A', outline=gold)
    d.polygon([(56, 49), (62, 56), (56, 63), (50, 56)], fill=gold)
    image = image.convert('L').convert('RGB')
    image.save(OUT.parent / 'demo-cover.png')
    (OUT.parent / 'demo-cover112.rgb').write_bytes(rgb565(image))
    (OUT.parent / 'demo-cover56.rgb').write_bytes(rgb565(image.resize((56, 56), Image.Resampling.NEAREST)))


def panel(splash):
    image = Image.new('RGB', (320, 170), '#100C14')
    d = ImageDraw.Draw(image)
    gold, line, red = '#EAAD69', '#78424A', '#8F2644'
    for x in (24, 295):
        for size in (12, 17):
            points = [(x-size, 131), (x-size, 64), (x-size+3, 50), (x, 21-size//2),
                      (x+size-3, 50), (x+size, 64), (x+size, 131)]
            d.line(points, fill=line)
        d.line((x, 30, x, 127), fill=red)
        for y in (58, 93):
            d.polygon([(x,y-23),(x-8,y),(x,y+23),(x+8,y)], fill='#41152A', outline=red)
            d.polygon([(x,y-9),(x-3,y),(x,y+9),(x+3,y)], fill=gold)
    for y in (35, 131):
        d.line((48,y,271,y), fill=line)
        d.line((140,y,180,y), fill=gold)
        d.polygon([(160,y-8),(154,y),(160,y+8),(166,y)], fill=red, outline=gold)
    if splash:
        # Original angular BSI monogram. One cell is four panel pixels.
        letters = [
            ['..######..', '.###...##.', '#.##....##', '..##....##', '..##...##.',
             '..######..', '..##...##.', '..##....##', '..##....##', '.###...##.', '#.######..'],
            ['..#####..#', '.##...###.', '##.....#..', '##........', '.####.....',
             '..######..', '.....####.', '.......##.', '.#.....##.', '###...##..', '#.#####...'],
            ['..###..#', '.######.', '#..##...', '...##...', '...##...', '..###...',
             '...##...', '...##...', '...##..#', '.######.', '#..###..']]
        x = 96
        for letter in letters:
            for j, row in enumerate(letter):
                for i, pixel in enumerate(row):
                    if pixel == '#':
                        u, v = x + 4*i, 62 + 4*j
                        d.rectangle((u, v, u+3, v+3), fill='#FFF2DA' if j < 8 else gold)
            x += 4 * (len(letter[0]) + 2)
    dest = OUT / ('SPLASH.RGB' if splash else 'PHOTOS/Gothic.RGB')
    dest.parent.mkdir(exist_ok=True)
    dest.write_bytes(rgb565(image.convert('L').convert('RGB')))


if __name__ == '__main__':
    args = argparse.ArgumentParser()
    args.add_argument('font', type=Path)
    args.add_argument('--heading', type=Path, required=True)
    args.add_argument('--heading-size', type=int, default=14)
    options = args.parse_args()
    shutil.copytree(HERE / 'GILB', OUT, dirs_exist_ok=True)
    russian = 'Ёё' + ''.join(chr(c) for c in range(0x410, 0x450))
    japanese = '夜月明音楽東京日本語再生曲名' + ''.join(chr(c) for a, b in
                [(0x3041, 0x3093), (0x30a1, 0x30f3)] for c in range(a, b+1))
    if options.font.suffix.lower() == '.bdf':
        path = OUT / 'CJK.BIN'
        build_bdf(options.font, path)
        data = path.read_bytes()
        blocks, stride = struct.unpack_from('<II', data, 8)
        codes = set()
        for i in range(blocks):
            first, last, start = struct.unpack_from('<III', data, 16 + 12*i)
            codes.update(c for c in range(first, last+1) if data[start + (c-first)*stride])
        missing = {c for c in russian + japanese if ord(c) not in codes}
        if missing:
            raise ValueError('Missing glyphs: ' + ''.join(sorted(missing)))
    else:
        make_font(options.font, 'CJK.BIN', BLOCKS, 12, 12, russian + japanese)
    make_font(options.heading, 'GOTHIC.BIN', [(0x20, 0x7e), (0xa0, 0xff), (0x400, 0x4ff),
                                              (0x2010, 0x2026)], options.heading_size, 16,
              russian + ''.join(chr(c) for c in range(0x20, 0x7f)))
    panel(True)
    panel(False)
    demo_cover()
