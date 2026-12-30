#!/usr/bin/env bash
# The M4A header probe now lives with the queue. Check its ABI, real ARM
# placement and sample traversal independently of SDL's ffmpeg decoder.
set -euo pipefail
elf=$(realpath "$1")
root=$PWD
d=$(mktemp -d /tmp/bsi-m4a.XXXXXXXX)
trap '[[ $d = /tmp/bsi-m4a.???????? ]] && rm -rf -- "$d"' EXIT
cd "$d"
arm-none-eabi-objdump -t "$elf" > symbols
grep -E '\.ovl_qsave[[:space:]]+[[:xdigit:]]+[[:space:]]+(\.hidden[[:space:]]+)?mp4_info([.[:space:]]|$)' symbols
grep -E '\.text[[:space:]]+[[:xdigit:]]+[[:space:]]+(\.hidden[[:space:]]+)?mp4_next([.[:space:]]|$)' symbols
for codec in aac alac; do
    ffmpeg -loglevel error -f lavfi -i anullsrc=r=44100:cl=stereo -t 3 -c:a "$codec" "$codec.m4a"
done
cat > probe.c <<'C'
#include <stdio.h>
#include <assert.h>
#include "services/queue.h"
static uint32_t read_at(void *f, uint32_t off, void *b, uint32_t n) {
    return fseek(f, off, SEEK_SET) ? 0 : fread(b, 1, n, f);
}
static const queue_api_t api = { .mp4 = mp4_info };
static void run(const char *file, int codec) {
    FILE *f = fopen(file, "rb");
    assert(f && !fseek(f, 0, SEEK_END));
    uint32_t size = ftell(f), off, len, bytes = 0, middle = 0, prior = 0;
    mp4_info_t info;
    mp4_cur_t c;
    assert(api.mp4(read_at, f, 8, &info) < 0);
    assert(!api.mp4(read_at, f, size, &info));
    assert(info.codec == codec && info.rate == 44100 && info.channels == 2 && info.nsamples > 1);
    mp4_cursor(&c);
    for (unsigned i = 0; i < info.nsamples; ++i) {
        assert(mp4_next(read_at, f, &info, &c, &off, &len) == 1);
        assert(len && off < size && len <= size - off);
        if (i == info.nsamples/2) { middle = off; prior = bytes; }
        bytes += len;
    }
    assert(!mp4_next(read_at, f, &info, &c, &off, &len));
    assert(bytes == info.data_bytes);
    assert(!mp4_seek(read_at, f, &info, &c, info.nsamples/2, &bytes));
    assert(bytes == prior && mp4_next(read_at, f, &info, &c, &off, &len) == 1 && off == middle);
    printf("%s: %u samples, header, truncation, traversal and seek OK\n", file, info.nsamples);
    fclose(f);
}
int main(void) {
    run("aac.m4a", MP4_AAC);
    run("alac.m4a", MP4_ALAC);
}
C
cc -std=c11 -O2 -Wall -Werror -DRECHORD_AP_BUILD -I"$root/firmware" probe.c "$root/firmware/audio/mp4.c" -o probe
./probe
