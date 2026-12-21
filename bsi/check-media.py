"""Verify and publish the screenshots captured by the BSI firmware simulator."""
from pathlib import Path
import re

from PIL import Image, ImageChops, ImageDraw, ImageFont


OUT = Path(__file__).resolve().parents[1] / 'build/gothic'
ACTOR = (22, 42, 114, 134)
SKY = (2, 20, 52, 150)
INTRO = (100, 58, 220, 111)


def frame(name):
    with Image.open(OUT / f'media-{name}.bmp') as bitmap:
        image = bitmap.convert('RGB')
    assert image.size == (320, 170), name
    assert all(max(pixel) - min(pixel) <= 9 for pixel in image.getdata()), name + ' has colored pixels'
    return image


def section(name, count):
    return [frame(f'{name}-{i:02}') for i in range(count)]


def variants(images, box):
    return len({im.crop(box).tobytes() for im in images})


def audio_check():
    pattern = r'\[sim\] audio (\w+) (\d+) (\d+) (\d+) (\d+) (\d+) (\d+)'
    data = re.findall(pattern, (OUT / 'media.log').read_text(encoding='utf-8'))
    assert [row[0] for row in data] == ['start', 'dancer', 'home', 'return'], data
    samples = [tuple(map(int, row[1:])) for row in data]
    timestamp, track, first, rate, dropped, _ = samples[0]
    assert track and first and rate
    for prev, current in zip(samples, samples[1:]):
        assert current[1] == track and current[3] == rate, 'track changed'
        assert current[4] == dropped and not current[5], 'unexpected pause or audio underrun'
        assert current[2] > prev[2], 'playback stalled'
    played = (samples[-1][2] - first) / rate
    assert abs(played - (samples[-1][0] - timestamp) / 1000) < .25, 'sample clock gap'
    print(f'{played:.2f} s of continuous FLAC playback, no new SDL underruns')


def main():
    splash = section('splash', 11)
    home = section('idle', 8)
    dancer = section('dancer', 15)
    background = section('background', 12)
    resumed = section('resumed', 6)
    pause = [frame('paused-0'), frame('paused-1')]
    photo = [frame('photo-0'), frame('photo-1')]
    default = [frame(f'default-{i}') for i in range(3)]
    fallback_home = [frame('fallback-home'), frame('fallback-home-2')]
    covers = {}
    recent = {}
    for kind in ('56', '112', 'both'):
        pair = [frame(f'cover-{kind}-{i}') for i in range(2)]
        assert variants(pair, ACTOR) == 1, f'{kind} cover moved'
        assert variants([pair[0], dancer[0]], ACTOR) == 2, f'{kind} cover priority'
        covers[kind] = pair[0].crop(ACTOR).tobytes()
        tile = frame('recent-' + kind).crop((58, 112, 90, 144))
        assert len(tile.getcolors(1024)) > 4, f'{kind} missing Home thumbnail'
        recent[kind] = tile.tobytes()
    assert covers['56'] != covers['112'] == covers['both'], 'Player should prefer 112'
    assert recent['112'] != recent['56'] == recent['both'], 'Home should prefer 56'
    clocks = [frame('clock-' + mode).crop((104, 49, 216, 75)) for mode in ('12', '24', 'off')]
    assert clocks[0].tobytes() != clocks[1].tobytes()
    assert all(c.getextrema()[0][1] > 200 for c in clocks[:2])
    assert clocks[2].getextrema()[0][1] < 160, 'Clock Off'
    print('12/24/Off clocks, Player and Home with 56, 112 and both covers OK')
    assert variants(splash, (46, 1, 114, 47)) >= 5, 'splash animation missing'
    assert variants(splash[2:8], (104, 63, 216, 107)) == 1, 'BSI logo moved'
    assert min(home[0].getpixel((5, 157))) > 180, 'splash looped instead of opening Home'
    assert variants(home, SKY) >= 4, 'idle background animation missing'
    assert variants(background, SKY) >= 5, 'background stalled during audio'
    assert variants(dancer, ACTOR) >= 5, 'character animation missing'
    assert variants(pause, ACTOR) == 1, 'character moved during pause'
    assert variants(resumed, ACTOR) >= 3, 'character did not resume'
    assert variants([frame('asleep-0'), frame('asleep-1')], ACTOR) == 1, 'character moved with screen off'
    assert variants(photo, SKY) == 1 and variants([photo[0], home[0]], SKY) == 2, 'still photo'
    assert variants(fallback_home, SKY) == 1 and variants([fallback_home[0], photo[0]], SKY) == 2, 'home fallback'
    assert variants(default, ACTOR) >= 2 and variants([default[0], dancer[0]], ACTOR) == 2, 'character fallback'
    assert ImageChops.difference(frame('fallback-splash').crop(INTRO), splash[3].crop(INTRO)).getbbox(), 'splash fallback'
    assert min(frame('skip').getpixel((5, 157))) > 180, 'press did not skip splash to home'
    audio_check()

    frames = splash + home + dancer + pause + resumed
    timing = [100] * len(splash) + [200] * len(home) + [125] * len(dancer) + [500] * len(pause) + [125] * len(resumed)
    frames[0].save(OUT / 'bsi-user-media.gif', save_all=True, append_images=frames[1:],
                   duration=timing, loop=0, disposal=1)

    cells = [('Заставка GIF', splash[4]), ('Фон GIF', home[2]), ('Персонаж GIF', dancer[10]),
             ('Статичное фото', photo[0]), ('Персонаж на паузе', pause[0]), ('Стандартный персонаж', default[0])]
    sheet = Image.new('RGB', (1008, 410), '#1a1a1a')
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype('arial.ttf', 15)
    except OSError:
        font = ImageFont.truetype('DejaVuSans.ttf', 15)
    for i, (label, image) in enumerate(cells):
        x, y = 8 + i % 3 * 336, 7 + i // 3 * 205
        draw.text((x, y), label, font=font, fill='#ededed')
        sheet.paste(image, (x, y + 22))
    sheet.save(OUT / 'bsi-user-media.png')
    print('Boot skip, grayscale, animation, pause, screen off, still photo and fallbacks OK')


if __name__ == '__main__':
    main()
