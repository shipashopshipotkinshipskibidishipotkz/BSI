"""Approximate Gothic mock-up for the editor. Geometry follows the active firmware orientation."""
from functools import lru_cache
import struct

from PIL import Image, ImageDraw, ImageFont, ImageColor

from studio_theme import SECTIONS, rgb, rgb565


@lru_cache(maxsize=32)
def cover_tone(samples):
    """Same 28 × 28 sample grid and weighted hue bins as cover.c."""
    tones = (0xfc30, 0xfd6d, 0xfed0, 0xc76d, 0x7f31, 0x76f9,
             0x6f3f, 0x657f, 0x8cdf, 0xbc9f, 0xf49e, 0xfc57)
    weights = [0] * len(tones)
    best = 0
    for r, g, b in struct.iter_unpack('BBB', samples):
        r, g, b = r >> 3, g >> 3, b >> 3
        hi = max(r, g, b)
        d = hi - min(r, g, b)
        if hi < 6 or d < 4:
            continue
        h = 12*d + 2*(g-b) if hi == r else 4*d + 2*(b-r) if hi == g else 8*d + 2*(r-g)
        index = (h + d//2) // d % 12
        weights[index] += d * (hi + 8)
        if weights[index] > weights[best]:
            best = index
    return tones[best] if weights[best] >= 1800 else 0


def live_colors(profile, art):
    colors = dict(profile.colors)
    if art is None or profile.settings.get('palette') != 'on':
        return colors
    thumb = art.convert('RGB').resize((56, 56), Image.Resampling.BOX)
    samples = thumb.transform((28, 28), Image.Transform.AFFINE, (2, 0, -0.5, 0, 2, -0.5))
    tone = cover_tone(samples.tobytes())
    if tone:
        for key in ('accent', 'bar_fill', 'scroll', 'sel_line'):
            colors[key] = rgb(str(tone))
        colors['on_accent'] = rgb('0x0842')
        # Integer RGB565 interpolation, matching cover_mix in cover_scale.h.
        for key, weight in (('background', 2), ('surface', 3), ('sel_bg', 7)):
            base = rgb565(colors[key])
            value = 0
            for shift, mask in ((11, 31), (5, 63), (0, 31)):
                a, b = (base >> shift) & mask, (tone >> shift) & mask
                value |= ((a * (32 - weight) + b * weight + 16) >> 5) << shift
            colors[key] = rgb(str(value))
    return colors

WORDS = dict(title='Ночные огни', artist='Lumen', album='Polar', facts='FLAC   24 / 96', elapsed='1:42',
             total='4:08', battery='93%', date='Tuesday 22 December', lyric='Город засыпает',
             line1='Resume playback?', line2='From the last position', label='Brightness', value='6',
             min='1', max='8', note='Display', band='1 kHz', entry='Evening', hint='PLAY     Select',
             upnum='01', upnext='Afterglow', codec='FLAC', year='2026', queue='2 / 8', next='Afterglow',
             format='24 / 96', remaining='-2:26', kbps='1700 kbps', song='Ночные огни')
WORDS_RU = dict(WORDS, date='Вторник 22 декабря', line1='Продолжить?', line2='С последней позиции',
                label='Яркость', note='Экран', entry='Вечер', hint='PLAY     Выбрать',
                nolyrics='Нет текста', endqueue='Конец очереди')
SIZES = dict(s8=10, b13=13, m13=13, gothic=14, px=13, t17=17, d28=28)


@lru_cache(maxsize=10)
def face(name):
    return ImageFont.truetype('segoeuib.ttf' if name in ('m13', 'gothic') else 'segoeui.ttf',
                              SIZES.get(name, 13))


@lru_cache(maxsize=3)
def bitmap_font(data):
    """Decode a validated GOTHIC.BIN, including fonts reloaded from a template."""
    count, stride = struct.unpack_from('<II', data, 8)
    result = {}
    for i in range(count):
        low, high, pos = struct.unpack_from('<III', data, 16+12*i)
        for ch in range(low, high+1):
            step, w, h, dx, dy = struct.unpack_from('<BBBbb', data, pos)
            if step:
                mask = None
                if w and h:
                    rows = data[pos+8:pos+8+h*2]
                    raw = bytes(b for a,b in zip(rows[::2], rows[1::2]) for b in (b,a))
                    mask = Image.frombytes('1', (16,h), raw).crop((0,0,w,h))
                result[chr(ch)] = (step, dx, dy, mask)
            pos += stride
    return result


def panel_picture(canvas, picture):
    # Raw backgrounds and bootscreens always have a 320 x 170 source.
    source = picture.resize((320, 170), Image.Resampling.NEAREST)
    if canvas.width == 170:
        canvas.paste(source.crop((75, 0, 245, 170)), (0, 75))
    else:
        canvas.paste(source)


def tab_icon(draw, x, y, index, ink):
    # Same five destinations and positions as gothic_tabs.c.
    if index == 0:
        draw.line([(x,y+5),(x+5,y),(x+11,y+5)], ink)
        draw.rectangle((x+2,y+5,x+9,y+10), outline=ink)
        draw.line((x+5,y+7,x+5,y+10), ink)
    elif index == 1:
        draw.line([(x+3,y+9),(x+3,y+2),(x+10,y),(x+10,y+7)], ink, 2)
        for dx,dy in [(0,8),(7,6)]:
            draw.ellipse((x+dx,y+dy,x+dx+3,y+dy+3), fill=ink)
    elif index == 2:
        for i in (0, 4):
            draw.rectangle((x+i,y+1,x+i+2,y+10), outline=ink)
        draw.line((x+8,y+1,x+11,y+10), ink, 2)
    elif index == 3:
        for i in (1, 5, 9):
            draw.point((x,y+i), ink)
            draw.line((x+3,y+i,x+10,y+i), ink)
    else:
        draw.ellipse((x+1,y+1,x+10,y+10), outline=ink, width=2)
        draw.ellipse((x+5,y+5,x+6,y+6), fill=ink)
        for a,b in [(0,5),(10,5),(5,0),(5,10)]:
            draw.rectangle((x+a,y+b,x+a+1,y+b+1), fill=ink)


def render(profile, section, backdrop, art, selected=None, custom_picture=False):
    """Render a representative state with visible bounds for drag selection."""
    colors = live_colors(profile, None if custom_picture else art)
    colors.update(tone=colors['accent'], panel=colors['surface'])
    layout = profile.layout.screens
    ru = profile.settings.get('language', 'ru') == 'ru'
    clock = {'off': '', '24': '16:17', '12': '4:17 PM'}[profile.settings.get('clock', '12')]
    width, height = profile.size
    footer = 302 if profile.portrait else 154
    canvas = Image.new('RGB', profile.size, colors['background'])
    d = ImageDraw.Draw(canvas)
    bounds = []
    select_rect = None

    def gradient(y, h, role, x=0, w=width):
        if role not in colors:
            role = 'sel_bg'
        ramp = Image.new('RGB', (1, 2), colors[role])
        ramp.putpixel((0, 1), ImageColor.getrgb(colors.get(role+'2', colors[role])))
        canvas.paste(ramp.resize((w, h)), (x, y))

    def words(x, y, w, text, key, color, align='l'):
        font = profile.heading if key == 'gothic' and profile.heading else face(key)
        if not text or w < 1:
            return
        if key == 'gothic' and 'GOTHIC.BIN' in profile.fonts:
            glyphs = bitmap_font(profile.fonts['GOTHIC.BIN'])
            if all(ch in glyphs for ch in text):
                length = 0
                for i, ch in enumerate(text):
                    if length + glyphs[ch][0] > w:
                        text = text[:i]
                        break
                    length += glyphs[ch][0]
                x += {'r': w-length, 'c': (w-length)//2}.get(align, 0)
                for ch in text:
                    step, dx, dy, mask = glyphs[ch]
                    if mask is not None:
                        d.bitmap((x+dx,y+dy), mask, fill=color)
                    x += step
                return
        x += {'r': w, 'c': w//2}.get(align, 0)
        anchor = {'r': 'rs', 'c': 'ms'}.get(align, 'ls')
        while text and font.getlength(text) > w:
            text = text[:-1]
        d.text((x, y), text, color, font=font, anchor=anchor)

    gradient(0, height, 'background')
    if section == 'idle' and backdrop is not None:
        panel_picture(canvas, backdrop)

    def group(screen, offset=0, row=0):
        nonlocal select_rect
        right = width-8
        for e in layout.get(screen, []):
            if e.hidden or e.kind in ('height', 'row'):
                continue
            k, a = e.kind, e.attrs
            field = a.get('field', '')
            if field in ('nolyrics', 'endqueue') and e is not selected:
                continue
            x, y, w, h = e.rect()
            if len(e.nums) >= 3 and w <= 0 or len(e.nums) == 4 and h <= 0:
                continue
            y += offset
            fn = a.get('font', 'b13')
            align = a.get('align', 'l')
            role = a.get('color', 'text')
            color = colors.get(role, colors['text'])
            text = (WORDS_RU if ru else WORDS).get(field, a.get('text', '').strip('"'))
            if ru and not field:
                text = {'Up next': 'Далее', 'Name': 'Имя'}.get(text, text)
            if field == 'clock':
                text = clock
            if field in ('upnext', 'upnum', 'lyric', 'letter'):
                pos = int(a.get('at', '0'))
                if field == 'upnext':
                    text = ['Afterglow', 'Огни города', 'Nightfall'][pos % 3]
                elif field == 'upnum':
                    text = f'{1+pos:02}'
                elif field == 'letter':
                    text = chr(69 + (pos % 26))
                elif field == 'lyric':
                    text = ['Город засыпает', 'Тихий снег', 'Лёд на воде', 'Свет в окне'][pos % 4]
            if k == 'part':
                text = dict(percent='93%', clock=clock, volume='−40', play='1:42').get(e.part, '')
                w = dict(battery=21, output=12, lock=10).get(e.part, int(face(fn).getlength(text))+2)
                right -= w
                x = right
                if e.part == 'battery':
                    d.rectangle((x, y-9, x+18, y-1), outline=color)
                    d.rectangle((x+2, y-7, x+15, y-3), fill=color)
                    d.rectangle((x+19, y-6, x+20, y-4), fill=color)
                elif e.part == 'output':
                    d.rectangle((x, y-7, x+3, y-4), fill=color)
                    d.polygon([(x+2,y-6), (x+7,y-10), (x+7,y-1)], fill=color)
                    d.arc((x+4, y-10, x+11, y-2), -55, 55, fill=color)
                elif e.part == 'lock':
                    d.rectangle((x, y-6, x+8, y), fill=color)
                    d.arc((x+1, y-10, x+7, y-2), 180, 360, fill=color)
                elif e.part == 'play':
                    right -= 11
                    d.polygon([(right,y-9), (right+6,y-5), (right,y-1)], fill=color)
                right -= int(a.get('gap', 0))
            if k == 'title':
                text = ('Медиатека' if ru else 'Library') if section in ('header', 'list') else ('Плеер' if ru else 'Player')
                w = max(1, right-x)
            if k == 'label':
                text = (('Все треки', 'Альбомы', 'Исполнители', 'Жанры', 'Годы', 'Папки', 'Избранное') if ru else
                        ('All songs', 'Albums', 'Artists', 'Genres', 'Years', 'Folders', 'Favourites'))[row % 7]
            if k == 'value':
                text, align = ('180', '15', '8', '2', '4', '10', '7')[row % 7], 'r'
            if k in ('label', 'value') and row == 0:
                color = colors.get(a.get('on', 'sel_text'), color)
            rect = (x, y, x + max(w, 1)-1, y + max(h, 1)-1)
            if k == 'recent' and profile.style.flags & 2:
                continue
            if k in ('text', 'title', 'part', 'value', 'label', 'badge'):
                w = w or 60
                words(x, y, w, text, fn, color, align)
                rect = (x, y-SIZES.get(fn, 13), x+w-1, y+1)
            elif k in ('frame', 'box', 'select'):
                if k == 'select' and row:
                    continue
                outline = k == 'frame' or a.get('style') == 'outline'
                style = colors.get('sel_style', 'gradient')
                if k == 'select' and not outline and style == 'gradient':
                    gradient(y, h, role, x, w)
                else:
                    outline = outline or k == 'select' and style == 'outline'
                    d.rectangle(rect, fill=None if outline else color, outline=color)
                if k == 'select' and 'sel_line' in colors:
                    d.line((x,y,x+w-1,y), fill=colors['sel_line'])
            elif k == 'bar':
                fill = colors.get(a.get('color', 'bar_fill'), color)
                track = colors.get(a.get('track', 'bar_track'), color)
                if screen in ('spectrum', 'eq'):
                    count = 24 if screen == 'spectrum' else 10
                    for i in range(count):
                        hh = max(1, (7 + i*7 % 15)*h//23)
                        start = x+i*w//count
                        d.rectangle((start, y+h-hh, max(start,x+(i+1)*w//count-2), y+h-1), fill=fill)
                else:
                    d.rectangle(rect, fill=track)
                    d.rectangle((x, y, x+w*(93 if screen == 'idle' else 41)//100, y+h-1), fill=fill)
            elif k == 'cover':
                if art is None:
                    d.rectangle(rect, fill=color)
                    words(x, y+w//2+10, w, 'Н', 'd28', colors['background'], 'c')
                else:
                    thumb = art
                    if not custom_picture and art.mode != 'L' and a.get('tint') in ('1','gray'):
                        from PIL import ImageOps
                        lo, hi = colors['background'], colors['text']
                        if a.get('tint') == '1':
                            lo, hi = hi, lo
                        thumb = ImageOps.colorize(art.convert('L'),lo,hi)
                    method = Image.Resampling.NEAREST if art.mode == 'L' else Image.Resampling.BILINEAR
                    canvas.paste(thumb.resize((w, w), method), (x, y))
            elif k in ('chev', 'mark', 'icon'):
                if k == 'chev':
                    d.line([(x+2,y), (x+6,y+4), (x+2,y+8)], fill=color)
                else:
                    d.line([(x+4,y+9), (x+4,y+2), (x+10,y), (x+10,y+7)], fill=color, width=2)
                    d.ellipse((x,y+8,x+4,y+11), fill=color)
                    d.ellipse((x+6,y+6,x+10,y+9), fill=color)
                rect = (x, y, x+12, y+12)
            elif k == 'scroll':
                rect = (x, offset, x+1, offset+45)
                if not row:
                    d.rectangle(rect, fill=color)
            if screen == section and not row:
                bounds.append((rect, e))
                if e is selected:
                    select_rect = rect

    if section != 'idle':
        hh = next((e.nums[0] for e in layout.get('header', []) if e.kind == 'height'), 26)
        gradient(0, hh, 'header_bg')
        group('header')
    if section in ('list', 'header'):
        rh = next((e.nums[0] for e in layout.get('list', []) if e.kind == 'row'), 25)
        for i in range(max(1, (footer-hh)//rh)):
            group('list', hh+1+i*rh, i)
    elif section in SECTIONS:
        group(section)
    if section == 'idle' and art is not None and not profile.style.flags & 2:
        thumb = art if profile.style.flags & 4 else art.convert('L')
        xy = (profile.style.x, profile.style.y)
        if profile.portrait:
            xy = next((tuple(e.nums) for e in layout.get('idle', ()) if e.kind == 'recent' and not e.hidden), (11,252))
        canvas.paste(thumb.resize((32,32), Image.Resampling.BILINEAR), xy)
    if section in ('idle', 'np', 'list', 'header', 'lyrics', 'spectrum', 'next'):
        active = dict(idle=0, header=2, list=2).get(section, 1)
        d.rectangle((0, footer, width-1, height-1), fill=colors['header_bg'], outline=colors['divider'])
        tabs = (('Главная', 'Плеер', 'Медиа', 'Списки', 'Опции') if ru else
                ('Home', 'Player', 'Library', 'Playlists', 'Settings'))
        for i, caption in enumerate(tabs):
            slot = width // 5
            x = i * slot
            if i == active:
                d.rectangle((x+2, footer+2, x+slot-3, height-2), fill=colors['accent'])
                d.rectangle((x+slot//2-6, footer-1, x+slot//2+5, footer+1), fill=colors['accent'])
            ink = colors['on_accent' if i == active else 'text_dim']
            if profile.portrait:
                tab_icon(d, x+11, footer+3, i, ink)
            else:
                words(x, 167 if ru else 165, slot, caption, 'b13' if ru else 's8', ink, 'c')
    if select_rect:
        d.rectangle(select_rect, outline='#b8f58f')
    return canvas.resize((width*2, height*2), Image.Resampling.NEAREST), bounds
