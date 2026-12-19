#!/usr/bin/env bash
set -euo pipefail
root=$PWD
out="$root/build/512m"
mkdir -p "$out"
mode=${1:-sim}
flags=(BOARD=512m REVERSE_LISTS=1 -j8)
case "$mode" in
  sim|smoke)
    make -s sim "${flags[@]}"
    image="$HOME/internal.img"
    if [[ ! -f $image ]]; then
      mkdir -p "$HOME/demo"
      ffmpeg -loglevel error -n -f lavfi -i sine=frequency=440:duration=12 -af volume=0.1         -metadata title="SnowSky Mini" -metadata artist=Test "$HOME/demo/test.flac" || test -s "$HOME/demo/test.flac"
      mkdir -p "$HOME/demo/GILB"
      if [[ ! -e "$HOME/demo/GILB/CJK.BIN" ]]; then
        python3 tools/gilb_pixfont.py modern "$HOME/demo/GILB/CJK.BIN"
      fi
      sh sim/mkimage.sh "$HOME/demo" "$image" 128
    fi
    cd "$out"
    if [[ $mode == smoke ]]; then
      printf 'wait 2500\nshot screen.bmp\nquit\n' > smoke.keys
      timeout 20 "$root/build/sim/rechord_sim" --script smoke.keys "$image"
    else
      exec "$root/build/sim/rechord_sim" "$image"
    fi
    exit 0 ;;
  build|test) ;;
  *) echo "SnowSkyMini.cmd [sim|smoke|test|build]"; exit 2 ;;
esac
# Compile in a fresh Linux directory to avoid stale objects and slow NTFS I/O.
work=$(mktemp -d /tmp/snowsky.XXXXXXXX)
trap '[[ $work == /tmp/snowsky.???????? ]] && rm -rf -- "$work"' EXIT
rsync -rt --exclude=.work Makefile firmware tools sdk "$work/"
cd "$work"
if [[ $mode == test ]]; then
    make host-tests
    make test-tags
    exit 0
fi
stock="$root/stock/4.0.0/ECHO MINI V4.0.0/MINIV400.IMG"
echo "d9eb87ada56a9f0f1e3ce02f4656c8832b7618a28e15ecc2a7d2394ba568199d  $stock" | sha256sum -c -
export GIT_DIR="$root/.git"
# GCC 13.2.1 needs smaller inlining limits to retain the upstream 3 KiB reserve.
make -s -f Makefile -f - cfw-img "${flags[@]}" STOCK_IMG="$stock" <<< 'AP_CFLAGS += -finline-limit=32 -fipa-pta'
PYTHONPATH=tools python3 - <<'PY'
from pathlib import Path
from make_fw1 import rknano_crc32
data = Path('build/MINIV900.IMG').read_bytes()
if len(data) != 5242884 or rknano_crc32(data[:-4]) != int.from_bytes(data[-4:], 'little'):
    raise SystemExit('Invalid 512M image size or CRC')
PY
python3 tools/gilb_pixfont.py ext build/RETRO.BIN
python3 tools/gilb_pixfont.py modern build/CJK.BIN
cp build/MINIV900.IMG build/CJK.BIN build/RETRO.BIN build/cfw/ap_size.txt "$out/"
cd "$out"
sha256sum MINIV900.IMG RETRO.BIN CJK.BIN | tee SHA256SUMS.txt
