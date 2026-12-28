#!/usr/bin/env bash
# From the project root, after building the 512m simulator with REVERSE_LISTS=1
# and the Gothic assets. A cold boot keeps the same virtual SD card identity.
set -euo pipefail
root=$PWD
out=${1:-"$root/build/gothic/queue-library"}
mkdir -p "$out"
out=$(realpath "$out")
dir=$(mktemp -d "${TMPDIR:-/tmp}/bsi-queue-library.XXXXXXXX")
trap '[[ $dir == "${TMPDIR:-/tmp}"/bsi-queue-library.???????? ]] && rm -rf -- "$dir"' EXIT
cd "$dir"
cp "$root/build/sim/rechord_sim" ./sim
mkdir -p internal card/Album
cp -r "$root/build/gothic/GILB" internal/
cp internal/GILB/LOOK.TXT internal/GILB.TXT
printf '\nplay=normal\nresume=track\nscreen_off=never\n' >>internal/GILB.TXT
# A silent FLAC fixture. Unique names make the logged playback order unambiguous.
ffmpeg -loglevel error -f lavfi -i anullsrc=r=44100:cl=stereo -t 25 -sample_fmt s16 track.flac
for i in {000..570}; do ln track.flac "card/Album/Q$i.flac"; done
sh "$root/sim/mkimage.sh" internal internal.img 96
sh "$root/sim/mkimage.sh" card card.img 96

# Select the penultimate song using wrap. Put Q000 next and Q001 at the end.
cat >edit.keys <<'KEYS'
wait 7500
press MENU
wait 300
press MENU
wait 300
press PLAY
wait 320
press DOWN
press DOWN
wait 300
press PLAY
wait 900
track selected
press MENU
wait 320
press PLAY
wait 320
hold MENU 650
wait 320
shot options.bmp
press PLAY
wait 360
press UP
wait 320
hold MENU 650
wait 320
press UP
wait 300
press PLAY
wait 360
track editing
press MENU
wait 320
hold PLAY 650
wait 800
track inserted
shot inserted.bmp
hold POWER 2300
wait 450
quit
KEYS
cat >resume.keys <<'KEYS'
wait 3000
track resumed
hold PLAY 650
wait 800
track original
hold PLAY 650
wait 800
track appended
shot appended.bmp
hold POWER 2300
wait 450
quit
KEYS
for name in edit resume; do
    SDL_AUDIODRIVER=dummy timeout 45 ./sim --headless --sd card.img --script "$name.keys" internal.img \
        2>&1 | tee "$out/$name.log"
    mtype -i internal.img@@1M ::/ECHOLOG.TXT > "$out/$name-device.log"
    cp ./*.bmp "$out/"
done
python3 - "$out" <<'PY'
from pathlib import Path
import sys
out = Path(sys.argv[1])
tracks = {}
for name in ("edit", "resume"):
    for line in (out / (name + ".log")).read_text().splitlines():
        if line.startswith("[sim] track "):
            fields = line.split()
            tracks[fields[2]] = fields[3:]
for label, index, filename in [
    ("selected", 569, "Q569.flac"), ("editing", 569, "Q569.flac"),
    ("inserted", 570, "Q000.flac"), ("resumed", 570, "Q000.flac"),
    ("original", 571, "Q570.flac"), ("appended", 572, "Q001.flac")
]:
    seq, pos, codec, frames, rate, underruns, paused, song = tracks[label]
    assert int(seq) and int(pos) == index and song == filename, (label, tracks[label])
    assert int(frames) and int(rate) == 44100 and not int(underruns) and not int(paused), (label, tracks[label])
assert tracks["selected"][0] == tracks["editing"][0]
assert int(tracks["selected"][3]) < int(tracks["editing"][3])
assert "573 tracks restored" in (out / "resume-device.log").read_text()
print("PASS: 571 songs, select #570, play next, append, resume #571, original #572 and appended #573")
PY
