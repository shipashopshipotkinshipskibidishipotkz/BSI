#!/bin/sh
# Build and run the ReChord display/font host tests with plain `cc`.
#
# Usage: ./run_tests.sh
# Env:   CC=...                compiler (default: cc)
#        RECHORD_TEST_OUT=dir  where to put binaries + PPM artifact
#                              (default: fresh mktemp -d)
set -e

cd "$(dirname "$0")"
CC="${CC:-cc}"
CFLAGS="-std=c99 -Wall -Werror -I../.."
OUT="${RECHORD_TEST_OUT:-$(mktemp -d)}"
mkdir -p "$OUT"

$CC $CFLAGS -I.. -o "$OUT/test_display" \
    test_display.c ../display.c ../text_stub.c ../panel_init_rknanoc.c ../font.c ../font8x8.c \
    ../panel_io_sim.c
$CC $CFLAGS -DBSI_ROTATE=1 -I.. -o "$OUT/test_portrait" \
    test_portrait.c ../display.c ../text_stub.c ../panel_init_rknanoc.c ../font.c ../font8x8.c \
    ../panel_io_sim.c
$CC $CFLAGS -O2 -ffunction-sections -fdata-sections -Wl,--gc-sections -DBSI_ROTATE=1 \
    -I.. -I../../theme -I../../ui -o "$OUT/test_render_budget" test_render_budget.c \
    ../../ui/ui.c ../../ui/gothic_tabs.c ../../ui/spectrum.c ../display.c ../text_stub.c \
    ../panel_init_rknanoc.c ../font.c ../font8x8.c ../panel_io_sim.c
$CC $CFLAGS -I.. -o "$OUT/test_display_list" \
    test_display_list.c ../display.c ../text_stub.c ../panel_init_rknanoc.c ../font.c ../font8x8.c \
    ../panel_io_sim.c
$CC $CFLAGS -I.. -o "$OUT/test_panel_init" \
    test_panel_init.c ../display.c ../text_stub.c ../panel_init_rknanoc.c ../font.c \
    ../font8x8.c ../panel_io_sim.c
$CC $CFLAGS -I.. -o "$OUT/test_font_ppm" \
    test_font_ppm.c ../display.c ../text.c ../fonts/fonts_s8.c ../icons.c ../fonts/icons_data.c ../panel_init_rknanoc.c ../font.c ../font8x8.c \
    ../panel_io_sim.c

$CC $CFLAGS -O2 -I.. -o "$OUT/test_text" \
    test_text.c ../text.c ../icons.c ../fonts/icons_data.c ../fonts/fonts_blob.c ../fonts/fonts_s8.c

"$OUT/test_display"
"$OUT/test_portrait"
"$OUT/test_render_budget"
"$OUT/test_display_list"
"$OUT/test_panel_init"
"$OUT/test_font_ppm" "$OUT/font_render.ppm"
"$OUT/test_text" golden ../fonts/deva_hb.txt "$OUT"

# emmc_layout() on a fake 7456 MiB eMMC, for each board (EMMC_DUMP=<rockusb read> adds a real unit)
for b in 1 2; do
    $CC $CFLAGS -DBOARD=$b -I.. -I../.. -o "$OUT/test_emmc_layout_$b" test_emmc_layout.c
    "$OUT/test_emmc_layout_$b"
done

echo "all host tests passed (PPM artifacts: $OUT/font_render.ppm, $OUT/<case>.ppm)"
