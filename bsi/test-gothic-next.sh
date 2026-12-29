#!/usr/bin/env bash
# From the project root with built fonts and a simulator (optional first argument).
set -euo pipefail
root=$PWD
sim=${1:-"$root/build/sim/rechord_sim"}
out=${2:-"$root/build/bsi15/check"}
assets=${4:-}
mkdir -p "$out"
out=$(realpath "$out")
d=$(mktemp -d /tmp/bsi-check.XXXXXXXX)
trap '[[ $d = /tmp/bsi-check.???????? ]] && rm -rf -- "$d"' EXIT
cd "$d"
mkdir -p disk/BSI disk/Music
media=internal.img
args=()
if [[ ${3:-} == sd ]]; then
    media=card.img
    args=(--sd card.img)
fi
if [[ -n $assets ]]; then
    cp -r "$assets/GILB" "$assets/BSI" disk/
    grep -q '^language=ru' disk/BSI/SETTINGS.TXT
else
    cp -r "$root/build/gothic/GILB" disk/
    printf 'language=ru\n' > disk/BSI/SETTINGS.TXT
    cp "$root/build/gothic/media-demo/BSI/HOME.BSM" disk/BSI/
fi
cp disk/GILB/LOOK.TXT disk/GILB.TXT
printf '\nplay=normal\nscreen_off=never\n' >> disk/GILB.TXT
for title in Alpha Zulu; do
    ffmpeg -loglevel error -f lavfi -i anullsrc=r=44100:cl=stereo -t 24 -sample_fmt s16 \
        -metadata title="$title" -metadata artist="Проверка" "disk/Music/$title.flac"
    printf '[00:00.00]Проверка строки\n[00:04.00]Вторая строка\n' > "disk/Music/$title.lrc"
done
cp "$root/build/gothic/demo-cover112.rgb" disk/Music/cover112.rgb
mv disk/Music/Zulu.flac Zulu.flac
if [[ $media == card.img ]]; then
    mkdir card
    mv disk/Music card/
    sh "$root/sim/mkimage.sh" card card.img 96
fi
sh "$root/sim/mkimage.sh" disk internal.img 96
# Put the alphabetically last track on the FAT volume last.
sleep 2
mcopy -i "$media@@1M" Zulu.flac ::/Music/Zulu.flac
cat > keys <<'KEYS'
wait 2800
shot home.bmp
press MENU
wait 400
press MENU
wait 400
shot library.bmp
press MENU
wait 400
shot lists.bmp
press UP
press PLAY
wait 750
shot recent.bmp
press PLAY
wait 1450
track recent
shot playing.bmp
hold BACK 650
wait 400
shot lyrics.bmp
wait 8800
press MENU
wait 450
press MENU
wait 450
press DOWN
press PLAY
wait 650
shot frequent.bmp
press PLAY
wait 1300
track frequent
press MENU
wait 400
press MENU
wait 400
press MENU
wait 400
shot settings.bmp
press UP
press PLAY
wait 400
shot display.bmp
press DOWN
wait 350
shot language.bmp
press PLAY
wait 5500
shot english.bmp
hold POWER 2300
wait 450
quit
KEYS
SDL_AUDIODRIVER=dummy timeout 55 "$sim" --headless "${args[@]}" --script keys internal.img >"$out/run.log" 2>&1
cp *.bmp "$out/"
mtype -i internal.img@@1M ::/ECHOLOG.TXT > "$out/device.log"
grep -E 'smart:|track (recent|frequent)|BSI firmware|underruns' "$out/run.log"
grep -q 'smart: list 1 count 2' "$out/device.log"
grep -q 'smart: list 2 count 1' "$out/device.log"
grep -q 'BSI firmware ' "$out/device.log"
grep -Eq 'track recent [1-9][0-9]* 0 1 [1-9][0-9]* 44100 0 0 Zulu.flac' "$out/run.log"
grep -Eq 'track frequent [1-9][0-9]* 0 1 [1-9][0-9]* 44100 0 0 Zulu.flac' "$out/run.log"
mtype -i internal.img@@1M ::/BSI/SETTINGS.TXT > "$out/settings.txt"
grep -q '^language=en' "$out/settings.txt"
mcopy -i internal.img@@1M ::/GILB/PLAYS.BIN plays.bin
test "$(stat -c %s plays.bin)" = 2056
# Clear the resume setting so the restart always opens the Home tab.
mtype -i internal.img@@1M ::/GILB.TXT > look.txt
printf '\nresume=off\n' >> look.txt
mcopy -o -i internal.img@@1M look.txt ::/GILB.TXT
cat > again <<'KEYS'
wait 2800
shot reboot.bmp
press MENU
wait 400
press MENU
wait 400
press MENU
wait 400
press DOWN
press PLAY
wait 650
shot persisted.bmp
press PLAY
wait 1200
track persisted
hold POWER 2300
wait 450
quit
KEYS
SDL_AUDIODRIVER=dummy timeout 25 "$sim" --headless "${args[@]}" --script again internal.img >"$out/reboot.log" 2>&1
cp reboot.bmp persisted.bmp "$out/"
grep -Eq 'track persisted [1-9][0-9]* 0 1 [1-9][0-9]* 44100 0 0 Zulu.flac' "$out/reboot.log"
echo "PASS: newest track, listening threshold, playback, language and history after reboot"
