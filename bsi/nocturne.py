"""Native BSI pixel animations. Palette indices are the actual 4-bit panel levels."""

from math import hypot, sin, tau
from random import Random

from PIL import Image, ImageDraw

from media import SLOTS, write_frames


def storkyrkan(i):
    """Gamla Stan in moonlight. Draw natively in the HOME.BSM palette."""
    rng = Random(53)
    im = Image.new("L", (160, 85))
    draw = ImageDraw.Draw(im)
    line, box, poly, dot = draw.line, draw.rectangle, draw.polygon, draw.point
    phase = tau * i / 16
    for y in range(85):
        for x in range(160):
            halo = max(0, 12 - hypot(x - 34, y - 20) / 3)
            dusk = max(0, 6 - abs(y - 48) / 8)
            level = 1 + max(halo, dusk) + ((x + y) % 2) * 0.55
            dot((x, y), int(level))
    for k in range(98):
        x, y = rng.randrange(160), rng.randrange(38)
        if x < 49 or y < 16 or x > 110:
            dot((x, y), min(13, im.getpixel((x, y)) + round(4 + 3 * sin(phase + k))))
    draw.ellipse((20, 6, 48, 34), 15, 13)
    for x, y, r in [(40, 13, 2), (43, 21, 3), (35, 18, 1), (32, 27, 2), (37, 24, 1)]:
        draw.ellipse((x - r, y - r, x + r, y + r), 13)
    for x, y, w in [(0, 14, 14), (3, 15, 17), (41, 12, 24), (45, 11, 12),
                    (31, 26, 28), (39, 25, 16), (119, 30, 25), (125, 29, 12)]:
        for j in range(x, x + w):
            dot((j, y), max(1, im.getpixel((j, y)) - 3))

    # Rooftops across the water, with a distant church spire.
    for x in range(0, 160, 4):
        y = rng.randrange(45, 53)
        box((x, y, x + 3, 70), 4)
        line((x + 1, y - 2, x + 1, y), 4)
    poly([(116, 52), (120, 40), (121, 21), (123, 40), (127, 52)], 2)
    for x, top, w in [(110, 53, 12), (121, 44, 13), (134, 38, 14), (148, 42, 13)]:
        box((x, top, x + w - 1, 69), 3, 1)
        mid = x + w // 2
        for step in range(4):
            box((x + step + 1, top - step * 2 - 2, x + w - step - 2, top - step * 2), 3, 1)
        line((mid, top - 12, mid, top - 6), 1)
        for z in range(x + 2, x + w - 1, 4):
            for y in range(top + 2, 67, 6):
                box((z, y, z + 1, y + 3), 1)
                if rng.randrange(3):
                    line((z, y, z, y + 2), round(8 + 2 * sin(phase + z + y)))
        line((x, top, x, 68), 7)

    # Steep nave roof, ribs and pointed windows behind the tower.
    poly([(-4, 51), (4, 35), (44, 35), (59, 52)], 1)
    for x in range(6, 46, 4):
        line((x, 36, x + 9, 51), 3)
    line((4, 35, 44, 35), 7)
    box((0, 51, 56, 70), 3, 1)
    line((0, 52, 56, 52), 7)
    for x in range(3, 55, 7):
        line((x - 3, 50, x - 3, 68), 5)
        poly([(x - 2, 66), (x - 2, 58), (x, 55), (x + 2, 58), (x + 2, 66)], 0)
        for j in (-1, 1):
            line((x + j, 59, x + j, 65), round(8 + 3 * sin(phase + x + j)))
            dot((x + j, 62), 2)

    # Storkyrkan: gilded vane, tapering copper spire, curved cap,
    # four pinnacles, black clock faces and the louvred belfry.
    line((21, 2, 21, 22), 0)
    line((18, 4, 25, 4), 2)
    poly([(24, 3), (27, 4), (24, 5)], 9)
    draw.ellipse((20, 6, 22, 8), 11)
    for y, w in enumerate([1, 1, 1, 1, 1, 2, 2, 2, 3, 3, 4, 5, 6, 7, 8, 8, 8, 7, 7, 8], 9):
        line((21 - w, y, 21 + w, y), 0)
        line((21, y, 20 + w, y), 3)
        dot((20 + w, y), 7)
    box((9, 30, 33, 69), 2, 0)
    box((16, 29, 32, 68), 5)
    for x in [9, 15, 32]:
        line((x, 22, x, 30), 0)
        draw.ellipse((x - 1, 24, x + 1, 26), 1)
        dot((x, 24), 9)
        for dx in (0, 2):
            line((x + dx, 31, x + dx, 68), 1 if dx else 7)
    for y in (28, 31, 44, 56, 67):
        line((7, y, 35, y), 0)
        line((8, y + 1, 34, y + 1), 7)
    draw.ellipse((17, 32, 31, 46), 0, 9)
    draw.ellipse((9, 33, 14, 45), 0, 6)
    for k in range(12):
        a = tau * k / 12
        dot((24 + round(5 * sin(a)), 39 - round(5 * sin(a + tau / 4))), 12)
    line([(21, 37), (24, 39), (27, 36)], 15)
    line((11, 36, 12, 39), 10)
    for x in (11, 20, 27):
        draw.rounded_rectangle((x - 1, 48, x + 2, 55), 2, 0)
        for y in (50, 52, 54):
            line((x, y, x + 1, y), 6)
    draw.arc((18, 58, 30, 72), 180, 360, 9)
    draw.rounded_rectangle((20, 60, 28, 72), 4, 0)

    # Quay and the broken reflections of the windows.
    box((0, 68, 159, 84), 1)
    line((0, 69, 159, 69), 4)
    for k in range(125):
        x, y = rng.randrange(160), rng.randrange(71, 84)
        v = 5 if abs(x - 26) < 14 or x > 130 else 2
        line((x, y, x + rng.randrange(1, 7), y), round(v * (0.8 + 0.4 * sin(phase + k))))
    # Keep the clock and date legible, including the 12-hour suffix.
    for y in range(16, 53):
        for x in range(34, 128):
            a = min(1, (x - 34) / 17, (128 - x) / 17, (y - 16) / 9, (53 - y) / 6)
            dot((x, y), round(im.getpixel((x, y)) * (1 - 0.75 * a)))
    return im


def build(output):
    (output / "BSI").mkdir(parents=True, exist_ok=True)
    name, count = "home", 16
    _, _, size, period, _ = SLOTS[name]
    frames = [storkyrkan(i) for i in range(count)]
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
