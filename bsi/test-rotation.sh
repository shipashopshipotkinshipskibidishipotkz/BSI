#!/usr/bin/env bash
# One simulator and one virtual internal drive across both rotations and reboots.
set -euo pipefail
root=$PWD
sim=$(realpath "$1")
out=$(realpath -m "$2")
assets=$(realpath "$3")
mkdir -p "$out"
d=$(mktemp -d /tmp/bsi-rotate.XXXXXXXX)
trap '[[ $d = /tmp/bsi-rotate.???????? ]] && rm -rf -- "$d"' EXIT
cd "$d"
mkdir -p disk/Music
cp -r "$assets/GILB" "$assets/BSI" disk/
cp disk/GILB/LOOK.TXT disk/GILB.TXT
printf '\nplay=normal\nscreen_off=never\nresume=off\n' >> disk/GILB.TXT
printf 'language=ru\npalette=on\n' > disk/BSI/SETTINGS.TXT
ffmpeg -loglevel error -f lavfi -i anullsrc=r=44100:cl=stereo -t 60 -sample_fmt s16 \
    -metadata title="Проверка экрана" disk/Music/Rotate.flac
sh "$root/sim/mkimage.sh" disk internal.img 96
cat > keys <<'KEYS'
wait 2800
shot wide.bmp
press MENU
wait 400
press MENU
wait 400
press PLAY
wait 500
press PLAY
wait 1300
track before
volume wide_start
press VOL+
volume wide_up
press VOL-
volume wide_down
press MENU
wait 400
press MENU
wait 400
press MENU
wait 400
press UP
press PLAY
wait 450
press DOWN
press DOWN
press DOWN
wait 400
shot setting.bmp
press PLAY
wait 450
shot toast.bmp
wait 1200
shot tall.bmp
track after
press PLAY
wait 1600
shot back.bmp
press PLAY
wait 1600
shot tall2.bmp
track again
KEYS
# A burst of changes while the player is still reading the same track.
for i in {1..12}; do printf 'press PLAY\nwait 180\n' >> keys; done
cat >> keys <<'KEYS'
wait 1700
shot burst.bmp
track burst
hold POWER 2300
wait 450
quit
KEYS
cat > again <<'KEYS'
wait 2800
shot boot.bmp
press BACK
wait 420
press BACK
wait 420
press PLAY
wait 500
press PLAY
wait 1300
track portrait
volume tall_start
press VOL+
volume tall_up
press VOL-
volume tall_down
wait 450
hold VOL+ 750
volume tall_hold
press POWER
wait 380
press VOL-
volume tall_dark
press POWER
wait 450
press VOL-
hold VOL- 850
wait 700
volume tall_seek
press BACK
wait 420
press BACK
wait 420
press BACK
wait 420
press VOL-
press PLAY
wait 500
press VOL+
press VOL+
press VOL+
wait 400
usbout 1
wait 300
press PLAY
wait 600
shot blocked.bmp
usbout 0
wait 400
press PLAY
wait 1700
shot restored.bmp
press BACK
wait 430
press BACK
wait 430
press BACK
wait 430
press BACK
wait 430
volume restored
press VOL+
volume restored_up
hold POWER 2300
wait 450
quit
KEYS
printf 'wait 2800\nshot final.bmp\nquit\n' > final
for run in keys again final; do
    SDL_AUDIODRIVER=dummy timeout 40 "$sim" --headless --script "$run" internal.img >"$out/$run.log" 2>&1
    cp *.bmp "$out/"
    mtype -i internal.img@@1M ::/ECHOLOG.TXT > "$out/$run-device.log"
    mtype -i internal.img@@1M ::/BSI/SETTINGS.TXT > "$out/$run.txt"
done
grep '^portrait=on' "$out/keys.txt"
grep '^portrait=off' "$out/again.txt"
grep '^language=ru' "$out/again.txt"
grep '^palette=on' "$out/again.txt"
grep -q 'USBOUT connected' "$out/again.log"
if grep 'USBOUT collision' "$out/again.log"; then exit 1; fi
for label in before after again burst; do
    grep -E "track $label [1-9][0-9]* 0 1 [1-9][0-9]* 44100 0 0 Rotate.flac" "$out/keys.log"
done
python3 - "$out" <<'PY'
from pathlib import Path
import struct,sys
vol = {}
for run in ('keys','again'):
    for line in (Path(sys.argv[1])/(run+'.log')).read_text().splitlines():
        if '[sim] volume ' in line:
            _,_,label,value = line.split()
            vol[label] = int(value)
print('Physical volume keys (dB)',vol)
assert vol['wide_up'] == vol['wide_start']+1 and vol['wide_down'] == vol['wide_start']
assert vol['tall_up'] == vol['tall_start']-1 and vol['tall_down'] == vol['tall_start']
assert vol['tall_hold'] < vol['tall_start']-1 and vol['tall_dark'] == vol['tall_hold']+1
assert vol['tall_seek'] == vol['tall_dark']
log = (Path(sys.argv[1])/'again-device.log').read_text(errors='replace')
assert 'ui: seek forward' in log
for mode in ('wide', 'tall'):
    assert f"ui: VOLP {vol[mode+'_start']} -> {vol[mode+'_up']} dB" in log
    assert f"ui: VOLM {vol[mode+'_up']} -> {vol[mode+'_down']} dB" in log
assert vol['restored_up'] == vol['restored']+1
tracks = [line.split() for line in (Path(sys.argv[1])/'keys.log').read_text().splitlines() if '[sim] track ' in line]
assert len(tracks)==4 and len({t[3] for t in tracks})==1
frames = [int(t[6]) for t in tracks]
assert all(a<b for a,b in zip(frames,frames[1:])),frames
for name in 'wide setting toast tall back tall2 burst boot blocked restored final'.split():
    data = (Path(sys.argv[1])/(name+'.bmp')).read_bytes()
    w,h = struct.unpack_from('<ii',data,18)
    expected = (170,320) if name in ('toast','tall','tall2','burst','boot','blocked') else (320,170)
    assert (w,abs(h))==expected,(name,w,h)
    assert len(set(data[128:])) > 8, name
print('PASS: rotation, tabs, lists, volume, repeat, screen off, seek, playback, USB guard, persistence')
PY
