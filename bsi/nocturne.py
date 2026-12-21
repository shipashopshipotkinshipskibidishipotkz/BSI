"""Native BSI pixel animations. Palette indices are the actual 4-bit panel levels."""

from math import hypot, sin, tau
from random import Random

from PIL import Image, ImageDraw

from media import SLOTS, write_frames


def castle(i):
    """Moonlit keep. Keep the centre dim under the clock, date and track card."""
    rng = Random(53)
    im = Image.new("L", (160, 85))
    draw = ImageDraw.Draw(im)
    line, box, poly, dot = draw.line, draw.rectangle, draw.polygon, draw.point
    for y in range(85):
        for x in range(160):
            r = hypot(x - 38, y - 21)
            glow = max(0, 9 - r / 4) + max(0, 4 - hypot(x - 146, y - 40) / 9)
            level = 1 + y / 23 + glow + (0.45 if (x + y) % 2 else 0)
            dot((x, y), min(10, int(level)))
    for k in range(67):
        x, y = rng.randrange(160), rng.randrange(37)
        glow = 3 if k % 5 else round(3 + 2 * sin(tau * (i + k) / 16))
        if x < 53 or y < 16 or x > 110:
            dot((x, y), im.getpixel((x, y)) + glow if im.getpixel((x, y)) < 9 else 9)
    draw.ellipse((23, 6, 53, 36), 14, 12)
    for x, y, r in [
        (42, 11, 2),
        (47, 20, 3),
        (46, 17, 1),
        (39, 25, 2),
        (32, 13, 1),
        (51, 22, 1),
    ]:
        draw.ellipse((x - r, y - r, x + r, y + r), 13)
    # Clouds, flags and fog stay still. Only stars and a few windows pulse.
    for y, shift, length in [
        (8, 0, 9),
        (14, 12, 16),
        (15, 19, 9),
        (25, 8, 18),
        (27, 17, 11),
        (34, 21, 17),
    ]:
        for x in range(160):
            v = (x - shift) % 32
            if v < length:
                shade = im.getpixel((x, y))
                dot((x, y), max(1, shade - (2 if shade > 6 else 1)))
    # Far spires and a valley of pines, lit from behind.
    for x in range(0, 160, 2):
        y = int(47 + 6 * sin(x / 13) - 7 * sin(x / 21)) + rng.randrange(7)
        line((x, y, x, 78), 3, 2)
        line((x, y - 3, x, y), 3)
    for x, y in [
        (96, 37),
        (105, 30),
        (109, 36),
        (118, 18),
        (126, 28),
        (132, 15),
        (149, 23),
        (155, 29),
    ]:
        poly([(x - 4, 63), (x - 3, y + 11), (x, y), (x + 3, y + 11), (x + 4, 63)], 3)
        line((x, y - 3, x, y + 12), 3)
        line((x - 1, y + 13, x - 1, y + 15), 7)
    for y in range(53, 78):
        line((0, y, 159, y), 4 + (y - 53) // 8)
    for k in range(40):
        y = rng.randrange(53, 76)
        x = rng.randrange(160)
        line((x, y, x + rng.randrange(3, 14), y), 5 + (y - 53) // 8)

    def tower(x, top, ledge, w, base, flag=False):
        a, b = x - w, x + w
        box((a, ledge, b, base), 1)
        box((a, ledge, x - 1, base), 2)
        line((b - 1, ledge, b - 1, base), 4)
        line((a, ledge, a, base), 0)
        line((x, top - 3, x, ledge), 0)
        if flag:
            for j in range(1, 10):
                y = top - 3 + round(sin(tau * j / 10))
                line((x + j, y, x + j, y + (2 if j < 6 else 1)), 1)
        poly(
            [(a - 2, ledge), (a, ledge - 4), (x, top), (b, ledge - 4), (b + 2, ledge)],
            0,
        )
        poly([(x, top + 3), (x, ledge - 1), (b, ledge - 1)], 3)
        line((x, top + 1, b, ledge - 3), 6)
        for k in range(0, ledge - top - 3, 4):
            span = k * w // (ledge - top)
            line((x - span, top + k, x + span, top + k), 1)
        for y in (ledge, ledge + 9, ledge + 20):
            if y >= base:
                break
            line((a - 1, y, b + 1, y), 5)
            line((a - 1, y + 1, b + 1, y + 1), 0)
            for col in range(a + 1, b, 3):
                if y + 6 >= base:
                    continue
                line((col, y + 3, col, y + 7), 0)
                c = 10 if (col + ledge + y) % 5 else 4
                if (col + y) % 5 == 0:
                    c += round(2 * sin(tau * (i + col) / 16))
                line((col, y + 4, col, y + 6), c)
        for k in (-1, 1):
            line((x + k * w, ledge - 4, x + k * w, ledge - 1), 0)

    # A stone viaduct joins the two cliffs.
    box((0, 48, 159, 51), 1)
    line((0, 48, 159, 48), 6)
    for x in range(0, 160, 14):
        box((x, 51, x + 2, 78), 1)
        line((x + 3, 51, x + 3, 77), 3)
        poly([(x, 51), (x + 7, 51), (x + 4, 55), (x + 2, 62)], 1)
        poly([(x + 7, 51), (x + 14, 51), (x + 14, 61), (x + 11, 54)], 1)
        line((x, 46, x, 48), 1)
    tower(11, 14, 31, 4, 62)
    tower(38, 11, 30, 4, 59, True)
    tower(49, 23, 36, 3, 58)
    tower(26, 4, 25, 5, 64, True)
    tower(18, 19, 36, 3, 64)
    tower(4, 26, 43, 4, 67)
    tower(139, 13, 34, 5, 64, True)
    tower(151, 21, 42, 6, 68)
    tower(126, 31, 44, 3, 55)
    # West facade, rose window and a pair of tall lancets.
    poly([(19, 63), (19, 42), (31, 28), (43, 42), (43, 63)], 0)
    line([(19, 42), (31, 28), (43, 42)], 6)
    line([(20, 44), (31, 31), (42, 44)], 3)
    box((21, 43, 41, 61), 2)
    for x in (20, 24, 38, 42):
        line((x, 39, x, 60), 4)
        line((x, 36, x, 40), 0)
    draw.ellipse((26, 35, 36, 45), 1, 6)
    draw.ellipse((28, 37, 34, 43), 10, 11)
    for dx, dy in [(3, 0), (2, 2), (0, 3), (-2, 2)]:
        line((31 - dx, 40 - dy, 31 + dx, 40 + dy), 2)
    dot((31, 40), 14)
    for x in (23, 28, 33, 38):
        poly([(x - 1, 58), (x - 1, 49), (x, 46), (x + 1, 49), (x + 1, 58)], 9)
        line((x, 49, x, 58), 1)
        line((x - 1, 52, x + 1, 52), 2)
    # Cliff outlines and foreground firs.
    for x in range(160):
        height = round(54 + min(x, 160 - x) * 0.27 + 2 * sin(x / 5)) + rng.randrange(4)
        if 52 < x < 108:
            height += 10
        line((x, height, x, 84), rng.choice([0, 1, 1, 2]))
        if x % 3 == 0:
            line((x, height, x, height + 3), 4)
    for x in (0, 5, 8, 12, 46, 49, 116, 121, 147, 153, 158):
        y = rng.randrange(46, 62)
        for j in range(5):
            poly(
                [
                    (x, y + j * 4),
                    (x - 2 - j, y + 8 + j * 4),
                    (x + 2 + j, y + 8 + j * 4),
                ],
                0,
            )
    # Negative space for the actual clock and date, including the 12-hour suffix.
    for y in range(17, 51):
        for x in range(32, 128):
            a = min(1, (x - 32) / 24, (128 - x) / 24, (y - 17) / 8, (51 - y) / 6)
            dot((x, y), round(im.getpixel((x, y)) * (1 - 0.65 * a)))
    return im


def build(output):
    (output / "BSI").mkdir(parents=True, exist_ok=True)
    name, count = "home", 16
    _, _, size, period, _ = SLOTS[name]
    frames = [castle(i) for i in range(count)]
    packed = []
    for frame in frames:
        assert frame.size == size and frame.getextrema()[1] <= 15
        raw = frame.tobytes()
        packed.append(bytes(a * 16 + b for a, b in zip(raw[::2], raw[1::2])))
    write_frames(name, output / "BSI", packed)
    preview = [f.point([min(255, 17 * n) for n in range(256)]) for f in frames]
    preview[0].save(
        output / "home.gif",
        save_all=True,
        append_images=preview[1:],
        duration=period,
        loop=0,
        optimize=False,
    )


if __name__ == "__main__":
    from media import ROOT

    build(ROOT / "build/gothic/nocturne")
