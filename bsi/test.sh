#!/usr/bin/env bash
set -euo pipefail
root=$PWD
dir=$(mktemp -d /tmp/gothic.XXXXXXXX)
trap '[[ $dir == /tmp/gothic.???????? ]] && rm -rf -- "$dir"' EXIT
rsync -rt --exclude=.work Makefile firmware tools sdk sim "$dir/"
cd "$dir"
# Only the simulator stub in the temporary tree has the outdated qualifier.
sed -i 's/int usb_msc_run(const usb_lun_t/int usb_msc_run(usb_lun_t/' sim/sim_hw.c
make -s sim BOARD=512m REVERSE_LISTS=1 -j8
cc -std=c99 -Wall -Werror -Ifirmware/theme -o test_theme firmware/theme/tests/test_theme.c firmware/theme/{theme,themes_builtin,theme_file}.c
./test_theme | tail -1
mkdir music
ffmpeg -loglevel error -f lavfi -i sine=frequency=440:duration=45 -metadata title="Ночь Night 夜" -metadata artist="Луна 月明かり" -metadata album="Requiem カノン" music/track.flac
cp -r "$root/build/gothic/GILB" music/
cp music/GILB/LOOK.TXT music/GILB.TXT
sh sim/mkimage.sh music disk.img 128
cat >keys <<KEYS
wait 220
shot splash.bmp
wait 2400
shot idle.bmp
press BACK
wait 450
shot home.bmp
press UP
wait 450
shot list.bmp
press PLAY
wait 450
press PLAY
wait 650
press PLAY
wait 1500
shot play.bmp
press PLAY
wait 500
shot pause.bmp
quit
KEYS
SDL_AUDIODRIVER=dummy timeout 25 build/sim/rechord_sim --headless --script keys disk.img
cp *.bmp "$root/build/gothic/"
