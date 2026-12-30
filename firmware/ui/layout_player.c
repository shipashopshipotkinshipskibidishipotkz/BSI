/* Render the parsed Now Playing layout in the same window as the other
 * player views. USB-C headphones can keep the modes window indefinitely. */
#include "ui/words.h"
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "ui.h"
#include "cover_render.h"
#include "bsi_media.h"
#include "frame.h"
#include "layout.h"
#include "np_extra.h"
#include "seg.h"
#include "drivers/display.h"
#include "drivers/text.h"
#include "services/config.h"
#include "services/fs.h"
#include "services/queue.h"
#include "theme/theme.h"

#define BAND_Y (BSI_PORTRAIT ? 270 : 138)                       /* (ui/screens.c's: the volume and seek bands' rows) */
#define MINUS "\xE2\x88\x92"

#define role lay_color

/* ---- the drawing ------------------------------------------------------------------------------- */

static const uint16_t k_hues[8] = {     /* the monogram tile's hues (ui/screens.c's) */
    0x7A7A, 0x2C70, 0xC287, 0x3B78, 0xAA2B, 0x5C65, 0xB3C3, 0x4AF5
};


static void fmt_t(char *o, int cap, uint32_t s)
{
    if (s >= 3600u)
        snprintf(o, (unsigned)cap, "%u:%02u:%02u", (unsigned)(s / 3600u), (unsigned)(s / 60u % 60u), (unsigned)(s % 60u));
    else
        snprintf(o, (unsigned)cap, "%u:%02u", (unsigned)(s / 60u), (unsigned)(s % 60u));
}

#define N_TRACK() (g_np.seq && g_np.seq != 0xFFFFFFFFu)

/* An element's words now (into b); "" when there are none to show. */
static const char *words(const lay_el_t *e, char *b, int cap)
{
    b[0] = 0;
    switch (e->field) {
    case LF_WORDS: return g_lay_str + e->b;
    case LF_TITLE: return g_np.title;
    case LF_ARTIST: return g_np.artist;
    case LF_ALBUM: return g_np.album;
    case LF_CODEC: return g_np.codec;
    case LF_FORMAT: return g_np.fmt;
    case LF_FACTS: return g_np.facts;
    case LF_YEAR: {
        unsigned y = N_TRACK() ? ap_layout_year() : 0u;

        if (y)
            snprintf(b, (unsigned)cap, "%u", y);
        return b;
    }
    case LF_QUEUE:
        if (queue_count() > 0 && N_TRACK())
            snprintf(b, (unsigned)cap, ui_words.d_of_d, queue_pos() + 1, queue_count());
        return b;
    case LF_ELAPSED:
        fmt_t(b, cap, g_np.pos);
        return b;
    case LF_TOTAL:
        if (g_np.dur)
            fmt_t(b, cap, g_np.dur);
        return b;
    case LF_REMAIN:
        if (g_np.dur) {                  /* (the pixel font has no U+2212: its "-") */
            int m = e->font == 5 ? 1 : 3;

            memcpy(b, e->font == 5 ? "-" : MINUS, (size_t)m);
            fmt_t(b + m, cap - m, g_np.dur > g_np.pos ? g_np.dur - g_np.pos : 0);
        }
        return b;
    case LF_KBPS: {
        unsigned kb = (unsigned)atoi(g_np.facts);   /* ("1411 KBPS · 41.6 MB": np_load) */
        const char *c = g_np.codec;

        if (kb && strchr(g_np.facts, 'K')) {        /* (lossless and Vorbis/Opus are variable by nature) */
            int vbr = !strcmp(c, "FLAC") || !strcmp(c, "ALAC") || !strcmp(c, "APE") || !strcmp(c, "WV") ||
                      !strcmp(c, "OGG") || !strcmp(c, "OPUS");

            snprintf(b, (unsigned)cap, vbr ? "%u kbps vbr" : "%u kbps", kb);
        }
        return b;
    }
    case LF_NEXT:
        if (g_np.next[0])
            snprintf(b, (unsigned)cap, ui_words.next_s, g_np.next);
        return b;
    }
    return b;
}

static int s_grow, s_badge_x;

/* Cache advances, not glyphs. Restrict each band to visible clusters so
 * offscreen characters don't evict the visible ones from the font cache. */
static int scroll_text(const lay_el_t *e, const font_t *f, const char *s, int y, uint16_t color)
{
    static uint8_t title[sizeof g_np.title], artist[sizeof g_np.artist], album[sizeof g_np.album];
    static uint8_t *const steps[] = { title, artist, album };
    unsigned i = e->field - LF_TITLE;
    np_scroll_t *r;
    int start = 0, end = 0, pen, x;

    if (i >= 3 || !g_cfg.scroll_motion || !N_TRACK() || e->w <= 0 || strcmp(T->name, THEME_GOTHIC))
        return 0;
    r = &g_scroll[i];
    if (!r->width) {
        int w = text_advances(f, s, steps[i], i == 0 ? sizeof title : sizeof artist);

        r->width = e->w;
        r->x = e->x;
        r->y0 = y - text_ink_up(f) - 1;
        r->y1 = y + text_ink_down(f) + 1;
        if (w > e->w) {
            r->limit = w - e->w;
            r->direction = 1;
            r->hold = 25;
        }
    }
    if (!r->direction || r->x != e->x || r->width != e->w)
        return 0;
    x = pen = -r->offset;
    while (s[end] && pen < e->w + 8) {
        pen += steps[i][end++];
        if (pen < -8 && steps[i][end - 1]) {
            start = end;
            x = pen;
        }
    }
    display_text(f, e->x, r->y0, e->x + e->w - 1, r->y1, e->x + x, y, s + start, end - start, color);
    return 1;
}

static void draw_text(const lay_el_t *e)
{
    char b[110], line[100];
    const char *s = words(e, b, sizeof b);
    const font_t *f = lay_font(e->font, e->flags & LG_ALT ? LFN_T17 + 1 : 0, s);
    uint16_t c = role(e->color, T->text);
    int y = e->y + (e->flags & LG_FLOW ? s_grow : 0), al = e->flags & LG_ALIGN;

    if (!s[0])
        return;
    if (e->font == LFN_SEG) {            /* seven segments, the unlit ones in track= (surface) */
        seg_draw(e->x, y, SEG_W(e), SEG_H(e), SEG_T(e), s, c, role(e->color2, T->surface));
        return;
    }
    if (e->flags & LG_WRAP) {
        text_line_t ln[2];
        int n = text_wrap(f, s, -1, e->w, 2, ln);

        if (n == 2) {
            s_grow = e->b;
            for (int i = 0; i < 2; i++) {
                int len = ln[i].len < (int)sizeof line - 1 ? ln[i].len : (int)sizeof line - 1, yb = y - e->a + text_line_h(f) * i;

                memcpy(line, s + ln[i].off, (size_t)len);
                line[len] = 0;
                ui_text(f, e->x, yb, e->w, al, line, c, yb - text_ink_up(f) - 1, yb + text_ink_down(f) + 1);
            }
            return;
        }
    }
    if (!scroll_text(e, f, s, y, c))
        ui_text(f, e->x, y, e->w, al, s, c, y - text_ink_up(f) - 1, y + text_ink_down(f) + 1);
}

static void draw_cover(const lay_el_t *e)
{
    const theme_t *t = T;
    int s = e->w;

    int custom = s == BSI_CHARACTER_SIZE && bsi_show_character(g_np.cover) &&
                 !strcmp(t->name, THEME_GOTHIC) &&
                 bsi_media_draw(BSI_CHARACTER, bsi_media_frame(BSI_CHARACTER), e->x, e->y);

    if (!custom && g_np.cover) {
        g_cover_draw.x = e->x;
        g_cover_draw.y = e->y;
        g_cover_draw.s = (int16_t)s;
        g_cover_draw.tint = (uint8_t)(e->flags & LG_TINT ? 1 : 0);
        g_cover_draw.hi = (uint8_t)((g_np.cover & 2) && (s > 56 || !(g_np.cover & 1)));   /* (56 and under: the 56 x 56) */
        for (int i = 0; g_cover_draw.tint && i < 32; i++)
            g_cover_draw.pal[i] = ui_mix(t->text, t->background, e->flags & LG_ALT ? 251 - i * 8 : i * 8 + 4);
        display_custom(e->x, e->y, e->x + s - 1, e->y + s - 1, scaled_cover_band, 0, 1);
    } else if (!custom) {
        uint16_t fg = 0xFFFF;

        if (e->flags & LG_SOLID) {
            ui_fill(e->x, e->y, s, s, role(e->color, t->text));
            fg = t->background;
        } else {
            uint16_t h = k_hues[g_np.hue & 7], dark = ui_mix(h, 0, 90);

            for (int k = 0; k < 4; k++)
                ui_fill(e->x, e->y + k * (s / 4), s, k == 3 ? s - 3 * (s / 4) : s / 4, ui_mix(h, dark, k * 85));
        }
        ui_text(&font_d28, e->x, e->y + s / 2 + 10, s, 1,
                g_np.init[0] ? g_np.init : "BSI", fg, e->y, e->y + s - 1);
    }
    if ((e->flags & LG_PAUSE) && g_np.paused) {
        ui_fill(e->x + s - 22, e->y + s - 22, 18, 18, ui_mix(t->background, 0, 77));
        ui_icon(ICON_PAUSE, e->x + s - 19, e->y + s - 19, 0xFFFF);
    }
}

int player_get_volume(void);              /* (player/player_audio.c: the volume in dB) */

static void draw_bar(const lay_el_t *e)
{
    const theme_t *t = T;
    int w = e->w, fill;

    if (e->field == LF_VOLUME) {
        int db = player_get_volume();

        fill = (db + 60) * w / 60;
    } else {
        fill = g_np.dur ? (int)((uint32_t)w * (g_np.pos < g_np.dur ? g_np.pos : g_np.dur) / g_np.dur) : 0;
    }
    fill = fill < 0 ? 0 : fill > w ? w : fill;
    if (e->flags & LG_STEPS) {           /* steps: cells of 6 px, 2 apart, lit up to the fill */
        for (int x = 0; x + 6 <= w; x += 8)
            ui_fill(e->x + x, e->y, 6, e->h, x < fill ? role(e->color, t->bar_fill) : role(e->color2, t->surface));
        return;
    }
    if (e->flags & LG_ALT) {             /* outline: a frame, the fill inside it */
        ui_frame_rect(e->x, e->y, w, e->h, role(e->color2, t->text));
        if (fill > 2)
            ui_fill(e->x + 2, e->y + 2, (fill < w - 2 ? fill : w - 2) - 2, e->h - 4, role(e->color, t->bar_fill));
    } else {                             /* line: the track, its fill, the head */
        ui_fill(e->x, e->y, w, e->h, role(e->color2, t->bar_track));
        ui_fill(e->x, e->y, fill, e->h, role(e->color, t->bar_fill));
        if (e->field == LF_PROGRESS)
            ui_fill(e->x + fill - 1, e->y - 2, 2, e->h + 4, t->text);
    }
}

static void draw_badge(const lay_el_t *e)
{
    const theme_t *t = T;
    char b[24];
    const char *s = words(e, b, sizeof b);
    int x = e->x < 0 ? s_badge_x : e->x, y = e->y, w, hi = e->color2 == 0xFE && g_np.hires;
    uint16_t bg, fg;

    if (!s[0])
        return;
    w = text_width(&font_s8, s, -1) + 6;
    if (e->flags & LG_ALT) {             /* outline */
        bg = hi ? t->hires : role(e->color, t->badge_bg);
        fg = hi ? t->hires : t->text_dim;
        ui_frame_rect(x, y, w, 11, bg);
    } else {
        bg = hi ? t->hires : role(e->color, t->badge_bg);
        fg = hi ? 0 : t->badge_text;
        ui_fill(x + 1, y, w - 2, 11, bg);
        ui_fill(x, y + 1, 1, 9, bg);
        ui_fill(x + w - 1, y + 1, 1, 9, bg);
    }
    ui_text(&font_s8, x + 3, y + 9, w - 6, 0, s, fg, y, y + 10);
    s_badge_x = x + w + 4;
}

/* mode 0: the whole cover view; 1: but the band's rows (the volume or seek band has them); 2: the band's
 * rows alone, on what is there (a view's band: ui/screens.c np_draw) */
int lay_np(int mode)
{
    int starting = g_np.seq == 0xFFFFFFFFu;

    s_grow = 0;
    s_badge_x = 0;
    if (mode < 2)
        ui_fill(0, BODY_Y, DISPLAY_W, (mode ? BAND_Y : DISPLAY_H) - BODY_Y, T->background);
    for (int i = 0; i < g_lay_n; i++) {
        const lay_el_t *e = &g_lay[i];

        if (mode && (mode == 2) != (e->y >= BAND_Y))
            continue;
        if (starting && e->kind != LK_BOX && e->kind != LK_FRAME && e->kind != LK_COVER &&
            !(e->kind == LK_TEXT && e->field == LF_TITLE))
            continue;                    /* (starting: the name and the tile only) */
        switch (e->kind) {
        case LK_TEXT: draw_text(e); break;
        case LK_COVER: draw_cover(e); break;
        case LK_BOX: (e->flags & LG_DOTS ? ui_dots : ui_fill)(e->x, e->y, e->w, e->h, role(e->color, T->text)); break;
        case LK_FRAME: ui_frame_rect(e->x, e->y, e->w, e->h, role(e->color, T->text)); break;
        case LK_BAR: if (!starting) draw_bar(e); break;
        case LK_BADGE: draw_badge(e); break;
        case LK_ICON: if (e->a) ui_icon(e->a - 1, e->x, e->y, role(e->color, T->text_dim)); break;
        }
    }
    return 1;
}
