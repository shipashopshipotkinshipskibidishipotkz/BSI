"""Verify navigation and simulator audio samples, then assemble the recorded frames."""
from pathlib import Path
import re

from PIL import Image, ImageChops


OUT = Path(__file__).resolve().parents[1] / 'build/gothic'
STEPS = {
    'home': 1, 'player': 2, 'library': 3, 'playlists': 4, 'settings': 5,
    'right-edge': 5, 'back-playlists': 4, 'back-library': 3, 'back-player': 2,
    'back-home': 1, 'left-edge': 1,
}


def frame(name):
    with Image.open(OUT / f'tab-{name}.bmp') as bitmap:
        image = bitmap.convert('RGB')
    assert image.size == (320, 170), name
    return image


def active_tab(image):
    tabs = [i + 1 for i in range(5) if min(image.getpixel((i * 64 + 5, 157))) > 180]
    assert len(tabs) == 1, tabs
    return tabs[0]


def assert_gray(image):
    # RGB565 rounds green differently from red and blue.
    assert all(max(color) - min(color) <= 9 for color in image.getdata()), 'colour pixel'


def check_audio():
    pattern = r'\[sim\] audio ([\w-]+) (\d+) (\d+) (\d+) (\d+) (\d+) (\d+)'
    raw = re.findall(pattern, (OUT / 'tabs.log').read_text(encoding='utf-8'))
    assert [row[0] for row in raw] == ['start', *STEPS, 'end'], raw
    points = [tuple(map(int, row[1:])) for row in raw]
    start_time, seq, start_sample, rate, underruns, _ = points[0]
    assert seq and rate and start_sample
    for (prev, curr) in zip(points, points[1:]):
        assert curr[1] == seq and curr[3] == rate, 'track switched'
        assert curr[4] == underruns and not curr[5], 'underrun or pause'
        assert curr[2] > prev[2], 'playback time did not advance'
    end_time, _, end_sample, _, _, _ = points[-1]
    played = (end_sample - start_sample) / rate
    assert abs(played - (end_time - start_time) / 1000) < 0.25, 'gap in the sample clock'
    print(f'{played:.2f} s of continuous playback, 0 new underruns, track {seq}')


def main():
    start = frame('player-start')
    assert active_tab(start) == 2
    frames, durations = [start], [520]
    static = []
    for name, tab in STEPS.items():
        end = frame(name + '-end')
        assert_gray(end)
        assert active_tab(end) == tab, name
        if name in ('right-edge', 'left-edge'):
            continue
        section = [frame(f'{name}-{i:02}') for i in range(12)]
        assert len({im.crop((0, 27, 320, 153)).tobytes() for im in section}) >= 5, name
        frames.extend(section + [end])
        durations.extend([30] * len(section) + [360])
        if not name.startswith('back-'):
            static.append(end)
    assert active_tab(frame('interrupted')) == 1
    reduced = frame('reduced-early')
    assert active_tab(reduced) == 2
    assert not ImageChops.difference(reduced, frame('reduced-end')).getbbox(), 'animation ran with motion off'
    check_audio()
    frames[0].save(OUT / 'gothic-tabs.gif', save_all=True, append_images=frames[1:],
                   duration=durations, loop=0, disposal=1)
    strip = Image.new('RGB', (3*324, 2*174), '#202020')
    for i, image in enumerate(static):
        strip.paste(image, ((i % 3) * 324, (i // 3) * 174))
    strip.save(OUT / 'gothic-tabs.png')
    print('Five tabs, both directions, both edges, interruption and reduced motion OK')


if __name__ == '__main__':
    main()
