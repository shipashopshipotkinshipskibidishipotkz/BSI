/* BSM1 byte 6: 0/1 = half/native gray, 2 = native RGB565 still,
 * 3 = RGB565 animation (160x85 background or 92x92 player),
 * 4 = RGB565 animation at panel resolution (Home and splash only). */
#include <stdint.h>
#include <string.h>

#include "bsi_media.h"
#include "ui.h"
#include "layout.h"
#include "audio/audio.h"
#include "drivers/clock.h"
#include "drivers/display.h"
#include "services/fs.h"
#include "services/ovl.h"
#include "services/config.h"

enum { MEDIA_HEADER = 8, MAX_FRAMES = 120, PANEL_PITCH = PANEL_WIDTH / 4 };

static const char *const paths[] = {
    "/Internal/BSI/SPLASH.BSM", "/Internal/BSI/HOME.BSM", "/Internal/BSI/CHAR.BSM",
};
static uint8_t counts[3], frames[3];
static struct media_info {
    uint8_t shift, rgb;
    uint16_t stride;
    unsigned bytes;
} media[3];
static uint8_t failed;
static uint32_t last;
static int8_t previous = -1;
bsi_style_t g_bsi_style;

/* BST1 + little-endian X, Y, flags. Read only on mount, never on a frame tick. */
OVL_TEXT(viz) static void scan_style(void)
{
    fs_file_t *f = fs_open_read("/Internal/BSI/STYLE.BIN");
    g_bsi_style = (bsi_style_t){ 58, 112, 0 };
    if (f) {
        struct { char magic[4]; bsi_style_t style; } h;
        _Static_assert(sizeof h == 8, "BST1");
        if (fs_file_size(f) == sizeof h && fs_read(f, &h, sizeof h) == sizeof h &&
            !memcmp(h.magic, "BST1", 4) && h.style.flags < BSI_CHARACTER_MASK &&
            h.style.x <= PANEL_WIDTH - BSI_RECENT_SIZE && h.style.y <= PANEL_HEIGHT - BSI_RECENT_SIZE)
            g_bsi_style = h.style;
        fs_close(f);
    }
}

enum { MEDIA_TOP = (PANEL_WIDTH - PANEL_HEIGHT) / 2 };
static int pitch(int slot) { return slot == BSI_CHARACTER ? BSI_CHARACTER_SIZE / 4 : PANEL_PITCH; }
static int height(int slot) { return slot == BSI_CHARACTER ? BSI_CHARACTER_SIZE : PANEL_HEIGHT; }

OVL_TEXT(viz) void bsi_media_read(void)
{
    scan_style();
    failed = 0;
    for (int slot = BSI_SPLASH; slot <= BSI_CHARACTER; slot++) {
        uint8_t h[MEDIA_HEADER];
        fs_file_t *f = fs_open_read(paths[slot]);

        counts[slot] = frames[slot] = 0;
        if (f) {
            long bytes = fs_file_size(f);

            if (fs_read(f, h, sizeof h) == sizeof h && !memcmp(h, "BSM1", 4) &&
                h[4] == slot && h[5] && h[5] <= (slot == BSI_SPLASH ? 28 : MAX_FRAMES) && !h[7] &&
                (!h[6] || (slot == BSI_CHARACTER && h[6] == 1) ||
                 (slot != BSI_HOME && h[6] == 2 && h[5] == 1) || h[6] == 3 ||
                 (h[6] == 4 && slot != BSI_CHARACTER))) {
                struct media_info *m = &media[slot];
                m->shift = !h[6] || (h[6] == 3 && slot != BSI_CHARACTER);
                m->rgb = h[6] >= 2;
                m->stride = (uint16_t)((pitch(slot) * (m->rgb ? 8 : 2)) >> m->shift);
                m->bytes = m->stride * (height(slot) >> m->shift);
                if (bytes == (long)(MEDIA_HEADER + h[5] * m->bytes))
                    counts[slot] = h[5];
            }
            fs_close(f);
        }
    }
}

unsigned bsi_media_count(int slot) { return counts[slot]; }
unsigned bsi_media_frame(int slot)
{
    if ((slot == BSI_HOME && !g_cfg.home_motion) || (slot == BSI_CHARACTER && !g_cfg.char_motion))
        return 0;
    return frames[slot];
}

static void media_band(const display_band_t *b)
{
    uint8_t data[(DISPLAY_BAND_ROWS / 2 + 1) * PANEL_PITCH];
    _Static_assert(sizeof data >= DISPLAY_BAND_ROWS * BSI_CHARACTER_SIZE / 2, "native character band");
    int slot = b->arg & 3u;
    int crop = BSI_PORTRAIT && slot != BSI_CHARACTER ? MEDIA_TOP : 0;
    const struct media_info *m = &media[slot];
    unsigned shift = m->shift;
    int row_bytes = m->stride;
    int first = (b->ya - b->y0) >> shift, rows = ((b->yb - b->y0) >> shift) - first + 1;
    long length = rows * row_bytes, offset = (long)(MEDIA_HEADER + (b->arg >> 2) * m->bytes) + first * row_bytes;
    fs_file_t *f = counts[slot] ? fs_open_read(paths[slot]) : NULL;
    if (f && m->rgb) {
        /* Read the visible pixels once per source row. Expand from right to
         * left in the existing display band, including odd portrait crops. */
        int left = b->cx0 - b->x0 + crop, width = b->cx1 - b->cx0 + 1;
        int phase = left & shift;
        long n = ((width + phase + shift) >> shift) * 2;
        long pos = offset + (left >> shift) * 2;
        /* Full-width native rows are consecutive in both the file and band. */
        int batch = !shift && width == PANEL_WIDTH;
        if (batch)
            n *= rows;
        for (int y = b->ya; y <= b->yb; y++) {
            uint16_t *dst = b->band + (y - b->band_y) * DISPLAY_W + b->cx0;
            if (y != b->ya && ((y - b->y0) & shift)) {
                memcpy(dst, dst - DISPLAY_W, (unsigned)width * 2);
                continue;
            }
            if (fs_seek(f, pos) != pos || fs_read(f, dst, (unsigned long)n) != n) {
                failed |= (uint8_t)(1u << slot);
                counts[slot] = 0;
                break;
            }
            if (batch)
                break;
            if (shift)
                for (int x = width - 1; x >= 0; --x)
                    dst[x] = dst[(x + phase) >> 1];
            pos += row_bytes;
        }
        fs_close(f);
        return;
    }
    int ok = f && fs_seek(f, offset) == offset && fs_read(f, data, (unsigned long)length) == length;

    if (f)
        fs_close(f);
    if (!ok) {
        counts[slot] = 0;
        failed |= (uint8_t)(1u << slot);
        return;
    }
    for (int y = b->ya; y <= b->yb; y++) {
        uint16_t *d = b->band + (y - b->band_y) * DISPLAY_W;
        const uint8_t *s = data + (((y - b->y0) >> shift) - first) * row_bytes;

        for (int x = b->cx0; x <= b->cx1; x++) {
            int i = (x - b->x0 + crop) >> shift;
            unsigned v = (s[i >> 1] >> (i & 1 ? 0 : 4)) & 15u;
            unsigned c = v * 17u;

            d[x] = (uint16_t)((c >> 3) << 11 | (c >> 2) << 5 | c >> 3);
        }
    }
}

int bsi_media_draw(int slot, unsigned frame, int x, int y)
{
    if (frame >= counts[slot])
        return 0;
    if (BSI_PORTRAIT && slot != BSI_CHARACTER)
        y = MEDIA_TOP;
    display_custom(x, y, x + pitch(slot) * 4 - 1, y + height(slot) - 1,
                   media_band, frame << 2 | (unsigned)slot, 0);
    return 1;
}

void bsi_media_tick(int slot, int playing)
{
    uint32_t now = time_ms();
    static const uint16_t intervals[][3] = { { 300, 200, 150 }, { 190, 125, 90 } };
    unsigned count = counts[slot];

    if (failed & (1u << slot)) {
        failed &= (uint8_t)~(1u << slot);
        ui_invalidate_all();
    }
    if (slot != previous || !playing) {
        previous = (int8_t)slot;
        last = now;
    } else if (count > 1 && now - last >= intervals[slot == BSI_CHARACTER][g_cfg.anim_speed] && audio_write_ok()) {
        last = now;
        if (++frames[slot] >= count)
            frames[slot] = 0;
        if (slot == BSI_HOME) {
            int y = BSI_PORTRAIT ? MEDIA_TOP : 0;
            ui_invalidate(0, y, DISPLAY_W - 1, y + PANEL_HEIGHT - 1);
        } else
            for (int i = 0; i < g_lay_n; ++i) {
                const lay_el_t *e = &g_lay[i];
                if (e->kind == LK_COVER && e->w == BSI_CHARACTER_SIZE)
                    ui_invalidate(e->x, e->y, e->x + e->w - 1, e->y + e->w - 1);
            }
    }
}
