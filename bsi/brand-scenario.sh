#!/usr/bin/env bash
# test.sh creates a private FAT image without a BSI folder.
set -euo pipefail
out=$1/brand
mkdir -p "$out"
run_sim() {
    SDL_AUDIODRIVER=dummy timeout 30 build/sim/rechord_sim --headless --script "$1.keys" disk.img 2>&1 | tee -a "$out/brand.log"
    cp brand-*.bmp "$out/"
}
: >"$out/brand.log"
cat >settings.keys <<'KEYS'
wait 1700
press PLAY
shot brand-home.bmp
press DOWN
press PLAY
press DOWN
press PLAY
press DOWN
press DOWN
press PLAY
wait 400
shot brand-about.bmp
press BACK
press BACK
press UP
press UP
press PLAY
press DOWN
press DOWN
press DOWN
press DOWN
press DOWN
press DOWN
press DOWN
shot brand-on.bmp
press PLAY
press UP
press PLAY
press UP
press PLAY
wait 1900
shot brand-off.bmp
hold POWER 2300
wait 450
quit
KEYS
run_sim settings
mtype -i disk.img@@1M ::/BSI/SETTINGS.TXT | tee "$out/settings.txt"
for key in scroll home character; do grep -qx "$key=off" "$out/settings.txt"; done
mtype -i disk.img@@1M ::/GILB.TXT | grep '^theme=Gothic'
mcopy -i disk.img@@1M "$1/media-demo/BSI/"{CHAR,HOME}.BSM ::/BSI/
cat >restart.keys <<'KEYS'
wait 1600
shot brand-bg0.bmp
wait 650
shot brand-bg1.bmp
press PLAY
press UP
press PLAY
press PLAY
wait 500
press PLAY
wait 650
audio start
shot brand-still0.bmp
wait 2850
shot brand-still1.bmp
audio end
quit
KEYS
run_sim restart
for look in modern retro; do
    printf 'look=%s\nidle=off\n' "$look" >look.txt
    mcopy -o -i disk.img@@1M look.txt ::/GILB.TXT
    printf 'wait 1700\nshot brand-%s.bmp\nquit\n' "$look" >look.keys
    run_sim look
done
