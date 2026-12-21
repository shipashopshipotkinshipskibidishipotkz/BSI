/* Host harness for the firmware's actual filesystem-facing cover loader. */
#include <assert.h>
#include <stdio.h>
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
static unsigned tick = 0xfffffff0u, calls, opened, opens, advance = 11;
uint64_t time_us(void) { return (tick += advance); }
static FILE *file;
static unsigned scans;
fs_file_t *fs_open_ref(const fs_ref_t *r) { assert(!opened); opened++; opens++; return (fs_file_t *)file; }
int fs_close(fs_file_t *f) { assert(opened == 1); opened--; return 0; }
long fs_seek(fs_file_t *f, long off) { return fseek(file, off, SEEK_SET) ? -1 : off; }
long fs_read(fs_file_t *f, void *b, unsigned long n) { return (long)fread(b, 1, n, file); }
int fs_scan_ref(const fs_ref_t *d, fs_scan_cb cb, void *u) { scans++; return 0; }
int cover_load(const fs_ref_t *t);
int cover_grid(grid_art_t *target);

int main(int argc, char **argv)
{
    for (int i = 1; i < argc; i++) {
        file = fopen(argv[i], "rb");
        assert(file);
        fseek(file, 0, SEEK_END);
        fs_ref_t t = { .size = (uint32_t)ftell(file) };
        scans = 0;
        g_np_cover_hi.size = 25088;
        memset(g_scratch, 0x42, sizeof g_scratch);
        if (strstr(argv[i], "png-")) {
            g_lib.busy = 1;
            assert(cover_load(&t) == -1);
            g_lib.busy = 0;
            for (unsigned k = 0; k < SCRATCH_WORDS; k++)
                assert(g_scratch[k] == 0x42424242u);
        }
        /* Cancel in flight, then reuse the same slot for another track.
         * Also simulate indexing and the USB session taking scratch. */
        if (strstr(argv[i], "song.mp3") || strstr(argv[i], "png-RGB-1")) {
            opens = 0;
            g_cfg.embedded_art = 0;
            assert(!cover_load(&t) && !opens && scans == 1);
            g_cfg.embedded_art = 1;
            assert(cover_load(&t) == -1 && opened);
            t.clus++;
            assert(cover_load(&t) == -1 && opens == 2);
            grid_art_t other = { .track = t };
            assert(cover_grid(&other) == -1 && opens == 3);
            g_lib.busy = 1;
            assert(cover_grid(&other) == -1 && !opened);
            g_lib.busy = 0;
            assert(cover_load(&t) == -1 && opened);
            advance = 2000;  /* every time check exhausts the step */
            for (unsigned j = 2; j < 400; j++)
                assert(cover_load(&t) == -1 && opened);
            assert(!cover_load(&t) && !opened);
            advance = 11;
            if (strstr(argv[i], "png-")) {
                assert(cover_load(&t) == -1 && opened);
                g_scratch[SCRATCH_WORDS - 1]++;
                assert(!cover_load(&t) && !opened);
                g_scratch[SCRATCH_WORDS - 1]--;
            }
            scans = 0;
        }
        int ok;
        calls = 0;
        do {
            ok = cover_load(&t);
            assert(++calls <= 400 && opened == (ok < 0));
        } while (ok < 0);
        for (unsigned k = 28672 / 4; k < SCRATCH_WORDS; k++)
            assert(g_scratch[k] == 0x42424242u);
        assert(!g_np_cover_hi.size && scans == (unsigned)!ok);
        if (strstr(argv[i], "bad-")) {
            assert(!ok);
        } else if (!strstr(argv[i], "mut-")) {
            if (!ok) {
                fprintf(stderr, "missing artwork in %s\n", argv[i]);
                return 1;
            }
            grid_art_t tile = { .track = t };
            assert(calls > 1);
            calls = 0;
            do {
                ok = cover_grid(&tile);
                assert(++calls <= 400 && opened == (ok < 0));
            } while (ok < 0);
            assert(ok);
            for (unsigned y = 0; y < GRID_SIDE; y++)
                for (unsigned x = 0; x < GRID_SIDE; x++) {
                    unsigned c = g_np_cover[2 * y * 56 + 2 * x];
                    assert(tile.pixels[y * GRID_SIDE + x] == ((c >> 8 & 224) | (c >> 6 & 28) | (c >> 3 & 3)));
                }
            assert(fwrite(g_np_cover, sizeof g_np_cover, 1, stdout) == 1);
        }
        fclose(file);
    }
    return 0;
}
