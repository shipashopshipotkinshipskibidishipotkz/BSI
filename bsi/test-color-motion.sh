#!/usr/bin/env bash
# Verify BSM1 RGB565 animation geometry and audio with both orientations of one build.
set -euo pipefail
root=$PWD
sim=$(realpath "$1")
assets=$(realpath "$2")
# Optional 3 for economy/legacy RGB565 or 4 for native backgrounds (default).
mode=${3:-4}
[[ $mode = 3 || $mode = 4 ]]
dir=$(mktemp -d /tmp/bsi-motion.XXXXXXXX)
trap '[[ $dir = /tmp/bsi-motion.???????? ]] && rm -rf -- "$dir"' EXIT
cd "$dir"
mkdir -p disk/Music
cp -r "$assets/GILB" "$assets/BSI" disk/
cp disk/GILB/LOOK.TXT disk/GILB.TXT
printf '\nclock=24\nscreen_off=never\n' >> disk/GILB.TXT
ffmpeg -loglevel error -f lavfi -i 'sine=duration=32' disk/Music/test.flac
# Alternating pixels and rows detect off-by-one errors in odd portrait crops and band boundaries.
python3 - "$mode" <<'PY'
from pathlib import Path
import struct,sys
mode = int(sys.argv[1])
p = Path('disk/BSI')
(p/'STYLE.BIN').write_bytes(struct.pack('<4sHBB', b'BST1', 58, 112, 17))
for slot,name in enumerate(('SPLASH','HOME','CHAR')):
    w,h = (92,92) if slot==2 else ((320,170) if mode==4 else (160,85))
    frames = []
    for i in range(2):
        pixels = [0xf800 if (x+y+i)%2 else 0x07ff for y in range(h) for x in range(w)]
        frames.append(struct.pack('<%dH'%len(pixels), *pixels))
    (p/(name+'.BSM')).write_bytes(b'BSM1'+bytes([slot,12,3 if slot==2 else mode,0])+b''.join(frames)*6)
PY
for portrait in off on; do
    next=MENU prev=BACK
    if [[ $portrait = on ]]; then next=BACK prev=MENU; fi
    printf 'language=ru\nportrait=%s\nhome=on\ncharacter=on\nanim_speed=normal\n' "$portrait" > disk/BSI/SETTINGS.TXT
    sh "$root/sim/mkimage.sh" disk "$portrait.img" 96
    cat > keys <<KEYS
wait 380
shot splash.bmp
wait 2300
shot home.bmp
press $next
wait 400
press $next
wait 400
press PLAY
wait 500
press PLAY
wait 1500
track started
audio start
shot player.bmp
wait 80
shot later.bmp
wait 80
shot last.bmp
press $prev
wait 1200
shot playing.bmp
audio end
quit
KEYS
    SDL_AUDIODRIVER=dummy timeout 25 "$sim" --headless --script keys "$portrait.img" > log 2>&1
    python3 - "$portrait" "$mode" <<'PY'
import struct,sys
from pathlib import Path
tall = sys.argv[1]=='on'
step = 1 if sys.argv[2]=='4' else 2
def check(name, player=False, home=False):
    data = Path(name+'.bmp').read_bytes()
    w,h = struct.unpack_from('<ii',data,18)
    assert (w,abs(h)) == ((170,320) if tall else (320,170))
    pos = struct.unpack_from('<I',data,10)[0]
    def pixel(x,y):
        offset = pos+((w*3+3)//4)*4*(h-y-1 if h>0 else y)+x*3
        b,g,r = data[offset:offset+3]
        assert (r>240 and b+g<10) or (r<8 and min(g,b)>240), (name,x,y,r,g,b)
        return int(r>240)
    if player:
        left,top = (39,52) if tall else (22,42)
        right,bottom = left+92,top+92
    else:
        left,top = 0,75 if tall else 0
        right,bottom = w,top+170
        if home:
            left,right,top,bottom = 2,12,top+44,top+62
    phases=set()
    for y in range(top,bottom):
        for x in range(left,right):
            parity = x-left+y-top if player else (x+(75 if tall else 0))//step+(y-(75 if tall else 0))//step
            phases.add((parity+pixel(x,y))%2)
    assert len(phases)==1, (name,phases)
    return phases.pop()
check('splash')
check('home',home=True)
check('playing',home=True)
assert len({check(s,player=True) for s in ('player','later','last')})==2
audio=[l.split() for l in Path('log').read_text().splitlines() if '[sim] audio ' in l]
assert len(audio)==2 and all(s[-2:]==['0','0'] for s in audio) and int(audio[1][5])>int(audio[0][5]),audio
print('PASS: mode='+sys.argv[2]+', portrait='+sys.argv[1]+', RGB565 splash, home, alternating player frames and audio')
PY
done
