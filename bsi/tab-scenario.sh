#!/usr/bin/env bash
set -euo pipefail

transition() {
    local key=$1 name=$2

    printf 'down %s\nwait 80\nup %s\n' "$key" "$key"
    for frame in {00..11}; do
        printf 'shot tab-%s-%s.bmp\nwait 30\n' "$name" "$frame"
    done
    printf 'shot tab-%s-end.bmp\naudio %s\n' "$name" "$name"
}

cat <<'KEYS'
wait 2600
press PLAY
press UP
press PLAY
press PLAY
press PLAY
wait 1300
shot tab-player-start.bmp
audio start
KEYS
transition BACK home
transition MENU player
transition MENU library
transition MENU playlists
transition MENU settings
transition MENU right-edge
transition BACK back-playlists
transition BACK back-library
transition BACK back-player
transition BACK back-home
transition BACK left-edge

cat <<'KEYS'
down MENU
wait 80
up MENU
wait 95
down BACK
wait 80
up BACK
wait 380
shot tab-interrupted.bmp
audio end
quit
KEYS
