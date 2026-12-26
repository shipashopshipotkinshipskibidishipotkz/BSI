#!/usr/bin/env bash
# Verify BSI Studio's BST1 settings against the actual 512M simulator.
set -euo pipefail
root=$PWD
out="$root/build/gothic"
make -s -j8 sim BOARD=512m REVERSE_LISTS=1
dir=$(mktemp -d /tmp/bsi-style.XXXXXXXX)
trap '[[ $dir == /tmp/bsi-style.???????? ]] && rm -rf -- "$dir"' EXIT
cd "$dir"
mkdir -p music/Album music/BSI
cp -r "$out/GILB" music/
cp music/GILB/LOOK.TXT music/GILB.TXT
mkdir -p music/GILB/PHOTOS
ffmpeg -loglevel error -f lavfi -i sine=duration=35 -metadata title="Nocturne" music/Album/01.flac
python3 - <<'PY'
from pathlib import Path
import struct
p=Path('music')
(p/'BSI/STYLE.BIN').write_bytes(struct.pack('<4sHBB', b'BST1', 271, 108, 13))
(p/'BSI/SPLASH.BSM').write_bytes(b'BSM1'+bytes([0,1,0,0])+bytes([0x66])*6800)
(p/'BSI/HOME.BSM').write_bytes(b'BSM1'+bytes([1,1,0,0])+bytes([0x22])*6800)
(p/'GILB/PHOTOS/Gothic.RGB').write_bytes(bytes([0x1f, 0x00])*54400)
(p/'Album/cover56.rgb').write_bytes(bytes([0, 0xf8])*3136)
PY
cat >keys <<'KEYS'
wait 370
shot splash.bmp
wait 1600
shot photo.bmp
press PLAY
press UP
press PLAY
press PLAY
press PLAY
wait 2200
audio start
press BACK
wait 580
shot home.bmp
audio end
quit
KEYS
sh "$root/sim/mkimage.sh" music disk.img 128
SDL_AUDIODRIVER=dummy timeout 25 "$root/build/sim/rechord_sim" --headless --script keys disk.img >"$out/style.log" 2>&1
for f in splash photo home; do cp "$f.bmp" "$out/style-$f.bmp"; done
python3 - "$out" <<'PY'
from PIL import Image
from pathlib import Path
import sys
a=Image.open('splash.bmp').convert('RGB')
assert len(a.getcolors(256) or [])==1 and 90<a.getpixel((160,80))[0]<120
for name in ['photo','home']:
    im=Image.open(name+'.bmp').convert('RGB')
    r,g,b=im.getpixel((6,60))
    assert b>240 and r+g<10, (r,g,b)
r,g,b=im.getpixel((287,120))
assert r>240 and g+b<10, (r,g,b)
audio=[l.split() for l in (Path(sys.argv[1])/'style.log').read_text().splitlines() if '[sim] audio ' in l]
assert len(audio)==2 and all(s[-2:]==['0','0'] for s in audio) and int(audio[1][5])>int(audio[0][5])
print('Logo off, RGB565 background, custom color artwork position X > 255 and audio OK')
PY
# Invalid coordinates must not be used by the renderer.
printf 'BST1\377\377\377\017' >music/BSI/STYLE.BIN
sh "$root/sim/mkimage.sh" music fallback.img 128
printf 'wait 1850\nshot fallback.bmp\nquit\n' >fallback.keys
SDL_AUDIODRIVER=dummy timeout 12 "$root/build/sim/rechord_sim" --headless --script fallback.keys fallback.img >>"$out/style.log" 2>&1
python3 - <<'PY'
from PIL import Image
assert 29 < Image.open('fallback.bmp').convert('RGB').getpixel((6,60))[0] < 40
print('Invalid style falls back to original HOME.BSM')
PY
# Feed a saved Studio template with full-size RGB565 stills to the simulator.
export PYTHONPATH="$root/bsi"
python3 - <<'PY'
from pathlib import Path
from PIL import Image
from studio_image import pack_rgb565
from studio_template import Template, encode_bsm
from media import RGB_STILL
p=Path('music')
(p/'BSI/STYLE.BIN').unlink()  # discard the invalid-coordinate fixture above
t=Template.from_player(p)
t.profile.style.flags=1|8|16
for key,side in [('splash',(320,170)), ('character',(92,92))]:
    im=Image.new('RGB',side)
    im.putdata([(255,0,0) if x%2==0 else (0,255,255) for y in range(side[1]) for x in range(side[0])])
    t.media[key]=encode_bsm(key,[pack_rgb565(im)],RGB_STILL)
t.save(Path('test.bsitpl'))
for key,data in Template.load(Path('test.bsitpl')).files(p).items():
    (p/key).write_bytes(data)
PY
sed '/^audio start/i shot player.bmp' keys >color.keys
sh "$root/sim/mkimage.sh" music color.img 128
SDL_AUDIODRIVER=dummy timeout 25 "$root/build/sim/rechord_sim" --headless --script color.keys color.img >"$out/still.log" 2>&1
python3 - "$out" <<'PY'
from pathlib import Path
from PIL import Image
import sys
for file, box in [('splash.bmp',(0,0,320,170)),('player.bmp',(22,42,114,134))]:
    im=Image.open(file).convert('RGB').crop(box)
    for i,(r,g,b) in enumerate(im.getdata()):
        assert (r<8 and g>245 and b>245) if i%2 else (r>245 and g<8 and b<8), (file,i,r,g,b)
audio=[l.split() for l in (Path(sys.argv[1])/'still.log').read_text().splitlines() if '[sim] audio ' in l]
assert len(audio)==2 and all(s[-2:]==['0','0'] for s in audio) and int(audio[1][5])>int(audio[0][5])
print('All 320x170 boot and 92x92 player pixels preserved at 1px alternating colors, audio OK')
PY
