/* Full-screen artwork and key lock, rendered in display bands. */
#include <stdint.h>
#include <stdio.h>
#include "drivers/clock.h"
#include "services/power.h"
#include "services/wallclock.h"
#include "ui/cover_render.h"
#include "ui/frame.h"
#include "ui/ui.h"
#include "ui/words.h"

#define W DISPLAY_W
#define H DISPLAY_H
#define SIDE (BSI_PORTRAIT ? W : H)
#define CAPTION (H - 52)

static uint8_t s_hud;
static uint32_t s_track, s_entered, s_progress;

static void artwork(int x, int y, int size)
{
    g_cover_draw.x = (int16_t)x;
    g_cover_draw.y = (int16_t)y;
    g_cover_draw.s = (int16_t)size;
    g_cover_draw.tint = 0;
    g_cover_draw.hi = (uint8_t)((g_np.cover & 2) != 0);
    display_custom(x, y, x + size - 1, y + size - 1, scaled_cover_band, 0, 1);
}

/* Outside the square use a dim, enlarged crop of the thumbnail. */
static void backdrop(const display_band_t *d)
{
    for (int y = d->ya; y <= d->yb; y++) {
        uint16_t *row = d->band + (y - d->band_y) * W;
        int qy = cover_coord(y + (320-H)/2, 56, 320);
        const uint16_t *top = g_np_cover + (qy >> 5) * 56;
        const uint16_t *bottom = g_np_cover + ((qy + 31) >> 5) * 56;
        for (int x = d->cx0; x <= d->cx1; x++) {
            int qx = cover_coord(x + (320-W)/2, 56, 320);
            uint16_t pixel = cover_bilinear(top, bottom, qx, qy);
            row[x] = cover_mix(0x0842, pixel, d->arg);
        }
    }
}

static void shade(const display_band_t *d)
{
    for (int y = d->ya; y <= d->yb; y++) {
        int alpha = (int)d->arg * (y - CAPTION + 10);
        if (alpha > (int)d->arg * 24) alpha = (int)d->arg * 24;
        uint16_t *row = d->band + (y - d->band_y) * W;
        for (int x = d->cx0; x <= d->cx1; x++) row[x] = cover_mix(row[x], 0, (unsigned)alpha / 5);
    }
}

static void caption(int opacity, int overlay)
{
    if (!opacity) return;
    if (overlay)
        display_custom(0, CAPTION-10, W-1, H-1, shade, (uint32_t)opacity, 0);
    int shift = (5 - opacity)*3;
    uint16_t c = cover_mix(0, 0xffff, (unsigned)opacity*6);
    uint16_t a = cover_mix(0, T->accent, (unsigned)opacity*6);
    ui_icon(g_np.paused ? ICON_PAUSE : ICON_PLAY, 10, CAPTION+12+shift, a);
    ui_text(&font_m13, 31, CAPTION+20+shift, W-40, 0, g_np.title, c, CAPTION, H-1);
    ui_text(&font_b13, 31, CAPTION+36+shift, W-40, 0, g_np.artist, a, CAPTION, H-1);
    if (g_np.dur) {
        unsigned pos = g_np.pos > g_np.dur ? g_np.dur : g_np.pos;
        ui_fill(10, H-8+shift, W-20, 2, cover_mix(0, c, 10));
        ui_fill(10, H-8+shift, (int)(pos * (W-20) / g_np.dur), 2, a);
    }
}

static void lock_screen(void)
{
    const theme_t *t = T;
    const power_battery_t *b = power_battery();
    char clock[16], battery[10];
    int size = BSI_PORTRAIT ? 134 : 126;
    int x = BSI_PORTRAIT ? 18 : 15, y = BSI_PORTRAIT ? 75 : 22;
    int tx = BSI_PORTRAIT ? 6 : 148, tw = W-tx-6;
    wallclock_text(clock, sizeof clock);
    if (!clock[0]) {
        uint32_t sec;
        if (wallclock_now(&sec) == 0)
            snprintf(clock, sizeof clock, "%02u:%02u", (unsigned)(sec / 3600 % 24), (unsigned)(sec / 60 % 60));
    }
    snprintf(battery, sizeof battery, "%u%%", (unsigned)(b->pct10 / 10u));
    ui_fill(0, 0, W, H, 0x0842);
    if (g_np.cover & 1) display_custom(0, 0, W-1, H-1, backdrop, 5, 1);
    ui_frame_rect(x-2, y-2, size+4, size+4, t->accent);
    if (g_np.cover) artwork(x, y, size);
    else {
        ui_fill(x, y, size, size, t->surface);
        ui_text(&font_d28, x, y+size/2+10, size, 1, "BSI", t->accent, y, y+size-1);
    }
    ui_icon(ICON_LOCK, tx+6, 10, t->accent);
    if (b->vbus) ui_icon(ICON_CHARGE, tx+tw-62, 10, t->accent);
    ui_text(&font_m13, tx, 21, tw-7, 2, battery, b->mv && !b->vbus && b->pct10 <= 150 ? 0xfb6d : 0xffff, 0, H-1);
    ui_text(&font_d28, tx, BSI_PORTRAIT ? 58 : 60, tw, 1, clock[0] ? clock : "--:--", 0xffff, 0, H-1);
    ui_text(&font_m13, tx, BSI_PORTRAIT ? 239 : 89, tw, 1,
            g_np.title[0] ? g_np.title : ui_words.nothing_playing, 0xffff, 0, H-1);
    ui_text(&font_b13, tx, BSI_PORTRAIT ? 259 : 109, tw, 1, g_np.artist, t->accent, 0, H-1);
    ui_fill(tx+tw/2-14, H-42, 28, 1, t->accent);
    ui_text(&font_s8, tx, H-19, tw, 1, "VOL+  >  VOL-  >  MENU", 0xffff, 0, H-1);
}

static int opacity(uint32_t now)
{
    uint32_t idle = power_key_idle_ms(), elapsed = now - s_entered;
    if (elapsed < idle) idle = elapsed;
    return idle < 2000 ? 5 : idle >= 2400 ? 0 : (int)(2400 - idle + 79) / 80;
}

void stage_draw(int mode)
{
    if (mode == NPV_LOCK) {
        lock_screen();
        return;
    }
    if (mode < NPV_FULL) {
        viz_draw(mode);
        return;
    }
    uint32_t now = time_ms();
    if (s_track != g_np.seq) {
        s_track = g_np.seq;
        s_entered = now;
        s_hud = 5;
    }
    if (g_np.cover) {
        if (g_np.cover & 1) {
            /* The centre is entirely covered. Save a full square of sampling. */
            if (BSI_PORTRAIT) {
                display_custom(0, 0, W-1, (H-SIDE)/2-1, backdrop, 8, 1);
                display_custom(0, (H+SIDE)/2, W-1, H-1, backdrop, 8, 1);
            } else {
                display_custom(0, 0, (W-SIDE)/2-1, H-1, backdrop, 8, 1);
                display_custom((W+SIDE)/2, 0, W-1, H-1, backdrop, 8, 1);
            }
        }
        artwork((W-SIDE)/2, (H-SIDE)/2, SIDE);
    } else {
        /* Leave a static monogram visible when the controls fade out. */
        const theme_t *t = T;
        int x = (W-96)/2, y = (H-96)/2;
        ui_fill(0, 0, W, H, t->background);
        ui_fill(x, y, 96, 96, t->surface);
        ui_frame_rect(x, y, 96, 96, t->accent);
        ui_text(&font_d28, x, y+58, 96, 1, g_np.init[0] ? g_np.init : "BSI", t->text, y, y+95);
    }
    if (g_np.band) np_controls();
    else caption(s_hud, g_np.cover);
}

void stage_tick(int mode)
{
    if (mode < NPV_FULL) {
        viz_tick(mode);
        return;
    }
    uint32_t now = time_ms();
    int hud = opacity(now);
    if (s_hud != hud) {
        s_hud = (uint8_t)hud;
        ui_invalidate(0, CAPTION-10, W-1, H-1);
    }
    if (s_progress != g_np.pos && !g_np.band && hud) {
        s_progress = g_np.pos;
        ui_invalidate(0, H-9, W-1, H-1);
    }
}
