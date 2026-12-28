#!/usr/bin/env bash
# From the repository root with the 512m simulator and Gothic assets built.
# USB DAC is a hostless stub in sim_hw.c. Exercise its real entry/exit path
# and the queue snapshot, not USB streaming or analogue output.
set -euo pipefail
root=$PWD
out=${1:-"$root/build/gothic/dac-queue"}
mkdir -p "$out"
out=$(realpath "$out")
d=$(mktemp -d /tmp/bsi-dac-queue.XXXXXXXX)
trap '[[ $d == /tmp/bsi-dac-queue.???????? ]] && rm -rf -- "$d"' EXIT
cd "$d"
mkdir -p internal card/Album
cp -r "$root/build/gothic/GILB" internal/
cp internal/GILB/LOOK.TXT internal/GILB.TXT
printf '\nplay=normal\nresume=track\nscreen_off=never\nusb=ask\n' >>internal/GILB.TXT
ffmpeg -loglevel error -f lavfi -i anullsrc=r=44100:cl=stereo -t 45 -sample_fmt s16 card/Album/01.flac
cp card/Album/{01,02}.flac
sh "$root/sim/mkimage.sh" internal internal.img 96
sh "$root/sim/mkimage.sh" card card.img 96
cat >test.keys <<'KEYS'
wait 3400
press MENU
wait 330
press MENU
wait 330
press PLAY
wait 350
press PLAY
wait 720
track first
press PLAY
press PLAY
press PLAY
wait 550
track lower
press PLAY
wait 500
press PLAY
press PLAY
press PLAY
wait 500
track paused
press PLAY
press PLAY
wait 620
track second
press PLAY
press PLAY
wait 530
track upper
hold PLAY 660
wait 400
track held
wait 3500
press PLAY
press PLAY
press PLAY
wait 620
track restart
wait 5300
track before
usbdisk true
wait 510
press DOWN
wait 250
press PLAY
wait 900
cableout
wait 3600
press PLAY
wait 950
track after
press PLAY
wait 450
track suspended
usbdisk true
wait 600
press UP
wait 300
press PLAY
wait 850
press BACK
wait 650
cableout
wait 3600
usbdisk true
wait 510
press DOWN
press DOWN
wait 250
press PLAY
wait 900
hold POWER 2300
wait 450
quit
KEYS
cat >boot.keys <<'KEYS'
wait 3800
track restored
quit
KEYS
for name in test boot; do
    SDL_AUDIODRIVER=dummy timeout 60 "$root/build/sim/rechord_sim" --headless --sd card.img \
        --script "$name.keys" internal.img 2>&1 | tee "$out/$name.log"
    mtype -i internal.img@@1M ::/ECHOLOG.TXT > "$out/$name-device.log"
done
python3 - "$out" <<'PY'
from pathlib import Path
import sys
out = Path(sys.argv[1])
tracks = {}
for log in ('test', 'boot'):
    for line in (out / (log + '.log')).read_text().splitlines():
        if line.startswith('[sim] track '):
            _, _, tag, seq, index, codec, frames, rate, underruns, paused, name = line.split()
            assert int(seq) and int(rate) == 44100 and not int(underruns), line
            assert name == ('01.flac' if tag in ('first','lower','paused') else '02.flac'), line
            assert int(index) == (0 if name == '01.flac' else 1), line
            assert bool(int(paused)) == (tag in ('paused','suspended')), line
            tracks[tag] = (int(seq), int(frames) / int(rate))
events = (out / 'test-device.log').read_text()
assert events.count('ui: toast Beginning of the queue') == 2
assert events.count('ui: toast End of the queue') == 2
assert tracks['first'][0] == tracks['lower'][0] == tracks['paused'][0]
assert tracks['second'][0] == tracks['upper'][0] == tracks['held'][0]
assert tracks['restart'][0] != tracks['held'][0] and tracks['restart'][1] < 2
print('PASS first/last guards, paused and playing, held Next and restart after 3 s')
assert events.count('log flush (usb dac)') == 2 and 'log flush (usb)' in events
assert 'cable question: USB DAC' in events and 'cable question: Mobile DAC' in events
assert 'cable question: USB disk' in events and 'sd: card removed' not in events
assert events.count('queue: saved 2 tracks, track 2 (0)') >= 3
assert tracks['before'][1] > 4 and tracks['after'][1] > tracks['before'][1]
assert tracks['restored'][1] >= tracks['suspended'][1] - 0.2
assert '2 tracks restored (0 gone), track 2' in (out/'boot-device.log').read_text()
print('PASS PLAY after USB DAC and cold resume after paused Mobile DAC then USB disk')
PY
