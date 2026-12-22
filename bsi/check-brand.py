"""Verify BSI personalization after a cold boot and export the simulator gallery."""
from pathlib import Path
import re
from PIL import Image, ImageChops

OUT = Path(__file__).resolve().parents[1] / 'build/gothic/brand'


def frame(name):
    with Image.open(OUT / f'brand-{name}.bmp') as bitmap:
        assert bitmap.size == (320, 170)
        return bitmap.convert('RGB')


def main():
    log = (OUT / 'brand.log').read_text(encoding='utf-8')
    assert 'the firmware powered off' in log
    assert (OUT / 'settings.txt').read_text().splitlines() == ['scroll=off', 'home=off', 'character=off',
            'text_speed=normal', 'anim_speed=normal', 'embedded_art=on']
    first, last = [list(map(int, row.split())) for row in
                   re.findall(r'\[sim\] audio (?:start|end) ([0-9 ]+)', log)]
    assert first[1] == last[1] != 0 and first[3] == last[3] == 44100
    assert first[4] == last[4] and not (first[5] or last[5])
    assert last[2] - first[2] > 2 * first[3]
    for source, box in [('bg', (2, 20, 52, 150)), ('still', (22, 42, 114, 134)),
                        ('still', (139, 51, 309, 120))]:
        a, b = [frame(source + str(i)).crop(box) for i in range(2)]
        assert len(a.getcolors(65536)) > 1 and a.tobytes() == b.tobytes(), (source, box)
    assert ImageChops.difference(frame('still0'), frame('still1')).crop((6, 140, 260, 153)).getbbox()
    assert frame('on').crop((260, 54, 300, 128)).tobytes() != frame('off').crop((260, 54, 300, 128)).tobytes()
    assert frame('modern').crop((0, 24, 320, 150)).tobytes() == frame('retro').crop((0, 24, 320, 150)).tobytes()
    sheet = Image.new('RGB', (648, 526), '#252525')
    for i, name in enumerate(('home', 'about', 'on', 'off', 'modern', 'retro')):
        im = frame(name)
        im.save(OUT / f'brand-{name}.png')
        sheet.paste(im, (328 * (i % 2), 178 * (i // 2)))
    sheet.save(OUT / 'preview.png')
    print('Cold boot, static wallpaper, character, metadata and advancing audio OK')


if __name__ == '__main__':
    main()
