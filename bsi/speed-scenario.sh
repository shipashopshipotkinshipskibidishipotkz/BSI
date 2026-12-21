#!/usr/bin/env bash
set -euo pipefail
out=$1/speed
mkdir -p "$out"
sh sim/mkimage.sh music disk.img 128
cat >keys <<'KEYS'
wait 1700
press PLAY
press DOWN
press PLAY
press UP
press PLAY
press DOWN
press DOWN
press DOWN
press DOWN
shot normal.bmp
press PLAY
press UP
press PLAY
press PLAY
wait 1900
shot custom.bmp
hold POWER 2300
wait 450
quit
KEYS
run_sim() {
    SDL_AUDIODRIVER=dummy timeout 25 build/sim/rechord_sim --headless --script keys disk.img 2>&1 | tee "$out/$1.log"
}
run_sim settings
cp normal.bmp custom.bmp "$out/"
mtype -i disk.img@@1M ::/BSI/SETTINGS.TXT | tee "$out/settings.txt"
grep -qx 'text_speed=fast' "$out/settings.txt"
grep -qx 'anim_speed=slow' "$out/settings.txt"

# Cold boot with mixed settings, then compare against matched presets.
for speed in custom slow normal fast; do
    if [[ $speed != custom ]]; then
        printf 'text_speed=%s\nanim_speed=%s\n' "$speed" "$speed" >speed.txt
        mcopy -o -i disk.img@@1M speed.txt ::/BSI/SETTINGS.TXT
    fi
    {
        printf 'wait 1700\npress PLAY\npress UP\npress PLAY\npress PLAY\nwait 500\npress PLAY\nwait 250\n'
        for ((i=0;i<100;i++)); do
            printf 'audio p%d\nshot %s-p%d.bmp\nwait 35\n' "$i" "$speed" "$i"
        done
        printf 'down BACK\nwait 80\nup BACK\n'
        for ((i=0;i<65;i++)); do
            printf 'audio h%d\nshot %s-h%d.bmp\nwait 35\n' "$i" "$speed" "$i"
        done
        printf 'quit\n'
    } >keys
    run_sim "$speed"
    cp "$speed"-*.bmp "$out/"
done
