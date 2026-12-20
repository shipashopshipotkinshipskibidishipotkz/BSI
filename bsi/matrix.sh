#!/usr/bin/env bash
# Run in the disposable simulator directory prepared by test.sh.
set -euo pipefail
out=$1/matrix
mkdir -p "$out" music/BSI
cp -r "$1/GILB" music/
cp music/GILB/LOOK.TXT music/GILB.TXT
printf '\nscreen_off=never\n' >>music/GILB.TXT
printf 'text_speed=fast\nanim_speed=fast\n' >music/BSI/SETTINGS.TXT
cp "$1/media-demo/BSI/CHAR.BSM" music/BSI/
d=music/Requiem
i=0
for spec in flac:flac libmp3lame:mp3 aac:m4a alac:m4a pcm_s16le:wav pcm_f32le:wav \
            pcm_s24be:aiff libvorbis:ogg libopus:opus wavpack:wv wmav1:wma wmav2:wma; do
    printf -v name '%03d.%s' "$i" "${spec#*:}"
    ffmpeg -loglevel error -f lavfi -i "sine=frequency=$((440+i*10)):duration=5" \
        -metadata title="BSI long title Полночь у реки 月明かり $i" -ac 2 -c:a "${spec%:*}" "$d/$name"
    i=$((i+1))
done
printf 'fLaC' >"$d/012.flac"
printf 'ID3' >"$d/013.mp3"
: >"$d/014.m4a"
printf 'OggS' >"$d/015.ogg"
printf 'RIFF' >"$d/016.wav"
printf 'MAC ' >"$d/017.ape"
python3 "$(dirname "$0")/dsd-samples.py"
for i in {020..206}; do cp "$d/000.flac" "$d/$i.flac"; done
sh sim/mkimage.sh music disk.img
{
    printf 'wait 1800\npress PLAY\npress UP\npress PLAY\npress PLAY\nwait 500\npress PLAY\n'
    for i in {0..200}; do
        if ((i)); then printf 'hold PLAY 650\n'; fi
        if ((i<4)); then printf 'wait 800\n'; fi
        printf 'wait 320\ntrack a%d\nwait 150\ntrack b%d\n' "$i" "$i"
    done
    printf 'quit\n'
} >keys
SDL_AUDIODRIVER=dummy timeout 350 build/sim/rechord_sim --headless --script keys disk.img 2>&1 | tee "$out/matrix.log"
python3 "$(dirname "$0")/check-matrix.py" "$out/matrix.log"
