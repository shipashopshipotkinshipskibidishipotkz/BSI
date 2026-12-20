#!/usr/bin/env bash
# Build only. No device discovery or flashing.
set -euo pipefail
root=$PWD
src=build/recovery-tests/rk-src
rev=304f073752fd25c854e1bcf05d8e7f925b1f4e14
out=$root/build/recovery-512m/linux-x86_64
mkdir -p "$out"
[[ $(uname -m) == x86_64 ]]
if [[ ! -d $src ]]; then
    git clone https://github.com/rockchip-linux/rkdeveloptool.git "$src"
fi
tmp=$(mktemp -d /tmp/bsi-rk.XXXXXXXX)
trap '[[ $tmp == /tmp/bsi-rk.???????? ]] && rm -rf -- "$tmp"' EXIT
git -C "$src" archive "$rev" | tar -xf - -C "$tmp"
cd "$tmp"
bash "$root/tools/patch-rkdeveloptool-echo-mini.sh"
if [[ ! -f /usr/include/libusb-1.0/libusb.h ]]; then
    apt-get download libusb-1.0-0-dev
    dpkg-deb -x libusb-1.0-0-dev*.deb .
fi
printf '#define PACKAGE_VERSION "1.32 Echo Mini"\n' >config.h
g++ -O2 -fno-strict-aliasing -D_FILE_OFFSET_BITS=64 -D_LARGE_FILE \
    -I/usr/include/libusb-1.0 -Iusr/include/libusb-1.0 *.cpp -l:libusb-1.0.so.0 -o rkdeveloptool
./rkdeveloptool --version
cp rkdeveloptool license.txt "$out/"
cd "$out"
sha256sum rkdeveloptool >SHA256SUMS
