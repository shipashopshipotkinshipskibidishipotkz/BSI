#!/usr/bin/env bash
set -euo pipefail
root=$PWD
mode=${1:-gallery}
dir=$(mktemp -d /tmp/gothic.XXXXXXXX)
trap '[[ $dir == /tmp/gothic.???????? ]] && rm -rf -- "$dir"' EXIT
rsync -rt --exclude=.work Makefile firmware tools sdk sim "$dir/"
cd "$dir"
make -s sim BOARD=512m REVERSE_LISTS=1 -j8
cc -std=c99 -Wall -Werror -Ifirmware/theme -o test_theme firmware/theme/tests/test_theme.c firmware/theme/{theme,themes_builtin,theme_file}.c
./test_theme | tail -1

# All scenarios use the same simulator binary, each with a fresh disk.
run_scenario() (
mode=$1
case "$mode" in
    gallery|tabs|resume|brand|scroll|media|stress|speed|matrix|fate) ;;
    *) echo "Unknown scenario: $mode" >&2; exit 2 ;;
esac
mkdir "test-$mode"
cd "test-$mode"
ln -s ../build ../sim .
mkdir -p music/Requiem
if [[ $mode == matrix || $mode == fate ]]; then
    bash "$root/bsi/$mode.sh" "$root/build/gothic"
    exit
fi
ffmpeg -loglevel error -f lavfi -i sine=frequency=440:duration=45 -metadata title="Night · Ночь · 夜" \
    -metadata artist="Луна Moon 月明かり" -metadata album="Requiem カノン" music/Requiem/01.flac
ffmpeg -loglevel error -f lavfi -i sine=frequency=493:duration=45 -metadata title="Vesper · Вечер · 夕暮れ" \
    -metadata artist="Луна Moon 月明かり" -metadata album="Requiem カノン" music/Requiem/02.flac
duration=60
if [[ $mode == stress ]]; then duration=2400; fi
if [[ $mode == scroll || $mode == brand || $mode == speed || $mode == stress ]]; then
    ffmpeg -y -loglevel error -f lavfi -i sine=frequency=440:duration=$duration \
        -metadata title="I · Полночь над старым городом у реки" \
        -metadata artist="The Choir of the Silent Cathedral" \
        -metadata album="月明かりの下で静かに眠る街の物語" music/Requiem/01.flac
    if [[ $mode == stress || $mode == speed ]]; then
        mkdir music/BSI
        cp "$root/build/gothic/media-demo/BSI/"{CHAR,HOME}.BSM music/BSI/
    elif [[ $mode == scroll ]]; then
        mkdir music/BSI
        cp "$root/build/gothic/media-demo/BSI/CHAR.BSM" music/BSI/
    fi
elif [[ $mode == media ]]; then
    cp -r "$root/build/gothic/media-demo/BSI" music/
else
    cp "$root/build/gothic/demo-cover112.rgb" music/Requiem/cover112.rgb
    cp "$root/build/gothic/demo-cover56.rgb" music/Requiem/cover56.rgb
fi
printf '%s\n' '[00:00.00]Night falls · Ночь · 夜' '[00:20.00]Moonlight · Лунный свет · 月明かり' >music/Requiem/01.lrc
cp -r "$root/build/gothic/GILB" music/
cp music/GILB/LOOK.TXT music/GILB.TXT
if [[ $mode == scroll || $mode == stress || $mode == speed ]]; then
    printf '\nscreen_off=never\n' >>music/GILB.TXT
fi
if [[ $mode == stress || $mode == speed ]]; then
    bash "$root/bsi/$mode-scenario.sh" "$root/build/gothic"
    exit
fi
sh sim/mkimage.sh music disk.img 128
if [[ $mode == scroll ]]; then
    bash "$root/bsi/scroll-scenario.sh" >keys
    SDL_AUDIODRIVER=dummy timeout 70 build/sim/rechord_sim --headless --script keys disk.img 2>&1 | tee scroll.log
    mkdir -p "$root/build/gothic/scroll"
    cp scroll-*.bmp scroll.log "$root/build/gothic/scroll/"
    exit
fi
if [[ $mode == brand ]]; then
    bash "$root/bsi/brand-scenario.sh" "$root/build/gothic"
    exit
fi
if [[ $mode == resume ]]; then
    bash "$root/bsi/resume-scenario.sh" "$root/build/gothic"
    exit
fi
if [[ $mode == media ]]; then
    bash "$root/bsi/media-scenario.sh" >keys
    SDL_AUDIODRIVER=dummy timeout 30 build/sim/rechord_sim --headless --script keys disk.img 2>&1 | tee media.log
    cp media-*.bmp media.log "$root/build/gothic/"

    cat >skip.keys <<KEYS
wait 280
down MENU
wait 80
up MENU
wait 475
shot media-skip.bmp
quit
KEYS
    SDL_AUDIODRIVER=dummy timeout 8 build/sim/rechord_sim --headless --script skip.keys disk.img

    printf 'BSM1' >music/BSI/SPLASH.BSM
    printf 'BSM1' >music/BSI/CHAR.BSM
    cp "$root/build/gothic/media-demo/still/BSI/HOME.BSM" music/BSI/
    sh sim/mkimage.sh music fallback.img 128
    cat >fallback.keys <<KEYS
wait 220
shot media-fallback-splash.bmp
wait 950
shot media-photo-0.bmp
wait 510
shot media-photo-1.bmp
press PLAY
press UP
press PLAY
press PLAY
press PLAY
wait 1020
shot media-default-0.bmp
wait 150
shot media-default-1.bmp
wait 150
shot media-default-2.bmp
quit
KEYS
    SDL_AUDIODRIVER=dummy timeout 12 build/sim/rechord_sim --headless --script fallback.keys fallback.img
    printf 'BSM1' >music/BSI/HOME.BSM
    sh sim/mkimage.sh music invalid-home.img 128
    cat >invalid-home.keys <<KEYS
wait 1350
shot media-fallback-home.bmp
wait 320
shot media-fallback-home-2.bmp
quit
KEYS
    SDL_AUDIODRIVER=dummy timeout 8 build/sim/rechord_sim --headless --script invalid-home.keys invalid-home.img
    cp "$root/build/gothic/media-demo/BSI/"{CHAR,HOME}.BSM music/BSI/
    # Each run gets a clean FAT volume. Keep the same time and animation phase.
    for spec in 56:12 112:24 both:off; do
        art=${spec%:*}
        clock=${spec#*:}
        cp -r music "album-$art"
        for size in 56 112; do
            if [[ $art == both || $art == "$size" ]]; then
                cp "$root/build/gothic/demo-cover$size.rgb" "album-$art/Requiem/cover$size.rgb"
            fi
        done
        printf '2026-12-21 17:42:00\n' >"album-$art/GILB/TIME.TXT"
        printf '\nclock=%s\n' "$clock" >>"album-$art/GILB.TXT"
        sh sim/mkimage.sh "album-$art" cover.img 128
        cat >cover.keys <<KEYS
wait 1400
shot media-clock-$clock.bmp
press PLAY
press UP
press PLAY
press PLAY
press PLAY
wait 2300
shot media-cover-$art-0.bmp
wait 450
shot media-cover-$art-1.bmp
press BACK
wait 500
shot media-recent-$art.bmp
quit
KEYS
        SDL_AUDIODRIVER=dummy timeout 12 build/sim/rechord_sim --headless --script cover.keys cover.img
    done
    cp media-*.bmp "$root/build/gothic/"
    exit 0
fi
if [[ $mode == tabs ]]; then
    bash "$root/bsi/tab-scenario.sh" >keys
    SDL_AUDIODRIVER=dummy timeout 25 build/sim/rechord_sim --headless --script keys disk.img 2>&1 | tee tabs.log
    cp tab-*.bmp tabs.log "$root/build/gothic/"
    printf 'tab_animation=off\n' >>music/GILB.TXT
    sh sim/mkimage.sh music reduced.img 128
    cat >reduced.keys <<KEYS
wait 2600
down MENU
wait 80
up MENU
wait 100
shot tab-reduced-early.bmp
wait 250
shot tab-reduced-end.bmp
quit
KEYS
    SDL_AUDIODRIVER=dummy timeout 10 build/sim/rechord_sim --headless --script reduced.keys reduced.img
    cp tab-reduced-*.bmp "$root/build/gothic/"
    exit 0
fi
cat >keys <<KEYS
wait 220
shot splash.bmp
wait 2400
shot idle.bmp
press PLAY
wait 450
shot home.bmp
press UP
press UP
press PLAY
wait 450
shot playlists.bmp
press PLAY
wait 600
shot playlist_created.bmp
wait 1400
press PLAY
wait 400
shot playlist_empty.bmp
press BACK
hold BACK 650
press DOWN
press DOWN
press DOWN
press PLAY
wait 550
shot settings.bmp
press UP
press PLAY
wait 400
shot display.bmp
press UP
press UP
press UP
press UP
press PLAY
wait 400
shot brightness.bmp
press BACK
press BACK
press DOWN
press PLAY
wait 400
shot playback_settings.bmp
press UP
press UP
press UP
press PLAY
wait 400
shot eq_options.bmp
press BACK
press BACK
hold BACK 650
press DOWN
press DOWN
press DOWN
press DOWN
press PLAY
wait 550
shot library.bmp
press UP
press PLAY
wait 450
shot albums.bmp
press BACK
press DOWN
press PLAY
wait 450
shot tracks.bmp
press PLAY
wait 1800
shot play.bmp
hold BACK 650
wait 400
shot lyrics.bmp
hold BACK 650
wait 400
shot queue.bmp
hold BACK 650
wait 400
shot spectrum.bmp
hold BACK 650
wait 400
press PLAY
wait 500
shot pause.bmp
press POWER
wait 450
press POWER
wait 550
shot recent.bmp
press PLAY
wait 1100
shot resumed.bmp
quit
KEYS
SDL_AUDIODRIVER=dummy timeout 45 build/sim/rechord_sim --headless --script keys disk.img
cp *.bmp "$root/build/gothic/"
)

if [[ $mode == all ]]; then
    for scenario in brand gallery resume tabs media scroll speed; do
        echo "Running $scenario"
        run_scenario "$scenario"
    done
else
    run_scenario "$mode"
fi
