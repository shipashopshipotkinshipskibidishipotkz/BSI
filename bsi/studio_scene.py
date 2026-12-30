"""Preview the same template and media that will be installed on the player."""
from functools import lru_cache
from math import sin, tau
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from nocturne import storkyrkan
from media import SLOTS, raster
from studio_media import unpack
from studio_template import Template, encode_bsm, decode_bsm
from studio_preview import panel_picture, render

IMAGES = Path(getattr(sys, '_MEIPASS', Path(__file__).resolve().parents[1])) / 'docs/images'
TIMING = {'slow': (100, 300, 190), 'normal': (100, 200, 125), 'fast': (100, 150, 90)}


@lru_cache(maxsize=1)
def samples():
    sky, pulse = [], []
    for i in range(16):
        raw = storkyrkan(i).tobytes()
        sky.append(bytes(a*16 + b for a,b in zip(raw[::2], raw[1::2])))
        im = Image.new('L', (92, 92), 16)
        d = ImageDraw.Draw(im)
        for j in range(11):
            a = tau*i/16 + j*0.8
            h = round(3 + (1 + sin(a))*10 + (1 + sin(a*2))*5)
            x = 9+7*j
            d.rounded_rectangle((x,46-h,x+4,46+h), 2, 245-abs(5-j)*22)
        pulse.append(raster(im, 'character', im.size))
    return dict(home=encode_bsm('home', sky), splash=encode_bsm('splash', sky),
                character=encode_bsm('character', pulse, True))


def starter():
    t = Template('Лунная ночь', media=samples().copy())
    t.profile.style.flags = 4
    t.profile.settings.update(home='on', character='on', anim_speed='normal', embedded_art='on')
    return t


@lru_cache(maxsize=12)
def frames(slot, data):
    if slot == 'photo':
        return [unpack(data, 'home', False)]
    items, native = decode_bsm(slot, data)
    return [unpack(frame, slot, native) for frame in items]


def cover(profile):
    items = [e for e in profile.layout.screens.get('np', ()) if e.kind == 'cover']
    return next((e for e in items if not e.hidden), items[0] if items else None)


def can_show_gif(profile):
    e = cover(profile)
    return bool(e and not e.hidden and e.nums[2] == 92)


def slot_for(profile, section, has_art):
    flags = profile.style.flags
    if section == 'idle':
        return 'photo' if flags & 8 else 'home'
    if section == 'boot':
        return 'splash'
    if section == 'np' and can_show_gif(profile) and (flags & 16 or not has_art and not flags & 32):
        return 'character'
    return None


def interval(profile, slot):
    if slot not in SLOTS or profile.settings.get(slot) == 'off':
        return 0
    return TIMING[profile.settings.get('anim_speed', 'normal')][SLOTS[slot][0]]


def scene(template, section, art, index=0, selected=None):
    profile = template.profile
    slot = slot_for(profile, section, art is not None)
    images = frames(slot, template.media[slot]) if slot in template.media else []
    picture = images[index % len(images)] if images else None
    if slot is not None:
        return preview_media(profile,slot,picture,art,selected)
    return render(profile,section,None,art,selected)


def preview_media(profile,slot,picture,art,selected=None):
    """Same screen compositing for the editor and an installed template."""
    if slot == 'splash':
        im = Image.new('RGB', profile.size, 'black')
        panel_picture(im, picture or Image.new('L', (160,85), 12))
        x, y = im.width // 2, im.height // 2
        if not profile.style.flags & 1:
            d = ImageDraw.Draw(im)
            d.rectangle((x-57,y-25,x+56,y+24), fill='#080808', outline='#cdcdcd')
            d.text((x,y-1), 'BSI', 'white', font=ImageFont.truetype('segoeuib.ttf',28), anchor='mm')
        return im.resize((im.width*2, im.height*2), Image.Resampling.NEAREST), []
    if slot == 'character':
        return render(profile,'np',None,picture,selected,custom_picture=True)
    return render(profile,'idle',picture,art,selected)
