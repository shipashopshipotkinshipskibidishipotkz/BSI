"""Shared encoder for GILB bitmap font files."""
import struct

from PIL import ImageFont


def font_bytes(path, target, ranges, size, max_height, required):
    from fontTools.ttLib import TTFont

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
    return bytes(table + data)


def heading_font(path, size):
    ranges = [(0x20, 0x7e), (0xa0, 0xff), (0x400, 0x4ff), (0x2010, 0x2026)]
    required = 'Ёё' + ''.join(chr(c) for c in range(0x410, 0x450))
    required += ''.join(chr(c) for c in range(0x20, 0x7f))
    return font_bytes(path, 'GOTHIC.BIN', ranges, size, 16, required)


def validate_font(data, target):
    """Check all records before letting an external font reach the player."""
    if len(data) < 16 or data[:8] != b'GCJK1\0\0\0':
        raise ValueError('Неверная сигнатура шрифта GCJK1.')
    n, stride = struct.unpack_from('<II', data, 8)
    heading = target == 'GOTHIC.BIN'
    if (not 1 <= n <= (4 if heading else 24) or stride != (40 if heading else 32)
            or len(data) < 16 + 12*n):
        raise ValueError('Неверная таблица шрифта ' + target)
    for i in range(n):
        low, high, start = struct.unpack_from('<III', data, 16 + 12*i)
        end = start + (high-low+1)*stride
        if not low <= high <= 0x10ffff or start < 16 + n*12 or end > len(data):
            raise ValueError('Неверный диапазон символов в ' + target)
        for pos in range(start, end, stride):
            if data[pos+1] > 16 or data[pos+2] > (stride-8)//2:
                raise ValueError('Символ выходит за пределы ячейки в ' + target)
    return data
