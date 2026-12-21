"""Original monochrome fixtures for testing the three BSI media slots."""
import argparse
from math import cos, pi, sin

from PIL import Image, ImageDraw

from media import ROOT, convert
import nocturne


OUT = ROOT / 'build/gothic/media-demo'


def splash(i):
    im = Image.new('L', (160, 85), 12)
    d = ImageDraw.Draw(im)
    for r in (26, 29, 34, 39):
        d.ellipse((80-r, 42-r, 80+r, 42+r), outline=40 + r)
    for j in range(12):
        angle = j*pi/6 + i*pi/36

        def point(r, offset):
            return (80 + r*cos(angle+offset), 42 + r*sin(angle+offset))

        d.polygon([point(12, 0), point(25, -.18), point(37, 0), point(25, .18)],
                  fill=34 + ((j+i) % 4) * 16, outline=145)
        d.ellipse((*point(39, 0), *(v+1 for v in point(39, 0))), fill=230)
    for x in (20, 140):
        for w in (4, 8, 12):
            d.line([(x-w, 77), (x-w, 31), (x, 12-w//2), (x+w, 31), (x+w, 77)],
                   fill=82+w, width=1)
        d.polygon([(x, 35), (x+3, 43), (x, 51), (x-3, 43)], fill=180)
    return im


def moonlit_roofs(i):
    im = Image.new('L', (160, 85))
    d = ImageDraw.Draw(im)
    for y in range(85):
        d.line((0, y, 159, y), fill=25 + y)
    d.ellipse((113, 9, 142, 38), fill=215)
    d.ellipse((106, 4, 135, 32), fill=31)
    for x, y, h in [(13, 30, 43), (38, 45, 37), (98, 50, 39), (145, 41, 47)]:
        d.polygon([(x-9, 84), (x-9, y+13), (x, y-h//3), (x+9, y+13), (x+9, 84)], fill=14)
        d.line((x, y-h//3, x, y-h//3-7), fill=60)
        d.line((x-3, y-h//3-3, x+3, y-h//3-3), fill=60)
        for t in (0, 9, 18):
            d.line((x, y+15+t, x, y+18+t), fill=140)
    for j in range(18):
        x = (19 * j + 7) % 160
        y = (13 * j + 8 * i) % 85
        d.line((x, y, x-2, y+3), fill=142)
    return im


def dancer(i):
    im = Image.new('L', (46, 46), 10)
    d = ImageDraw.Draw(im)
    phase = (0, 1, 2, 1, 0, -1, -2, -1)[i]
    x, y = 23 + phase, 1 - abs(phase)
    d.ellipse((7, 40, 38, 44), fill=41)
    for s in (-1, 1):
        d.polygon([(x, y+26), (x+s*8, y+29), (x+s*(13+2*phase*s), y+17+phase*s),
                   (x+s*(16+2*phase*s), y+19+phase*s), (x+s*10, y+34)], fill=121, outline=189)
        d.line((x+s*3, y+34, x+s*(6+phase*s), 42), fill=199, width=3)
        d.line((x+s*(6+phase*s), 42, x+s*(10+phase*s), 42), fill=250, width=2)
    d.polygon([(x-7,y+24),(x+7,y+24),(x+11,y+39),(x,y+36),(x-11,y+39)],
              fill=70, outline=174)
    d.polygon([(x-10,y+12),(x-9,y+3),(x-3,y+8),(x+3,y+8),(x+9,y+3),(x+10,y+12),
               (x+10,y+20),(x+5,y+24),(x-6,y+24),(x-10,y+20)], fill=210, outline=246)
    d.rectangle((x-7, y+15, x-3, y+17), fill=18)
    d.rectangle((x+3, y+15, x+7, y+17), fill=18)
    d.polygon([(x, y+25), (x+3, y+29), (x, y+33), (x-3, y+29)], fill=235)
    for j in (0, 1):
        d.point((7+30*j, 10+(i*3+j*5)%14), fill=242)
    return im


def save(name, draw, frames, duration):
    images = [draw(i) for i in range(frames)]
    source = OUT / (name + '.gif')
    images[0].save(source, save_all=True, append_images=images[1:], duration=duration, loop=0)
    convert(source, name, OUT / 'BSI')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--character', help='Local GIF for the native BSI 1.1 character slot')
    args = parser.parse_args()
    (OUT / 'BSI').mkdir(parents=True, exist_ok=True)
    save('splash', splash, 16, 100)
    nocturne.build(OUT)
    if args.character:
        convert(args.character, 'character', OUT / 'BSI', native=True)
    else:
        save('character', dancer, 8, 125)
    moonlit_roofs(2).convert('RGB').save(OUT / 'photo.jpg', quality=92)
    (OUT / 'still' / 'BSI').mkdir(parents=True, exist_ok=True)
    convert(OUT / 'photo.jpg', 'home', OUT / 'still' / 'BSI')
