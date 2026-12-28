#!/usr/bin/env bash
# No device, filesystem image or external files required.
set -euo pipefail
dir=$(mktemp -d /tmp/bsi-qsave.XXXXXXXX)
trap '[[ $dir == /tmp/bsi-qsave.???????? ]] && rm -rf -- "$dir"' EXIT
cc -std=c11 -O2 -Wall -ffunction-sections -fdata-sections -Wl,--gc-sections \
    -DBOARD=2 -Ifirmware -Ifirmware/services -Ifirmware/player \
    bsi/test-queue-save.c firmware/services/fw_update.c -o "$dir/test"
"$dir/test"
