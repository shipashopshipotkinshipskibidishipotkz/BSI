/*
 * cjk_font.c -- glyphs the built-in fonts lack, read one at a time from GILB/CJK.BIN.
 *
 * Japanese, Chinese and Korean (and Greek, Cyrillic) titles: tens of thousands of glyphs, far more
 * than core A's RAM holds, so they stay in a file on the internal storage and drivers/text.c asks
 * for the ones a screen shows (text_ext_set: it keeps them in a cache, so a screen reads each once).
 * tools/gilb_cjkfont.py makes the file from Fusion Pixel 12 px (SIL OFL 1.1), Japanese style.
 *
 * Retro's text (PX) has its own: GILB/RETRO.BIN, Cyrillic in GILB's pixel style (tools/gilb_pixfont.py
 * ext), asked for by PX only (text.c: px = 1); the built-in PX has no room for them.
 *
 * Both files (little-endian):
 *   0   "GCJK1\0\0\0"
 *   8   u32 ranges (at most CJK_RANGES / RETRO_RANGES), u32 record size (CJK.BIN 32: 12 rows; RETRO.BIN 40:
 *       16 rows)
 *   16  per range: u32 first, u32 last (code points), u32 offset of first's record
 *   ..  per code point of each range, a record: text_xglyph_t as it is, cut to the record size (adv 0: none)
 * No file: every such code point draws as the font's box (PX: the line in the regular font), as before.
 * Looked for again after a while (CJK_RETRY_MS): copied on over USB, it is found without a restart.
 */
#include <stdint.h>
#include <string.h>

#include "fs.h"
#include "drivers/clock.h"
#include "drivers/text.h"
#include "services/cjk_font.h"

#define CJK_RANGES   24
#define RETRO_RANGES 4
#define CJK_RETRY_MS 10000u

typedef struct { uint32_t first, last, off; } rng_t;

static struct src {
    const char *path;
    rng_t *rng;
    uint8_t max, nr, rec;
    int8_t state;                        /* 0: not read yet, 1: ready, -1: missing or bad */
    uint32_t since;                      /* (-1: when) */
    long size;                           /* the file's size when its ranges were read */
} s_src[] = {
    { "/Internal/GILB/CJK.BIN", (rng_t[CJK_RANGES]){ { 0 } }, CJK_RANGES },
    { "/Internal/GILB/RETRO.BIN", (rng_t[RETRO_RANGES]){ { 0 } }, RETRO_RANGES },
    { "/Internal/GILB/GOTHIC.BIN", (rng_t[4]){ { 0 } }, 4 },
};

static int load(struct src *s, fs_file_t *f)
{
    uint8_t h[16];
    uint32_t n;

    if (fs_read(f, h, sizeof h) != (long)sizeof h || memcmp(h, "GCJK1\0\0\0", 8))
        return -1;
    memcpy(&n, h + 8, 4);
    if (n == 0 || n > s->max || (h[12] != 32u && h[12] != sizeof(text_xglyph_t)) || h[13] || h[14] || h[15])
        return -1;
    if (fs_read(f, s->rng, 12u * n) != (long)(12u * n))
        return -1;
    s->nr = (uint8_t)n;
    s->rec = h[12];
    s->size = fs_file_size(f);
    return 0;
}

static int range_for(const struct src *s, uint32_t c)
{
    for (unsigned i = 0; i < s->nr; i++)
        if (c >= s->rng[i].first && c <= s->rng[i].last)
            return (int)i;
    return -1;
}

static int get(uint32_t c, int style, text_xglyph_t *out)
{
    struct src *s = &s_src[style];
    fs_file_t *f;
    long at = -1;
    int ok = -1, index = range_for(s, c);

    if (s->state < 0 && time_ms() - s->since < CJK_RETRY_MS)
        return -1;
    if (s->state > 0 && index < 0)
        return -1;
    f = fs_open_read(s->path);
    if (!f) {
        s->state = -1;
        s->since = time_ms();
        return -1;
    }
    if (s->state <= 0 || fs_file_size(f) != s->size) {   /* first time, or a new file */
        s->state = 1;
        if (load(s, f)) {
            s->state = -1;
            s->since = time_ms();
            fs_close(f);
            return -1;
        }
        index = range_for(s, c);
    }
    if (index >= 0) {
        const rng_t *r = &s->rng[index];
        uint32_t tail = (c - r->first + 1u) * s->rec;

        if (s->size >= (long)tail && r->off <= (uint32_t)s->size - tail)
            at = (long)(r->off + tail - s->rec);
    }
    memset(out, 0, sizeof *out);
    if (at >= 0 && fs_seek(f, at) == at) {
        if (fs_read(f, out, s->rec) == (long)s->rec && out->adv)
            ok = 0;
    }
    fs_close(f);
    return ok;
}

void cjk_font_init(void *cache, uint32_t len)
{
    text_ext_set(get, cache, len);
}
