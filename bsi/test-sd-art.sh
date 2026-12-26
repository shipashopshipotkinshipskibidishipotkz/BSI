#!/usr/bin/env bash
# Cold boots on fresh internal storage with a shared FAT32 microSD image.
set -euo pipefail
root=$PWD
out="$root/build/gothic"
make -s -j8 sim BOARD=512m REVERSE_LISTS=1
dir=$(mktemp -d /tmp/bsi-sd-art.XXXXXXXX)
trap '[[ $dir == /tmp/bsi-sd-art.???????? ]] && rm -rf -- "$dir"' EXIT
cd "$dir"
mkdir -p music/Album music/BSI card
cp -r "$out/GILB" music/
cp music/GILB/LOOK.TXT music/GILB.TXT
ffmpeg -loglevel error -f lavfi -i sine=frequency=440:duration=45 -metadata title="Nocturne" \
    -metadata album="Requiem" -metadata artist="Luna" music/Album/01.flac
python3 - <<'PY'
from PIL import Image
import random
rng = random.Random(4242)
im = Image.frombytes('RGB', (1200,1200), rng.randbytes(3*1200*1200))
# A filtered white-noise field tends to grey. Keep the entropy load and
# measure the rendered dynamic range on a real gradient through its centre.
ramp = Image.linear_gradient('L').rotate(90).resize((1200,180))
im.paste(ramp, (0,510))
im.save('front.jpg', quality=80)
PY
metaflac --import-picture-from=front.jpg music/Album/01.flac
sh "$root/sim/mkimage.sh" card sd.img 128
cat >keys <<'KEYS'
wait 2400
press PLAY
press UP
press PLAY
press PLAY
press PLAY
wait 600
audio early
shot early.bmp
wait 3800
audio late
shot late.bmp
hold POWER 2300
wait 350
quit
KEYS
for pass in cold warm corrupt; do
    sh "$root/sim/mkimage.sh" music "internal-$pass.img" 128
    SDL_AUDIODRIVER=dummy timeout 25 "$root/build/sim/rechord_sim" --headless --sd sd.img --script keys \
        "internal-$pass.img" 2>&1 | tee "$out/cache-$pass.log"
    cp early.bmp "$out/cache-$pass-early.bmp"
    cp late.bmp "$out/cache-$pass-late.bmp"
    mcopy -i sd.img@@1M '::/GILB/ART1/*/*.BIN' "$pass.bin"
    python3 - "$pass" "$out" <<'PY'
from pathlib import Path
from PIL import Image
import sys
mode, out = sys.argv[1], Path(sys.argv[2])
def sample(name):
    return Image.open(name+'.bmp').crop((28,50,105,120))
early, late = sample('early'), sample('late')
assert len(set(late.getdata())) > 12
assert (early.tobytes() == late.tobytes()) == (mode == 'warm'), mode
audio = [line.split() for line in (out/f'cache-{mode}.log').read_text().splitlines() if '[sim] audio ' in line]
assert len(audio) == 2 and int(audio[1][5]) > int(audio[0][5]) and all(x[-2:] == ['0','0'] for x in audio)
data = Path(mode+'.bin').read_bytes()
assert len(data)==6300 and data[:4]==b'BSA1'
assert data == Path('cold.bin').read_bytes()
print(mode, len(data), 'bytes, audio OK, early frame matches final:', early.tobytes()==late.tobytes())
if mode=='warm':
    Path('damaged.bin').write_bytes(data[:-1]+bytes([data[-1]^1]))
PY
    if [[ $pass == warm ]]; then
        path=$(mdir -b -s -i sd.img@@1M ::/GILB/ART1/ | grep -i '\.bin$')
        mcopy -o -i sd.img@@1M damaged.bin "$path"
    fi
done
