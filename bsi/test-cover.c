/* Host harness for the firmware's actual filesystem-facing cover loader. */
#include <assert.h>
#include <stdio.h>
#include <string.h>
#include "ui/np_extra.h"
#include "services/lib.h"
#include "services/scratch.h"

uint16_t g_np_cover[56 * 56];
fs_ref_t g_np_cover_hi;
uint32_t g_scratch[SCRATCH_WORDS];
lib_status_t g_lib;
void audio_poll(void) {}
void watchdog_feed(void) {}
static FILE *file;
static unsigned scans;
fs_file_t *fs_open_ref(const fs_ref_t *r) { return (fs_file_t *)file; }
int fs_close(fs_file_t *f) { return 0; }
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
        int ok = cover_load(&t);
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
            assert(cover_grid(&tile));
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
