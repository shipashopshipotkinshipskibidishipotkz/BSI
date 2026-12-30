#!/usr/bin/env bash
# The same USB exit and cover-cache scenario runs against either simulator.
# BSI_BASELINE=1 records the older firmware's behaviour for comparison.
set -euo pipefail
root=$PWD
sim=$(realpath "$1")
out=$(realpath -m "$2")
assets=$(realpath "$3")
mkdir -p "$out"
d=$(mktemp -d /tmp/bsi-usb-art.XXXXXXXX)
trap '[[ $d = /tmp/bsi-usb-art.???????? ]] && rm -rf -- "$d"' EXIT
cd "$d"
mkdir -p internal card/Album
cp -r "$assets/GILB" "$assets/BSI" internal/
cp internal/GILB/LOOK.TXT internal/GILB.TXT
printf '\nplay=normal\nscreen_off=never\nusb=disk\nresume=track\n' >> internal/GILB.TXT
printf 'language=ru\nportrait=off\npalette=on\nembedded_art=on\n' >internal/BSI/SETTINGS.TXT
ffmpeg -loglevel error -f lavfi -i anullsrc=r=44100:cl=stereo -t 45 -sample_fmt s16 source.flac
python3 - <<'PY'
from PIL import Image
for i in (1, 2):
    img = Image.new("RGB", (432,432))
    img.putdata([((x*i)%256, y%256, (x+y*i)%256) for y in range(432) for x in range(432)])
    img.save(f"{i}.jpg",quality=86)
PY
for i in 1 2; do
    cp source.flac "card/Album/0$i.flac"
    metaflac --import-picture-from="$i.jpg" "card/Album/0$i.flac"
done
sh "$root/sim/mkimage.sh" internal internal.img 96
sh "$root/sim/mkimage.sh" card card.img 96
cat >test.keys <<'KEYS'
wait 3400
press MENU
wait 350
press MENU
wait 350
press PLAY
wait 350
press PLAY
wait 1000
track first
usbout 1
hold BACK 650
wait 380
press PLAY
press PLAY
wait 850
track next
shot visual.bmp
wait 3200
track cached
usbout 0
volume before
usbdisk true
wait 3100
press VOL-
hold VOL- 750
wait 500
volume stopped
press PLAY
wait 800
track restarted
press VOL+
hold VOL+ 750
wait 500
track forward
press PLAY
wait 530
press VOL-
hold VOL- 750
wait 450
track paused
press PLAY
wait 550
volume pre_disk
usbdisk true
wait 550
press BACK
press BACK
down VOL-
wait 1700
up VOL-
wait 500
volume after
press VOL+
wait 400
volume fresh
hold POWER 2300
wait 450
quit
KEYS
BSI_TRACE_OVERLAYS=1 BSI_USB_SESSION_MS=2000 SDL_AUDIODRIVER=dummy \
    timeout 42 "$sim" --headless --sd card.img --script test.keys internal.img >"$out/run.log" 2>&1
mtype -i internal.img@@1M ::/ECHOLOG.TXT > "$out/device.log"
mdir -b -s -i card.img@@1M ::/GILB/ART1/ > "$out/files.txt"
cp visual.bmp "$out/"
python3 - "$out" <<'PY'
import os,re,sys
from pathlib import Path
from collections import Counter
out = Path(sys.argv[1])
run = (out/'run.log').read_text()
log = (out/'device.log').read_text(errors='replace')
sessions = log.split('usb: disk session ended:')
assert len(sessions)==3, len(sessions)
phases = Counter(re.findall(r'\[sim\] phase \d+ (ov_art|ov_stage)',run.split('MSC queued gestures')[0]))
tracks = {t[2]:t for t in (l.split() for l in run.splitlines()) if t[:2]==['[sim]', 'track']}
vol = {k:int(v) for k,v in re.findall(r'\[sim\] volume (\w+) (-?\d+)',run)}
queued = list(map(int,re.findall(r'MSC queued gestures (\d+)',run)))
print('before USB',dict(phases),'pending gestures',queued,'volume',vol)
print('seek errors',log.count('failed (-3)'), 'stale BACK',sessions[2].count('ui: key back on'))
assert tracks['first'][4]=='0' and tracks['next'][4]==tracks['cached'][4]=='1'
assert int(tracks['cached'][6])>int(tracks['next'][6])
assert all(t[8]=='0' for t in tracks.values())
assert '.BIN' in (out/'files.txt').read_text().upper()
assert len(queued)==2 and queued[-1]>=5
assert 'USBOUT collision' not in run
if os.getenv('BSI_BASELINE')=='1':
    sys.exit(0)
assert 0 < phases['ov_art'] < 18 and 0 < phases['ov_stage'] < 22, phases
assert 'Сначала включите трек' in sessions[1] and 'seek_failed' not in log
assert 'failed (-3)' not in log and 'Ошибка перемотки' not in log
assert 'ui: seek forward' in sessions[1] and 'ui: seek back' in sessions[1]
assert int(tracks['forward'][6]) > int(tracks['restarted'][6]) and tracks['paused'][9]=='1'
assert 'ui: key back on' not in sessions[2] and 'ui: open library' not in sessions[2]
assert vol['before']==vol['stopped'] and vol['pre_disk']==vol['after']==vol['fresh']-1
print('PASS: SD thumbnail, visualizer, USB stop, active/paused seek, buffered and held keys, fresh input')
PY
