#!/usr/bin/env bash
set -euo pipefail
dir=$(mktemp -d /tmp/gothic-target.XXXXXXXX)
trap '[[ $dir == /tmp/gothic-target.???????? ]] && rm -rf -- "$dir"' EXIT
root=$PWD
log="$PWD/build/gothic/target.log"
mkdir -p "$(dirname "$log")"
rsync -rt --exclude=.work Makefile firmware tools sdk "$dir/"
cd "$dir"
if ! make -s cfw-ap BOARD=512m REVERSE_LISTS=1 -j8 >"$log" 2>&1
then
    tail -12 "$log"
    exit 1
fi
cp build/cfw/ap_size.txt "$(dirname "$log")/ap_size.txt"
head -6 build/cfw/ap_size.txt
python3 "$root/bsi/check-usb.py" build/cfw/rechord_ap.elf
