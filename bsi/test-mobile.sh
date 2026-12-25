#!/usr/bin/env bash
# From the project root after preparing build/gothic. No USB hardware required.
set -euo pipefail
root=$PWD
out="$root/build/gothic"
make -s -j8 sim BOARD=512m REVERSE_LISTS=1
dir=$(mktemp -d /tmp/bsi-phone.XXXXXXXX)
trap '[[ $dir == /tmp/bsi-phone.???????? ]] && rm -rf -- "$dir"' EXIT
cd "$dir"
mkdir -p music/Album
cp -r "$root/build/gothic/GILB" music/
cp music/GILB/LOOK.TXT music/GILB.TXT
ffmpeg -loglevel error -f lavfi -i sine=frequency=440:duration=45 -metadata title="Nocturne" -metadata album="Requiem" -metadata artist="Luna" music/Album/01.flac
ffmpeg -loglevel error -i "$root/build/gothic/demo-cover.png" -frames:v 1 cover.jpg
metaflac --import-picture-from=cover.jpg music/Album/01.flac
sh "$root/sim/mkimage.sh" music disk.img 128
cat >keys <<'KEYS'
wait 2000
press PLAY
press UP
press PLAY
press PLAY
press PLAY
wait 2100
shot player.bmp
audio player
press BACK
wait 500
shot home.bmp
press MENU
wait 440
press MENU
wait 700
shot library.bmp
press UP
press PLAY
wait 740
shot grid.bmp
press BACK
wait 400
press MENU
wait 400
press MENU
wait 500
shot settings.bmp
press UP
press UP
press UP
press PLAY
wait 400
shot usb.bmp
press UP
press UP
press PLAY
wait 1050
shot mobile.bmp
press BACK
wait 600
shot exit.bmp
usbdisk true
wait 500
shot cable.bmp
press UP
wait 400
shot phone.bmp
press PLAY
wait 1050
shot connected.bmp
press BACK
wait 500
shot returned.bmp
cableout
wait 200
press UP
press PLAY
press UP
press UP
press UP
press UP
press PLAY
wait 5500
quit
KEYS
SDL_AUDIODRIVER=dummy timeout 45 "$root/build/sim/rechord_sim" --headless --script keys disk.img >"$out/mobile.log" 2>&1 || { tail -16 "$out/mobile.log"; exit 1; }
# On cable connect -> Mobile DAC survives a restart and bypasses Ask.
mtype -i disk.img@@1M ::GILB.TXT | grep -Fx 'usb=mobile'
cat >auto-keys <<'KEYS'
wait 2600
usbdisk true
wait 1100
shot auto.bmp
press BACK
wait 500
cableout
quit
KEYS
SDL_AUDIODRIVER=dummy timeout 12 "$root/build/sim/rechord_sim" --headless --script auto-keys disk.img >>"$out/mobile.log" 2>&1
python3 - <<'PY'
from PIL import Image
a=Image.new('RGB',(640,1020))
for i,title in enumerate('player home library grid settings usb mobile exit cable phone connected returned'.split()):
    a.paste(Image.open(title+'.bmp'),(i%2*320,i//2*170))
for screen, box in [('player', (23, 44, 113, 132)), ('home', (58, 112, 90, 144)), ('grid', (8, 28, 64, 84))]:
    assert len(set(Image.open(screen+'.bmp').crop(box).getdata())) > 6, screen
def body(name):
    return Image.open(name+'.bmp').crop((0, 25, 320, 154)).tobytes()
assert body('mobile') != body('usb') and body('mobile') != body('exit')
assert body('cable') != body('phone')
assert body('mobile') == body('connected') == body('auto')
assert body('returned') != body('connected')
a.save('test-ui.png')
PY
cp test-ui.png "$out/mobile.png"
tail -16 "$out/mobile.log"
