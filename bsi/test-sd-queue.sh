#!/usr/bin/env bash
# From the project root on Linux/WSL. Only a disposable FAT image is opened.
set -euo pipefail
dir=$(mktemp -d /tmp/bsi-queue.XXXXXXXX)
trap '[[ $dir == /tmp/bsi-queue.???????? ]] && rm -rf -- "$dir"' EXIT
s=firmware/services
cc -std=c11 -O2 -Wall -ffunction-sections -fdata-sections -Wl,--gc-sections \
    -Ifirmware -I"$s" -Ifirmware/player bsi/test-sd-queue.c \
    "$s"/{queue,sdcard,fs_target,fs_write_host,fs_write_ext}.c -o "$dir/test"
cd "$dir"
truncate -s 96M card.img
mkfs.fat -F32 -s 1 -i 13572468 card.img >/dev/null
python3 -c 'from pathlib import Path; Path("TRACK.BIN").write_bytes(bytes(i%251 for i in range(16384)))'
mcopy -i card.img TRACK.BIN ::/
./test
fsck.fat -n card.img
mtype -i card.img ::/TRACK.BIN | cmp TRACK.BIN -
