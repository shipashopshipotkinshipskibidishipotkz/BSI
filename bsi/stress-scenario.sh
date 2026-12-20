#!/usr/bin/env bash
# One continuous FLAC, fast metadata and media, repeated trips to Home.
set -euo pipefail
out=$1/stress
mkdir -p "$out"
# Invalidate the previous success report before a fresh capture.
: >"$out/result.txt"
printf 'text_speed=fast\nanim_speed=fast\n' >music/BSI/SETTINGS.TXT
sh sim/mkimage.sh music disk.img
{
    printf 'wait 1700\npress PLAY\npress UP\npress PLAY\npress PLAY\nwait 500\npress PLAY\nwait 1300\naudio start\n'
    for ((cycle=1; cycle<=90; cycle++)); do
        for ((i=1; i<=16; i++)); do
            printf 'wait 1000\naudio p%d_%d\n' "$cycle" "$i"
        done
        printf 'shot player-%d.bmp\npress BACK\nwait 300\naudio home%d\n' "$cycle" "$cycle"
        printf 'shot home-%d.bmp\n' "$cycle"
        for i in 1 2 3; do printf 'wait 1000\naudio h%d_%d\n' "$cycle" "$i"; done
        printf 'press MENU\nwait 300\naudio return%d\nwait 1000\naudio cycle%d\n' "$cycle" "$cycle"
    done
    printf 'quit\n'
} >keys
SDL_AUDIODRIVER=dummy timeout 2300 build/sim/rechord_sim --headless --script keys disk.img 2>&1 | tee "$out/audio.log"
cp player-*.bmp home-*.bmp "$out/"
