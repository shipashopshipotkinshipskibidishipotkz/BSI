#!/usr/bin/env bash
set -euo pipefail

capture() {
    local name=$1 period=$2 count=$3

    for ((i=0; i<count; i++)); do
        printf 'shot media-%s-%02d.bmp\nwait %d\n' "$name" "$i" "$period"
    done
}

printf 'wait 280\n'
capture splash 100 11
printf 'wait 830\n'
capture idle 200 8
cat <<'KEYS'
press PLAY
press UP
press PLAY
press PLAY
press PLAY
wait 2350
audio start
KEYS
capture dancer 125 15
cat <<'KEYS'
audio dancer
press BACK
wait 360
KEYS
capture background 200 12
cat <<'KEYS'
audio home
press MENU
wait 530
audio return
press PLAY
wait 380
shot media-paused-0.bmp
wait 500
shot media-paused-1.bmp
press PLAY
wait 410
KEYS
capture resumed 125 6
cat <<'KEYS'
press POWER
wait 300
shot media-asleep-0.bmp
wait 535
shot media-asleep-1.bmp
quit
KEYS
