#!/usr/bin/env bash
# Run from the project root. Both the music library and the battery are simulated.
set -euo pipefail
root=$PWD
sim=$(realpath "$1")
out=$(realpath -m "$2")
assets=$(realpath "$3")
mkdir -p "$out"
# Physical keys in the REVERSE_LISTS=1 build. The lock chord stays physical.
next_tab=MENU next_row=UP prev_row=DOWN
if [[ ${BSI_ORIENTATION:-off} == on ]]; then next_tab=BACK next_row=DOWN prev_row=UP; fi
d=$(mktemp -d /tmp/bsi-stage.XXXXXXXX)
trap '[[ $d = /tmp/bsi-stage.???????? ]] && rm -rf -- "$d"' EXIT
cd "$d"
mkdir -p disk/Music
cp -r "$assets/GILB" "$assets/BSI" disk/
cp disk/GILB/LOOK.TXT disk/GILB.TXT
printf '\nclock=24\nplay=normal\nscreen_off=never\n' >> disk/GILB.TXT
printf '2026-03-19 22:17:00\n' > disk/GILB/TIME.TXT
printf '\nlanguage=ru\ncharacter=on\npalette=on\n' >> disk/BSI/SETTINGS.TXT
# Two frequencies for the waveform and spectrum views.
ffmpeg -loglevel error -f lavfi -i 'aevalsrc=0.56*sin(2*PI*440*t)|0.08*sin(2*PI*660*t):s=44100:d=80' \
    -sample_fmt s16 -metadata title="Ночной рейс" -metadata artist="BSI Audio Lab" disk/Music/Pulse.flac
# A saturated RGB565 fixture plus a circular highlight and dark foreground.
cat > pattern.c <<'C'
#include <stdio.h>
#include <stdlib.h>
int main(int argc, char **argv) {
    for (int y=0;y<112;y++) for (int x=0;x<112;x++) {
        int c = ((8+y/3 > 31 ? 31 : 8+y/3)<<11) | ((8+y/4)<<5) | (26-y/7);
        if ((x-62)*(x-62)+(y-46)*(y-46)<23*23 && (y<50 || y%5)) c=0xff34;
        if ((x*137+y*41)%587==2 && y<32) c=0xffff;
        if (y>42+abs(x-10)*2/3 || y>51+abs(x-91)/2) c=0x70b0;
        if (y>67+abs(x-22)/2 || y>58+abs(x-103)*2/3) c=0x30ab;
        if (y>83+abs(x-27)/3 || y>78+abs(x-93)/2) c=0x1085;
        if (argc>1) c=((c & 31)<<11) | ((c>>11)<<6) | ((c>>6)&31);
        putchar(c & 255); putchar(c>>8);
    }
}
C
cc pattern.c -o pattern
./pattern > disk/Music/cover112.rgb
printf '[00:00.00]BSI test 001\n[01:10.00]BSI test 002\n' > disk/Music/Pulse.lrc
if [[ -n ${BSI_ORIENTATION:-} ]]; then printf 'portrait=%s\n' "$BSI_ORIENTATION" >> disk/BSI/SETTINGS.TXT; fi
sh "$root/sim/mkimage.sh" disk internal.img 96
cat > keys <<KEYS
wait 2800
press $next_tab
wait 400
press $next_tab
wait 400
press PLAY
wait 500
press PLAY
wait 1500
track started
shot player.bmp
KEYS
if [[ ${BSI_USBOUT:-0} == 1 ]]; then
    # The host owns the modes window. Lyrics and Next should be skipped.
    printf 'usbout 1\nwait 350\n' >> keys
else
    printf 'hold BACK 650\nwait 320\nshot lyrics.bmp\nhold BACK 650\nwait 320\n' >> keys
fi
cat >> keys <<KEYS
hold BACK 650
wait 490
shot spectrum.bmp
hold BACK 650
wait 520
shot scope.bmp
press PLAY
wait 620
shot quiet.bmp
press PLAY
wait 540
hold BACK 650
wait 430
shot radial.bmp
hold BACK 650
wait 390
shot caption.bmp
wait 2600
shot full.bmp
press PLAY
wait 500
shot reveal.bmp
press PLAY
wait 480
hold BACK 650
wait 550
shot back.bmp
KEYS
if [[ ${BSI_USBOUT:-0} == 0 ]]; then
    # Lyrics and FFT share RAM. Revisit Lyrics after running every PCM view.
    printf 'hold BACK 650\nwait 400\nshot lyrics2.bmp\n' >> keys
fi
cat >> keys <<KEYS
battery 71 0
hold MENU 650
wait 350
press $prev_row
wait 300
shot options.bmp
press PLAY
wait 450
shot shortcut.bmp
down UP
wait 250
down DOWN
wait 110
up UP
up DOWN
wait 200
press MENU
wait 650
shot lock.bmp
press PLAY
wait 650
track blocked
battery 34 1
wait 500
shot locked.bmp
down UP
wait 250
down DOWN
wait 110
up UP
up DOWN
wait 200
press MENU
wait 600
shot unlock.bmp
track end
KEYS
if [[ ${BSI_USBOUT:-0} == 1 ]]; then
    printf 'usbout 0\nwait 350\n' >> keys
fi
cat >> keys <<KEYS
press $next_tab
wait 400
press $next_tab
wait 400
press $next_tab
wait 400
press $next_row
press PLAY
wait 450
press $prev_row
press $prev_row
wait 400
shot on.bmp
press PLAY
wait 5100
shot off.bmp
hold POWER 2300
wait 450
quit
KEYS
SDL_AUDIODRIVER=dummy timeout 60 "$sim" --headless --script keys internal.img >"$out/run.log" 2>&1
if [[ ${BSI_USBOUT:-0} == 1 ]]; then
    grep -q 'USBOUT connected' "$out/run.log"
    grep -q 'USBOUT disconnected' "$out/run.log"
    if grep 'USBOUT collision' "$out/run.log"; then exit 1; fi
fi
cp *.bmp "$out/"
mtype -i internal.img@@1M ::/ECHOLOG.TXT > "$out/device.log"
grep 'track ' "$out/run.log" | tail -6
grep -E 'shortcut|underrun' "$out/device.log" | tail -5 || true

mtype -i internal.img@@1M ::/BSI/SETTINGS.TXT > "$out/settings.txt"
mtype -i internal.img@@1M ::/GILB.TXT > look.txt
printf '\nresume=off\n' >> look.txt
mcopy -o -i internal.img@@1M look.txt ::/GILB.TXT
cat > again <<KEYS
wait 2800
press $next_tab
wait 400
press $next_tab
wait 400
press PLAY
wait 500
press PLAY
wait 1400
shot original.bmp
track reboot
hold POWER 2300
wait 450
quit
KEYS
SDL_AUDIODRIVER=dummy timeout 25 "$sim" --headless --script again internal.img >"$out/reboot.log" 2>&1
cp original.bmp "$out/"
grep -q '^palette=off' "$out/settings.txt"
for label in started blocked end; do
    grep -Eq "track $label [1-9][0-9]* 0 1 [1-9][0-9]* 44100 0 0 Pulse.flac" "$out/run.log"
done
grep -Eq 'track reboot [1-9][0-9]* 0 1 [1-9][0-9]* 44100 0 0 Pulse.flac' "$out/reboot.log"
# Three folders with different artwork. Skip while the Player stays open,
# then check that the fallback stays still even with GIF playback enabled.
mkdir -p more/BSI more/A more/B more/C
cp -r disk/GILB more/
cp disk/GILB.TXT more/
printf 'language=ru\ncharacter=on\npalette=on\n' > more/BSI/SETTINGS.TXT
for name in A B C; do
    ffmpeg -loglevel error -f lavfi -i anullsrc=r=44100:cl=stereo -t 25 -sample_fmt s16 \
        -metadata title="$name" -metadata artist="Test" "more/$name/$name.flac"
done
cp disk/Music/cover112.rgb more/A/
./pattern second > more/B/cover112.rgb
if [[ -n ${BSI_ORIENTATION:-} ]]; then printf 'portrait=%s\n' "$BSI_ORIENTATION" >> more/BSI/SETTINGS.TXT; fi
sh "$root/sim/mkimage.sh" more more.img 96
cat > switch <<KEYS
wait 2800
press $next_tab
wait 400
press $next_tab
wait 400
press PLAY
wait 500
press PLAY
wait 1250
track first
shot first.bmp
hold PLAY 650
wait 1300
track second
shot second.bmp
hold PLAY 650
wait 1300
track third
shot third.bmp
wait 330
shot third2.bmp
hold MENU 650
wait 400
press $prev_row
press $prev_row
press PLAY
wait 3000
shot empty.bmp
wait 650
shot still.bmp
hold POWER 2300
wait 450
quit
KEYS
SDL_AUDIODRIVER=dummy timeout 30 "$sim" --headless --script switch more.img >"$out/switch.log" 2>&1
cp first.bmp second.bmp third.bmp third2.bmp empty.bmp still.bmp "$out/"
grep 'track ' "$out/switch.log"
grep -q 'track first .* A.flac' "$out/switch.log"
grep -q 'track second .* B.flac' "$out/switch.log"
grep -q 'track third .* C.flac' "$out/switch.log"
python3 - "$out" "${BSI_USBOUT:-0}" <<'PY'
from pathlib import Path
import os,struct,sys
def pixels(name):
    data = (Path(sys.argv[1])/(name+'.bmp')).read_bytes()
    off = struct.unpack_from('<I',data,10)[0]
    w,h = struct.unpack_from('<ii',data,18)
    depth = struct.unpack_from('<H',data,28)[0]//8
    stride = (w*depth+3)//4*4
    assert (w,abs(h)) in [(320,170),(170,320)]
    if os.environ.get('BSI_ORIENTATION'):
        assert (w,abs(h)) == ((170,320) if os.environ['BSI_ORIENTATION']=='on' else (320,170)), name
    rows = [data[off+n*stride:off+n*stride+w*depth] for n in range(abs(h))]
    return rows[::-1] if h>0 else rows
def diff(a,b):
    return sum(x!=y for x,y in zip(pixels(a)[25:-22],pixels(b)[25:-22]))
assert diff('scope','quiet')>15
assert diff('scope','radial')>30 and diff('radial','caption')>30
# Heights vary with the phase of the PCM window. Compare the solid
# part of the dominant bars, excluding the moving peaks and progress bar.
def bars(name):
    rows = pixels(name)
    x,y,width,height = (13,47,144,202) if len(rows)==320 else (12,28,296,97)
    pitch = width//24
    step = len(rows[0])//(170 if len(rows)==320 else 320)
    def bright(i):
        start = (x + pitch*i + 1)*step
        return sum(max(row[start:start+3])>130 for row in rows[y:y+height])
    return [bright(i)>height//2 for i in range(24)]
assert bars('spectrum') == bars('shortcut') and any(bars('shortcut')[:4])
assert not any(bars('shortcut')[10:])
assert pixels('caption')[-48:] != pixels('full')[-48:]
assert pixels('reveal')[-48:] != pixels('full')[-48:]
assert pixels('reveal')[-48:] != pixels('caption')[-48:]
# The next long BACK from full cover must wrap directly to Player.
def body(name):
    rows = pixels(name)
    return rows[34:125] if len(rows)==170 else rows[40:224]
assert body('back')==body('player')
if sys.argv[2] == '0':
    assert body('lyrics')==body('lyrics2') and body('lyrics')!=body('player')
assert body('third')==body('third2')
assert pixels('lock')[25:]==pixels('locked')[25:] and pixels('lock')[:25]!=pixels('locked')[:25]
assert diff('lock','unlock')>65
assert pixels('player')[-15:]!=pixels('original')[-15:]
assert diff('player','original')>25
assert len({tuple(pixels(n)[-15:]) for n in ('first','second','third')})==3
assert pixels('third')[-15:]==pixels('original')[-15:]
assert diff('third','empty')>65
assert pixels('empty')==pixels('still')
print('PASS: PCM, cover, fade, view wrap, static fallback, key lock, palette after reboot')
PY
