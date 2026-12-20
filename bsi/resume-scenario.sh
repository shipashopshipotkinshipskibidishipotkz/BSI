#!/usr/bin/env bash
# Called from test.sh in the disposable simulator build directory.
set -euo pipefail
out=$1
run_sim() {
    SDL_AUDIODRIVER=dummy timeout 18 build/sim/rechord_sim --headless --script "$1.keys" "$2.img" 2>&1 | tee -a resume.log
}
cat >shutdown.keys <<'KEYS'
wait 1600
shot resume-empty.bmp
press PLAY
press UP
press PLAY
press PLAY
press DOWN
press PLAY
wait 2800
position shutdown
hold POWER 2300
wait 450
quit
KEYS
run_sim shutdown disk
mcopy -i disk.img@@1M ::/GILB/QUEUE.BIN saved.bin
cat >idle.keys <<'KEYS'
wait 1600
position idle
shot resume-home.bmp
hold POWER 2300
wait 450
quit
KEYS
run_sim idle disk
mcopy -i disk.img@@1M ::/GILB/QUEUE.BIN again.bin
cmp saved.bin again.bin
for mode in track off missing; do cp disk.img "$mode.img"; done
cat >play.keys <<'KEYS'
wait 1600
position restart
press PLAY
wait 600
position play
shot resume-play.bmp
wait 1100
position later
quit
KEYS
run_sim play disk
for mode in track off missing; do
    if [[ $mode == missing ]]; then
        mdel -i missing.img@@1M ::/Requiem/02.flac
    else
        mtype -i "$mode.img@@1M" ::/GILB.TXT | sed "s/^resume=folder/resume=$mode/" >config.txt
        mcopy -o -i "$mode.img@@1M" config.txt ::/GILB.TXT
    fi
    printf 'wait 1600\nposition %s\n' "$mode" >check.keys
    if [[ $mode != track ]]; then
        printf 'shot resume-%s.bmp\npress PLAY\nwait 500\nposition %s_play\n' "$mode" "$mode" >>check.keys
    fi
    echo quit >>check.keys
    run_sim check "$mode"
done
cp resume*.bmp resume.log saved.bin "$out/"
python3 - <<'PY'
import struct
rows = {p[2]: list(map(int,p[3:])) for line in open('resume.log')
        if line.startswith('[sim] position ') for p in [line.split()]}
magic,n,index,ms = struct.unpack('<4I',open('saved.bin','rb').read(16))
assert magic == 0x31455551 and n == 2 and index == 1 and ms > 2500, (n,index,ms)
for label in ('idle','restart','off','off_play','missing','missing_play'):
    assert rows[label][0] == 0, (label,rows[label])
for label in ('play','later','track'):
    seq,i,cluster,base,frames,rate,underruns = rows[label]
    assert seq and i == index and cluster == rows['shutdown'][2] and rate == 44100
    assert abs(base*1000/rate-ms) < 110 and frames > base and not underruns
    print(f'{label}: saved {ms} ms, start {base*1000/rate:.2f} ms, now {frames*1000/rate:.2f} ms')
assert rows['later'][4] > rows['play'][4] + 35000
print('PASS: cold PLAY, idle shutdown, auto, off, missing track')
PY
