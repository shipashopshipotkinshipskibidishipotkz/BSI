#!/usr/bin/env bash
# No USB or block device access. Only the current updater and synthetic storage.
set -euo pipefail
root=$PWD
out=$root/build/recovery-tests
mkdir -p "$out"
dir=$(mktemp -d /tmp/bsi-recovery.XXXXXXXX)
trap '[[ $dir == /tmp/bsi-recovery.???????? ]] && rm -rf -- "$dir"' EXIT
cc -std=c11 -O2 -Wall -Werror -DBOARD=2 -Ifirmware bsi/test-recovery.c \
    firmware/services/{fw_update,scratch}.c -o "$dir/test"
old=$(realpath "${1:-stock/3.7.0/512M/MINIV370.IMG}")
cd "$dir"
cp "$root/stock/4.0.0/ECHO MINI V4.0.0/MINIV400.IMG" .
hash=d9eb87ada56a9f0f1e3ce02f4656c8832b7618a28e15ecc2a7d2394ba568199d
echo "$hash  MINIV400.IMG" | sha256sum -c -
truncate -s 96M before.fat
mkfs.fat -F32 -s 1 before.fat >/dev/null
printf 'BSI settings and music marker\n' >USER.TXT
mcopy -i before.fat USER.TXT ::/
if [[ ${2:-} == fragmented ]]; then
    # Leave less contiguous free space than the update needs.
    truncate -s 24M GAP.BIN
    truncate -s 48M KEEP.BIN
    mcopy -i before.fat GAP.BIN KEEP.BIN ::/
    mdel -i before.fat ::/GAP.BIN
fi
mcopy -i before.fat MINIV400.IMG ::/
[[ -f $old ]]
echo "Initial slots: $(basename "$old")" | tee "$out/recovery.log"
./test MINIV400.IMG "$old" before.fat | tee -a "$out/recovery.log"
grep -q "MINIV400.IMG SHA256 $hash" "$out/recovery.log"
if [[ -f KEEP.BIN ]]; then
    grep -Eq 'extents=([2-9]|[1-9][0-9]+)$' "$out/recovery.log"
    mtype -i after.fat ::/KEEP.BIN | cmp KEEP.BIN -
fi
fsck.fat -n after.fat | tee -a "$out/recovery.log"
mtype -i after.fat ::/USER.TXT | cmp USER.TXT -
echo 'User marker unchanged' | tee -a "$out/recovery.log"
