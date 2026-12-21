"""Measure speed on simulator screenshots after power cycling."""
from pathlib import Path
import re
from PIL import Image

out = Path(__file__).resolve().parents[1] / 'build/gothic/speed'
assert 'the firmware powered off' in (out / 'settings.log').read_text()
assert (out / 'settings.txt').read_text().splitlines()[-3:] == ['text_speed=fast', 'anim_speed=slow', 'embedded_art=on']


def read(name):
    with Image.open(out / (name + '.bmp')) as im:
        return im.convert('RGB')


def changes(images, box):
    views = [im.crop(box).tobytes() for im in images]
    return sum(a != b for a, b in zip(views, views[1:]))


def text_travel(images):
    # Compare overlapping ink only. A 50 ms capture can span two UI ticks.
    rows = [im.crop((139, 51, 309, 78)).convert('L').point(lambda x: 255 if x > 75 else 0)
            for im in images]
    distance = 0
    for a, b in zip(rows, rows[1:]):
        inner = b.crop((6, 0, 164, 27)).tobytes()
        distance += next(dx for dx in range(6)
                         if a.crop((6 + dx, 0, 164 + dx, 27)).tobytes() == inner)
    return distance


counts = {}
transitions = {}
for mode in ('slow', 'normal', 'fast', 'custom'):
    log = (out / (mode + '.log')).read_text(encoding='utf-8')
    data = [(label, tuple(map(int, row.split()))) for label, row in
            re.findall(r'\[sim\] audio (\w+) ([0-9 ]+)', log)]
    assert [label for label, _ in data] == [f'p{i}' for i in range(100)] + [f'h{i}' for i in range(65)]
    points = [row for _, row in data]
    assert all(seq == points[0][1] and seq and hz == 44100 and not errors and not paused
               for t, seq, frame, hz, errors, paused in points)
    assert all(b[2] > a[2] for a, b in zip(points, points[1:]))
    player = [read(f'{mode}-p{i}') for i in range(100)]
    home = [read(f'{mode}-h{i}') for i in range(65)]
    # Ignore the transition when counting wallpaper changes.
    footer = (0, 155, 320, 170)
    end = home[-1].crop(footer).tobytes()
    settled = next(i for i, im in enumerate(home) if im.crop(footer).tobytes() == end)
    transitions[mode] = points[100 + settled][0] - points[100][0]
    # Measure after all initial holds, before the first reversal.
    counts[mode] = (text_travel(player[40:71]),
                    changes(player, (22, 42, 114, 134)),
                    changes(home[12:], (2, 20, 52, 150)))
    print(mode, 'title pixels, character and background changes:', counts[mode])
print('First settled footer (ms):', transitions)
assert transitions['slow'] > transitions['normal'] > transitions['fast']
assert transitions['custom'] > transitions['normal']
for slow, normal, fast in zip(counts['slow'], counts['normal'], counts['fast']):
    assert 0 < slow < normal < fast
assert min(counts['fast'][0], counts['custom'][0]) > 1.15 * counts['normal'][0]
assert all(a < b for a, b in zip(counts['custom'][1:], counts['normal'][1:]))
for name in ('normal', 'custom'):
    read(name).save(out / (name + '.png'))
