/* Shared renderer. Layout and Stage occupy the same firmware overlay
 * window, so each uses its own callback and the same resident parameters. */
#ifndef BSI_COVER_RENDER_H
#define BSI_COVER_RENDER_H
#include "ui/cover_scale.h"
#include "ui/np_extra.h"
#include "drivers/display.h"

typedef struct { int16_t x, y, s; uint8_t tint, hi; uint16_t pal[32]; } cover_draw_t;
extern cover_draw_t g_cover_draw;   /* the cover being drawn */

/* Read each 112px row once per band, keeping only the two neighbours. On
 * failure use the 56px thumbnail for the rest of the band, or grey without it. */
static inline void scaled_cover_band(const display_band_t *b)
{
    uint16_t rows[2][112], xmap[PANEL_WIDTH];
    fs_file_t *f = g_cover_draw.hi ? fs_open_ref(&g_np_cover_hi) : NULL;
    int at = -1, mapped = 0;

    for (int y = b->ya; y <= b->yb; y++) {
        const uint16_t *top, *bottom;
        uint16_t *dst = b->band + (y - b->band_y) * DISPLAY_W;
        int qy, w;

        if (f) {
            qy = cover_coord(y - g_cover_draw.y, 112, g_cover_draw.s);
            int first = qy >> 5, last = (qy + 31) >> 5;
            for (int sy = first; sy <= last; sy++) {
                if (sy <= at)
                    continue;
                /* The 112px plane ends both a standalone cover and a BSA2 record. */
                long offset = (long)g_np_cover_hi.size - 112 * 224 + sy * 224;
                if (((at < 0 || sy != at + 1) && fs_seek(f, offset) != offset) ||
                    fs_read(f, rows[sy & 1], 224) != 224) {
                    fs_close(f);
                    f = NULL;
                    break;
                }
                at = sy;
            }
            top = rows[first & 1];
            bottom = rows[last & 1];
        }
        if (!f) {
            qy = cover_coord(y - g_cover_draw.y, 56, g_cover_draw.s);
            top = g_np_cover + (qy >> 5) * 56;
            bottom = g_np_cover + ((qy + 31) >> 5) * 56;
        }
        w = f ? 112 : 56;
        if (w != g_cover_draw.s && w != mapped) {
            for (int x = b->cx0; x <= b->cx1; x++)
                xmap[x] = (uint16_t)cover_coord(x - g_cover_draw.x, w, g_cover_draw.s);
            mapped = w;
        }
        for (int x = b->cx0; x <= b->cx1; x++) {
            uint16_t p = !f && !(g_np.cover & 1) ? 0x2104 : w == g_cover_draw.s ? top[x - g_cover_draw.x] :
                         cover_bilinear(top, bottom, xmap[x], qy);

            if (g_cover_draw.tint) {
                unsigned l = ((p >> 11) * 8u * 77u + ((p >> 5) & 63u) * 4u * 150u + (p & 31u) * 8u * 29u) >> 8;

                p = g_cover_draw.pal[l >> 3];
            }
            dst[x] = p;
        }
    }
    if (f)
        fs_close(f);
}

#endif
