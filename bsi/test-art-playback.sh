#!/usr/bin/env bash
# Linux/WSL. Exercise PLAY while a large embedded picture is still pending.
set -euo pipefail
root=$PWD
out="$root/build/gothic"
make -s -j8 sim BOARD=512m REVERSE_LISTS=1
dir=$(mktemp -d /tmp/bsi-art.XXXXXXXX)
trap '[[ $dir == /tmp/bsi-art.???????? ]] && rm -rf -- "$dir"' EXIT
cd "$dir"
mkdir -p music/Album music/BSI
cp -r "$out/GILB" music/
cp music/GILB/LOOK.TXT music/GILB.TXT
ffmpeg -loglevel error -f lavfi -i sine=frequency=440:duration=45 -metadata title="Nocturne" \
    -metadata album="Requiem" -metadata artist="Luna" source.flac
python3 - <<'PY'
from PIL import Image
import random
rng = random.Random(4242)
for size, ext in [(1500, 'jpg'), (600, 'png')]:
    image = Image.frombytes('RGB', (size, size), rng.randbytes(3*size*size))
    # High-entropy background plus a resolvable ramp. Correct filtering
    # removes noise, which by itself cannot certify a decoded picture.
    ramp = Image.linear_gradient('L').rotate(90).resize((size,size//6))
    image.paste(ramp, (0,5*size//12))
    image.save('front.' + ext, quality=80)
PY
cat >keys <<'KEYS'
wait 2000
press PLAY
press UP
press PLAY
press PLAY
press PLAY
wait 400
audio start
press PLAY
wait 250
audio paused
press PLAY
wait 250
audio resumed
shot pending.bmp
pressure 1
wait 400
audio pressure
pressure 0
wait 4800
audio end
shot done.bmp
quit
KEYS
for mode in jpg png off none; do
    cp source.flac music/Album/01.flac
    if [[ $mode == off ]]; then
        printf 'embedded_art=off\n' >music/BSI/SETTINGS.TXT
        metaflac --import-picture-from=front.jpg music/Album/01.flac
    elif [[ $mode != none ]]; then
        metaflac --import-picture-from="front.$mode" music/Album/01.flac
    else
        printf 'embedded_art=on\n' >music/BSI/SETTINGS.TXT
    fi
    sh "$root/sim/mkimage.sh" music "$mode.img" 128
    SDL_AUDIODRIVER=dummy timeout 25 "$root/build/sim/rechord_sim" --headless --script keys "$mode.img" \
        2>&1 | tee "$out/art-$mode.log"
    python3 - "$mode" "$out" <<'PY'
from pathlib import Path
from PIL import Image
import sys
mode, out = sys.argv[1], Path(sys.argv[2])
samples = {x[2]: list(map(int, x[3:])) for line in (out/f'art-{mode}.log').read_text().splitlines()
           if (x := line.split())[:2] == ['[sim]', 'audio']}
for key in ('start', 'paused', 'resumed', 'pressure', 'end'):
    ms, seq, frames, rate, underruns, paused = samples[key]
    assert seq and seq == samples['start'][1] and rate == 44100
    assert underruns == 0 and paused == (key == 'paused'), (mode, key, samples)
assert samples['end'][2] > samples['pressure'][2] > samples['resumed'][2]
for name in ('pending', 'done'):
    im = Image.open(name+'.bmp')
    im.save(out/f'art-{mode}-{name}.png')
    box = im.crop((28, 50, 105, 120))
    # The centre ramp spans most of the 32-tone Gothic palette.
    colors = len(set(box.getdata()))
    print(mode, name, colors, 'colors')
    assert (colors > 12) == (mode in ('jpg','png') and name == 'done'), (mode, name, colors)
PY
done

# Toggle using the actual Display menu and check the persisted value.
cat >toggle.keys <<'KEYS'
wait 2800
press MENU
wait 430
press MENU
wait 430
press MENU
wait 430
press MENU
wait 430
press UP
press PLAY
wait 450
press DOWN
press DOWN
press DOWN
press DOWN
wait 300
shot on.bmp
press PLAY
wait 1800
shot off.bmp
hold POWER 2300
wait 450
quit
KEYS
sh "$root/sim/mkimage.sh" music settings.img 128
SDL_AUDIODRIVER=dummy timeout 20 "$root/build/sim/rechord_sim" --headless --script toggle.keys settings.img
cp on.bmp "$out/art-on.bmp"
cp off.bmp "$out/art-off.bmp"
mtype -i settings.img@@1M ::/ECHOLOG.TXT > "$out/art-settings.log"
mtype -i settings.img@@1M ::/BSI/SETTINGS.TXT | grep -x 'embedded_art=off'
