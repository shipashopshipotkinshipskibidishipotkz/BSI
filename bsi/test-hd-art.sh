#!/usr/bin/env bash
# Real ART2 cache on emulated FAT32. Only synthetic art and generated silence.
set -euo pipefail
root=$PWD
out="$root/build/gothic"
make -s -j8 sim BOARD=512m REVERSE_LISTS=1
dir=$(mktemp -d /tmp/bsi-hd-art.XXXXXXXX)
trap '[[ $dir == /tmp/bsi-hd-art.???????? ]] && rm -rf -- "$dir"' EXIT
cd "$dir"
mkdir -p disk/Album disk/BSI
cp -r "$out/GILB" disk/
cp disk/GILB/LOOK.TXT disk/GILB.TXT
sed -i 's/ tint=gray//g' disk/GILB/LAYOUTS/Gothic.txt
ffmpeg -loglevel error -f lavfi -i anullsrc=r=44100:cl=stereo -t 25 -metadata title="Resolution" disk/Album/01.flac
export PYTHONPATH="$root/bsi:$root/build/studio-lib:${PYTHONPATH:-}"
python3 - <<'PY'
from pathlib import Path
from PIL import Image,ImageDraw
from studio_tracks import jpeg
img = Image.new('RGB',(560,560),'#131f3a')
d = ImageDraw.Draw(img)
for x in range(-500,560,16):
    d.line((x,0,x+480,559),fill='#edfce5',width=6)
d.ellipse((95,95,465,465),fill='#b55a42',outline='#fff',width=6)
for i in range(10,165,14):
    d.ellipse((280-i,280-i,280+i,280+i),outline='#212233',width=5)
Path('front.jpg').write_bytes(jpeg(img))
PY
metaflac --import-picture-from=front.jpg disk/Album/01.flac
python3 - <<'PY'
from pathlib import Path
from threading import Event
from studio_tracks import prepare_cache
result,err=prepare_cache([Path('disk/Album/01.flac')],Path('cache'),Event(),lambda *_:None,True)
assert not err and result['saved']==1
file=next(Path('cache').rglob('*.BIN'))
assert file.stat().st_size==31744
Path('reference.bin').write_bytes(file.read_bytes())
PY
cat >keys <<'KEYS'
wait 2000
press PLAY
press UP
press PLAY
press PLAY
press PLAY
wait 500
audio early
wait 2100
shot player.bmp
audio late
quit
KEYS
for mode in internal sd damaged; do
    mkdir "card-$mode"
    cp -r disk "$mode"
    if [[ $mode == internal ]]; then
        cp -r cache/GILB/ART2 "$mode/GILB/"
    else
        cp -r cache/GILB "card-$mode/"
    fi
    if [[ $mode == damaged ]]; then
        python3 - <<'PY'
from pathlib import Path
p=next(Path('card-damaged').rglob('*.BIN'))
b=bytearray(p.read_bytes())
b[-1]^=1
p.write_bytes(b)
PY
    fi
    sh "$root/sim/mkimage.sh" "$mode" "$mode.img" 128
    args=()
    if [[ $mode != internal ]]; then
        sh "$root/sim/mkimage.sh" "card-$mode" "sd-$mode.img" 128
        args=(--sd "sd-$mode.img")
    fi
    SDL_AUDIODRIVER=dummy timeout 25 "$root/build/sim/rechord_sim" --headless "${args[@]}" --script keys "$mode.img" \
        >"$out/hd-$mode.log" 2>&1
    python3 - "$mode" "$out" <<'PY'
from PIL import Image, ImageChops, ImageStat
from pathlib import Path
import sys
mode=sys.argv[1]
out=Path(sys.argv[2])
pic=Image.open('player.bmp').convert('RGB')
pic.save(out/f'hd-{mode}.png')
art=pic.crop((22,42,114,134))
data=Path('reference.bin').read_bytes()
def error(n,pos):
    src=Image.frombytes('RGB',(n,n),data[pos:pos+n*n*2],'raw','BGR;16')
    # Pixel-centre bilinear as on the panel, without Pillow's widening prefilter.
    expected=src.transform(art.size,Image.Transform.AFFINE,(n/92,0,0,0,n/92,0),Image.Resampling.BILINEAR)
    return sum(ImageStat.Stat(ImageChops.difference(art,expected)).mean)/3
small,large = error(56,28),error(112,6656)
print(mode,'MAE vs 56/112',round(small,2),round(large,2))
assert (small+4 < large if mode=='damaged' else large+4 < small)
audio=[x.split() for x in (out/f'hd-{mode}.log').read_text().splitlines() if '[sim] audio ' in x]
assert len(audio)==2 and int(audio[1][5])>int(audio[0][5]) and all(x[-2:]==['0','0'] for x in audio)
print(mode,'audio OK')
PY
done
