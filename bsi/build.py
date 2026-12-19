"""Build the local BSI theme with a user-supplied Japanese font. No device I/O."""
from pathlib import Path
import argparse
import shutil
import struct
import sys

from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tools"))
from gilb_cjkfont import BLOCKS, REC, record

OUT = HERE.parent / "build/gothic/GILB"


def make_font(path):
    with TTFont(path, fontNumber=0) as tt:
        codes = set(tt.getBestCmap())
    font = ImageFont.truetype(str(path), 12)
    ranges = [(a, b) for a, b in BLOCKS if any(c in codes for c in range(a, b + 1))]
    table = bytearray(b'GCJK1\0\0\0' + struct.pack('<II', len(ranges), REC))
    data = bytearray()
    found = set()
    for a, b in ranges:
        table.extend(struct.pack('<III', a, b, 16 + 12 * len(ranges) + len(data)))
        for c in range(a, b + 1):
            glyph = None
            if c in codes:
                mask, (left, top) = font.getmask2(chr(c), mode='1', anchor='ls')
                advance = round(font.getlength(chr(c)))
                if 0x400 <= c <= 0x4FF and mask.getbbox():
                    # Strip the full-width cell around Cyrillic in Japanese fixed-pitch fonts.
                    mask = mask.crop((mask.getbbox()[0], 0, mask.getbbox()[2], mask.size[1]))
                    left, advance = 0, mask.size[0] + 1
                w, h = mask.size
                rows = [sum((mask[y*w+x] > 0) << (w-1-x) for x in range(w)) for y in range(h)]
                if any(rows):
                    glyph = record((advance, w, h, left, -top-h, rows))
            if glyph and glyph[0]:
                found.add(chr(c))
                data.extend(glyph)
            else:
                data.extend(bytes(REC))
    required = 'Ёё夜月明音楽東京日本語再生曲名' + ''.join(chr(c) for a, b in
                [(0x410, 0x44f), (0x3041, 0x3093), (0x30a1, 0x30f3)] for c in range(a, b+1))
    missing = set(required) - found
    if missing:
        raise ValueError('Missing glyphs: ' + ''.join(sorted(missing)))
    (OUT / 'CJK.BIN').write_bytes(table + data)
    print(len(found), 'external glyphs,', len(table + data), 'bytes')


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
    raw = b''.join(struct.pack('<H', (r>>3)<<11 | (g>>2)<<5 | b>>3) for r,g,b in image.getdata())
    dest = OUT / ('SPLASH.RGB' if splash else 'PHOTOS/Gothic.RGB')
    dest.parent.mkdir(exist_ok=True)
    dest.write_bytes(raw)


if __name__ == '__main__':
    args = argparse.ArgumentParser()
    args.add_argument('font', type=Path)
    options = args.parse_args()
    shutil.copytree(HERE / 'GILB', OUT, dirs_exist_ok=True)
    make_font(options.font)
    panel(True)
    panel(False)
