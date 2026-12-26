/* Isolate synchronous CPU work. No card or display latency in this benchmark. */
#define _POSIX_C_SOURCE 200809L
#include <time.h>
#include <assert.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "ui/np_extra.h"
#include "services/lib.h"
#include "services/config.h"
#include "services/scratch.h"

config_t g_cfg = { .embedded_art = 1 };
uint16_t g_np_cover[56 * 56];
fs_ref_t g_np_cover_hi;
uint32_t g_scratch[SCRATCH_WORDS];
lib_status_t g_lib;
uint8_t lib_sd_wrote;
fs_file_t *fs_open_read(const char *p) { abort(); }
fs_file_t *fs_open_write(const char *p) { abort(); }
int fs_exists(const char *p) { abort(); }
long fs_file_size(fs_file_t *f) { abort(); }
long fs_write(fs_file_t *f, const void *b, unsigned long n) { abort(); }
int fs_mkdir(const char *p) { abort(); }
void audio_poll(void) {}
void watchdog_feed(void) {}
static unsigned char data[3 << 20];
static unsigned pos, bytes, reads, length;
uint64_t time_us(void)
{
    struct timespec t;
    clock_gettime(CLOCK_PROCESS_CPUTIME_ID, &t);
    return (uint64_t)t.tv_sec * 1000000 + t.tv_nsec / 1000;
}
fs_file_t *fs_open_ref(const fs_ref_t *r) { return (fs_file_t *)data; }
int fs_close(fs_file_t *f) { return 0; }
int fs_mark(fs_file_t *f) { return 0; }
long fs_seek(fs_file_t *f, long off) { assert(off >= 0 && off <= length); return pos = off; }
long fs_read(fs_file_t *f, void *b, unsigned long n)
{
    assert(n <= length - pos);
    memcpy(b, data + pos, n);
    pos += n;
    bytes += n;
    reads++;
    return n;
}
int fs_scan_ref(const fs_ref_t *d, fs_scan_cb cb, void *u) { return 0; }
int fs_scan(const char *p, fs_scan_cb cb, void *u) { abort(); }
int cover_load(const fs_ref_t *t);
int main(int argc, char **argv)
{
    FILE *f = fopen(argv[1], "rb");
    assert(f);
    length = fread(data, 1, sizeof data, f);
    assert(feof(f));
    fclose(f);
    fs_ref_t t = { .size = length };
    unsigned calls = 0, worst = 0, total = 0;
    int result;
    unsigned max_reads = 0;
    do {
        unsigned before = reads;
        uint64_t start = time_us();
        result = cover_load(&t);
        unsigned dt = time_us() - start;
        if (reads - before > max_reads) max_reads = reads - before;
        if (dt > worst) worst = dt;
        total += dt;
        assert(++calls < 10000);
    } while (result < 0);
    printf("%-15s result=%d calls=%u worst=%u us total=%u us bytes=%u reads=%u peak_reads=%u\n",
           strrchr(argv[1], '/') + 1, result, calls, worst, total, bytes, reads, max_reads);
    assert(result == !strstr(argv[1], "none-"));
    if (!getenv("BSI_BASELINE")) {
        assert(max_reads <= 6);
        if (length > 100000) assert(calls > 1);
    }
    return 0;
}
