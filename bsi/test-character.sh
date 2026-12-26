#!/usr/bin/env bash
# Exercise album-art priority in Player without changing Home or Library.
set -euo pipefail
root=$PWD
out="$root/build/gothic"
make -s -j8 sim BOARD=512m REVERSE_LISTS=1
dir=$(mktemp -d /tmp/bsi-character.XXXXXXXX)
trap '[[ $dir == /tmp/bsi-character.???????? ]] && rm -rf -- "$dir"' EXIT
cd "$dir"
mkdir -p music/Album music/BSI
cp -r "$out/GILB" music/
cp music/GILB/LOOK.TXT music/GILB.TXT
ffmpeg -loglevel error -f lavfi -i sine=duration=35 -metadata title="Nocturne" \
    -metadata album="Requiem" -metadata artist="Luna" plain.flac
cp plain.flac tagged.flac
ffmpeg -loglevel error -i "$out/demo-cover.png" -frames:v 1 cover.jpg
metaflac --import-picture-from=cover.jpg tagged.flac
python3 - <<'PY'
from pathlib import Path
tiles = b''.join(bytes([17 * c]) * (92*92//2) for c in (3, 6, 9, 12))
Path('music/BSI/CHAR.BSM').write_bytes(b'BSM1'+bytes([2,4,1,0])+tiles)
PY
cat >player.keys <<'KEYS'
wait 1950
press PLAY
press UP
press PLAY
press PLAY
press PLAY
wait 1550
audio start
shot a.bmp
wait 145
shot b.bmp
wait 175
shot c.bmp
audio end
KEYS
cat >extras.keys <<'KEYS'
press PLAY
wait 250
shot paused.bmp
wait 320
shot frozen.bmp
press PLAY
wait 400
press BACK
wait 540
shot home.bmp
press MENU
wait 440
press MENU
wait 700
press UP
press PLAY
wait 740
shot grid.bmp
KEYS
for mode in force fallback auto always-cover no-character still invalid; do
    flags=0; motion=on; audio=tagged
    case "$mode" in
        force) flags=16 ;;
        fallback) audio=plain ;;
        always-cover) flags=32 ;;
        no-character) flags=32; audio=plain ;;
        still) flags=16; motion=off ;;
        invalid) flags=48 ;;
    esac
    cp "$audio.flac" music/Album/01.flac
    printf 'character=%s\n' "$motion" >music/BSI/SETTINGS.TXT
    python3 - "$flags" <<'PY'
from pathlib import Path
import struct,sys
Path('music/BSI/STYLE.BIN').write_bytes(struct.pack('<4sHBB', b'BST1', 58, 112, int(sys.argv[1])))
PY
    cp player.keys keys
    if [[ $mode == force ]]; then cat extras.keys >> keys; fi
    echo quit >> keys
    sh "$root/sim/mkimage.sh" music disk.img 128
    SDL_AUDIODRIVER=dummy timeout 30 "$root/build/sim/rechord_sim" --headless --script keys disk.img \
        >"$out/character-$mode.log" 2>&1
    python3 - "$mode" "$out" <<'PY'
from pathlib import Path
from PIL import Image
import sys
mode, out = sys.argv[1], Path(sys.argv[2])
def image(name, box=(24,44,112,132)):
    return Image.open(name + '.bmp').convert('RGB').crop(box)
frames = [image(x) for x in 'abc']
colors = [len(set(im.getdata())) for im in frames]
unique = len({im.tobytes() for im in frames})
if mode in ('force', 'fallback'):
    assert unique > 1 and max(colors) == 1, (mode, colors, unique)
elif mode == 'still':
    assert unique == 1 and max(colors) == 1 and 44 < frames[0].getpixel((0,0))[0] < 58
elif mode == 'no-character':
    assert unique == 1 and frames[0].getpixel((0,0))[0] > 220
else:
    assert unique == 1 and min(colors) > 6, (mode, colors, unique)
if mode == 'force':
    assert image('paused').tobytes() == image('frozen').tobytes()
    assert len(set(image('home', (58,112,90,144)).getdata())) > 6
    assert len(set(image('grid', (8,28,64,84)).getdata())) > 6
audio = [l.split() for l in (out/f'character-{mode}.log').read_text().splitlines() if '[sim] audio ' in l]
assert len(audio) == 2 and int(audio[1][5]) > int(audio[0][5]) and all(x[-2:] == ['0','0'] for x in audio)
print(mode, 'OK, distinct frames:', unique, 'audio OK')
PY
done
