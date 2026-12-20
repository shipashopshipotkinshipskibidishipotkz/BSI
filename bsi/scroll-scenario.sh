#!/usr/bin/env bash
set -euo pipefail
cat <<'KEYS'
wait 1700
press PLAY
press UP
press PLAY
press PLAY
wait 500
press PLAY
wait 230
KEYS
for ((i=0; i<300; i++)); do
    printf 'audio f%d\nshot scroll-%03d.bmp\nwait 40\n' "$i" "$i"
done
cat <<'KEYS'
pressure 1
wait 150
shot scroll-low0.bmp
audio low0
wait 1750
shot scroll-low1.bmp
audio low1
pressure 0
KEYS
for ((i=0; i<16; i++)); do
    printf 'wait 1000\naudio tail%d\n' "$i"
done
cat <<'KEYS'
press POWER
wait 350
shot scroll-dark0.bmp
wait 1000
shot scroll-dark1.bmp
audio dark
press POWER
wait 600
shot scroll-wake.bmp
audio wake
hold PLAY 650
wait 600
audio next
shot scroll-short0.bmp
wait 2000
shot scroll-short1.bmp
audio short
quit
KEYS
