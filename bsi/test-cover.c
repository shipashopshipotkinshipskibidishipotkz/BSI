/* Host harness for the firmware's actual filesystem-facing cover loader. */
#include <assert.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include "ui/np_extra.h"
#include "services/cover.h"
#include "services/lib.h"
#include "services/config.h"
#include "services/scratch.h"

config_t g_cfg = { .embedded_art = 1 };
uint16_t g_np_cover[56 * 56];
fs_ref_t g_np_cover_hi;
uint32_t g_scratch[SCRATCH_WORDS];
lib_status_t g_lib;
uint8_t lib_sd_wrote;
static uint8_t cache[6400];
static char cache_name[48];
static unsigned cache_size, writes, limit;
static fs_file_t *const sd = (fs_file_t *)cache;
void cover_save(void);
fs_file_t *fs_open_read(const char *p)
{
    assert(g_lib.mounted[1] && !strncmp(p,"/SD/GILB/ART1/",14));
    return !strcmp(p,cache_name) ? sd : NULL;
}
fs_file_t *fs_open_write(const char *p)
{
    assert(g_lib.writable[1] && !g_lib.busy);
    snprintf(cache_name,sizeof cache_name,"%s",p);
    writes++;
    return sd;
}
int fs_exists(const char *p) { return !strcmp(p,cache_name); }
long fs_file_size(fs_file_t *f) { assert(f == sd); return cache_size; }
long fs_write(fs_file_t *f, const void *b, unsigned long n)
{
    assert(f == sd && n <= sizeof cache);
    if (limit && limit < n) n = limit;
    memcpy(cache,b,n);
    return cache_size = n;
}
int fs_mkdir(const char *p) { assert(g_lib.writable[1]); return 0; }
static unsigned tick = 0xfffffff0u, calls, opened, opens, advance = 11;
uint64_t time_us(void) { return (tick += advance); }
static FILE *file;
static unsigned scans, probes, marks;
int fs_mark(fs_file_t *f) { assert(f != sd); marks++; return 0; }
fs_file_t *fs_open_ref(const fs_ref_t *r) { assert(!opened); opened++; opens++; return (fs_file_t *)file; }
int fs_close(fs_file_t *f) { if (f == sd) return 0; assert(opened == 1); opened--; return 0; }
long fs_seek(fs_file_t *f, long off) { return fseek(file, off, SEEK_SET) ? -1 : off; }
long fs_read(fs_file_t *f, void *b, unsigned long n)
{
    if (f == sd) {
        unsigned offset = n == 28 ? 0 : 28;
        assert(offset <= cache_size);
        if (n > cache_size - offset) n = cache_size - offset;
        memcpy(b, cache + offset, n);
        return (long)n;
    }
    if (n == 1) probes++;
    return (long)fread(b, 1, n, file);
}
int fs_scan_ref(const fs_ref_t *d, fs_scan_cb cb, void *u) { scans++; return 0; }
int fs_scan(const char *p, fs_scan_cb cb, void *u) { abort(); }
int cover_load(const fs_ref_t *t);
int cover_grid(grid_art_t *target);

/* Cache hits complete immediately except for explicit probes on the way
 * to a trailing tag. Never silently accept a full decode on a warm cache. */
static void cached(fs_ref_t *track, grid_art_t *target)
{
    unsigned before;
    int ok;
    do {
        before = probes;
        ok = target ? cover_grid(target) : cover_load(track);
        assert(ok == 1 || (ok == -1 && probes == before + 1));
    } while (ok < 0);
    assert(!g_art_save && !opened);
}

static void cache_test(fs_ref_t track, grid_art_t *target)
{
    uint16_t expected[56*56];
    uint8_t pixels[GRID_SIDE*GRID_SIDE];
    memcpy(expected, g_np_cover, sizeof expected);
    memcpy(pixels, target->pixels, sizeof pixels);
    cache_name[0] = 0;
    writes = 0;
    g_lib.mounted[1] = g_lib.writable[1] = 1;
    target->state = GRID_READY;
    assert(cover_grid(target) == -1);
    while (cover_grid(target) < 0) {}
    assert(g_art_save);
    cover_save();
    assert(writes == 1 && cache_size == 812);
    memset(target->pixels, 0, sizeof pixels);
    cached(&track, target);
    assert(!memcmp(pixels,target->pixels,sizeof pixels));
    assert(!g_art_save && cover_load(&track) == -1);
    while (cover_load(&track) < 0) {}
    cover_save();
    assert(writes == 2 && cache_size == 6300);
    track.clus++;
    memset(g_np_cover, 0, sizeof expected);
    cached(&track, NULL);
    assert(!memcmp(expected,g_np_cover,sizeof expected));
    memset(target->pixels, 0, sizeof pixels);
    cached(&track, target);
    assert(!memcmp(pixels,target->pixels,sizeof pixels));
    assert(!g_art_save);
    cache[500] ^= 1;
    g_lib.writable[1] = 0;
    assert(cover_load(&track) == -1);
    while (cover_load(&track) < 0) {}
    assert(!g_art_save && !memcmp(expected,g_np_cover,sizeof expected));
    g_lib.writable[1] = 1;
    while (cover_load(&track) < 0) {}
    g_lib.changed++; /* card replaced before the deferred write */
    cover_save();
    assert(writes == 2);
    while (cover_load(&track) < 0) {}
    limit = 128;
    cover_save();
    limit = 0;
    assert(writes == 3 && cover_load(&track) == -1);
    while (cover_load(&track) < 0) {}
    cover_save();
    cached(&track, NULL);
    assert(writes == 4);
    cache[0] ^= 1;    /* unrelated file occupying the slot */
    while (cover_load(&track) < 0) {}
    cover_save();
    assert(writes == 4 && !opened);
    /* Cold SD art waits three seconds from open, even across timer wrap.
     * Replacing the track during the wait cancels the outstanding write. */
    cache_name[0] = 0;
    track.vol = 1;
    tick = 0xfff00000u;
    while (cover_load(&track) < 0) {}
    assert(g_art_save == ART_SAVE_SD);
    tick = g_art_opened_us + 2999999u;
    unsigned prev = advance;
    advance = 0;
    assert(!cover_save_ready());
    cover_save();
    assert(writes == 4 && g_art_save == ART_SAVE_SD);
    tick++;
    assert(cover_save_ready());
    cover_save();
    assert(writes == 5 && !g_art_save && !opened);
    advance = prev;
    cache_name[0] = 0;
    while (cover_load(&track) < 0) {}
    assert(g_art_save == ART_SAVE_SD);
    track.clus++;
    assert(cover_load(&track) == -1 && !g_art_save);
    while (cover_load(&track) < 0) {}
    g_lib.changed++;
    tick += 3000000u;
    cover_save();
    assert(!g_art_save && writes == 5 && !opened);
    g_lib.mounted[1] = g_lib.writable[1] = 0;
}

int main(int argc, char **argv)
{
    for (int i = 1; i < argc; i++) {
        file = fopen(argv[i], "rb");
        assert(file);
        fseek(file, 0, SEEK_END);
        fs_ref_t t = { .size = (uint32_t)ftell(file) };
        /* Verify desktop-generated files with the unmodified device lookup path. */
        const char *entry = getenv("BSI_STUDIO_ENTRY");
        if (entry) {
            FILE *bin = fopen(entry, "rb");
            assert(bin);
            cache_size = fread(cache, 1, sizeof cache, bin);
            fclose(bin);
            assert(cache_size == 6300);
            snprintf(cache_name, sizeof cache_name, "/SD/%s", entry);
            g_lib.mounted[1] = 1;
            cached(&t, NULL);
            assert(!memcmp(g_np_cover, cache + 28, sizeof g_np_cover));
            fclose(file);
            continue;
        }
        scans = probes = marks = 0;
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
            unsigned before = probes;
            ok = cover_load(&t);
            assert(probes - before <= 1);
            assert(++calls <= 400 && opened == (ok < 0));
        } while (ok < 0);
        for (unsigned k = 28672 / 4; k < SCRATCH_WORDS; k++)
            assert(g_scratch[k] == 0x42424242u);
        assert(!g_np_cover_hi.size && scans == (unsigned)!ok);
        if (strstr(argv[i], "bad-")) {
            assert(!ok);
            if (strstr(argv[i], "no-tag"))
                assert(!probes);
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
            if (strstr(argv[i], "song.") || strstr(argv[i], "png-RGB-1"))
                cache_test(t, &tile);
            if (strstr(argv[i], "far-song."))
                assert(probes && marks);
            assert(fwrite(g_np_cover, sizeof g_np_cover, 1, stdout) == 1);
        }
        fclose(file);
    }
    return 0;
}
