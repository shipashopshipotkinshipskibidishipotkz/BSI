#!/usr/bin/env bash
set -euo pipefail
out=$PWD/build/gothic
mkdir -p "$out"
dir=$(mktemp -d /tmp/bsi-lib.XXXXXXXX)
trap '[[ $dir == /tmp/bsi-lib.???????? ]] && rm -rf -- "$dir"' EXIT
rsync -rt --exclude=.work firmware "$dir/"
cd "$dir"
s=firmware/services
# Link the actual lazy queue reader without pulling the UI's weak callbacks
# into the host library job. The linker discards unrelated screens.
cc -std=gnu99 -O2 -Wno-format-truncation -DLIB_HOST -DBOARD=2 -Ifirmware -I"$s" -Ifirmware/player -Ifirmware/drivers \
    -ffunction-sections -fdata-sections -c firmware/ui/lib_ui.c -o ui.o
objcopy --keep-global-symbol=lib_ui_entry ui.o
cc -std=c99 -O2 -DLIB_HOST -DTEST_PLAYLIST -Ifirmware -I"$s" -ffunction-sections -Wl,--gc-sections ui.o \
    "$s"/tests/test_lib.c "$s"/smart.c "$s"/lib_{coll,io,sort,scan,dir,build,idx,fsx,job,m3u,tags}.c \
    "$s"/{fs_target,fs_write_host,fs_write_ext,dirlist,tags}.c firmware/audio/{ape,mp3}_info.c -o libtest
truncate -s 256M sd.img
mkfs.fat -F32 sd.img >/dev/null
python3 - <<'PY'
from pathlib import Path
import wave
with wave.open('tone.wav','wb') as w:
    w.setparams((1,2,44100,0,'NONE',''))
    w.writeframes(bytes(1024))
tone = Path('tone.wav').read_bytes()
Path('GILB').mkdir()
# Sector one is readable. A marked second sector simulates a mid-file error.
prefix = '#EXTM3U\n' + ('#' + 'x'*34 + '\n')*14
assert len(prefix) == 512
Path('BSI.M3U8').write_text(prefix + '#IO-IMPORT\nD00/T000.wav\n')
with open('GILB/BSI.M3U8','w') as f:
    print(prefix + '#IO-EDIT',file=f)
    for d in range(50):
        folder = Path(f'D{d:02}')
        folder.mkdir()
        for t in range(100):
            path = folder / f'T{t:03}.wav'
            path.write_bytes(tone)
            if d*100+t < 2048:
                print('../'+str(path),file=f)
PY
mcopy -s -i sd.img GILB BSI.M3U8 D* ::/
./libtest sd.img playlistfaults | tee "$out/library.log"
grep -q '^playlist read faults OK' "$out/library.log"
mtype -i sd.img ::/BSI.M3U8 | cmp BSI.M3U8 -
mtype -i sd.img ::/GILB/BSI.M3U8 | cmp GILB/BSI.M3U8 -
./libtest sd.img --io-busy 5 index full view playlist | tee -a "$out/library.log"
./libtest sd.img --io-busy 3 index view | tee -a "$out/library.log"
test "$(grep -c '^stats .*ok=1 tracks=5000 .*io_viol=0 ' "$out/library.log")" = 2
grep -q '^playlist OK' "$out/library.log"
grep -q '^queue index OK' "$out/library.log"
./libtest sd.img --vol 0 --vclock 100 index smart | tee -a "$out/library.log"
grep -q '^smart lists OK' "$out/library.log"

# Reuse the FAT image as Internal to check the actual screenshot writer.
cc -std=c99 -O2 -Ifirmware -I"$s" -ffunction-sections -Wl,--gc-sections \
    "$s"/{test_screenshot,screenshot,fs_target,fs_write_host,fs_write_ext}.c \
    firmware/drivers/{display,text,fonts/fonts_s8,panel_init_rknanoc,font,font8x8,panel_io_sim}.c -o shots
./shots sd.img | tee -a "$out/library.log"
mcopy -i sd.img ::/SHOT1.BMP ::/SHOT2.BMP .
cmp SHOT1.BMP SHOT2.BMP
python3 - <<'PY'
from pathlib import Path
from struct import unpack_from
data = Path('SHOT1.BMP').read_bytes()
assert len(data) == 512+320*170*2 and unpack_from('<ii',data,18) == (320,-170)
for x,y,c in [(0,0,0xf800),(100,84,31),(199,89,31),(319,169,0x7e0),(319,159,0)]:
    assert unpack_from('<H',data,512+2*(320*y+x))[0] == c
print('BMP rows, edges and final partial band OK')
PY
