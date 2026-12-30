/*
 * idle.c -- the idle screen (the user's design, 2026-12-01): a clock face shown while nothing is playing,
 * when the player starts or wakes, and on BACK from Home; any key opens Home (ui/nav.c g_idle). Drawn from
 * the layout's [idle] section (ui/layout_text.c's built-ins, GILB/LAYOUTS/<name>.txt), whose fields are the
 * time, the date, the battery and the last song. In the viz overlay (firmware_ap.ld, by this file's name),
 * beside the clock's own code (services/clock_set.c); called through startup/ap_ovl.c ap_idle_draw, which
 * has the section parsed before this overlay takes the window.
 */
#include "ui/words.h"
#include "services/config.h"
#include <stdint.h>
#include <stdio.h>
#include <string.h>

#include "drivers/display.h"
#include "drivers/bt_jieli.h"
#include "services/fs.h"
#include "services/log.h"
#include "services/power.h"
#include "services/wallclock.h"
#include "theme/theme.h"
#include "ui/frame.h"
#include "ui/layout.h"
#include "ui/bsi_media.h"
#include "ui/cover_scale.h"
#include "ui/np_extra.h"
#include "ui/ui.h"
#include "ui/seg.h"

static const char *const k_days[] = { ui_words.sunday, ui_words.monday, ui_words.tuesday, ui_words.wednesday, ui_words.thursday, ui_words.friday, ui_words.saturday };
static const char *const k_months[] = { ui_words.january, ui_words.february, ui_words.march, ui_words.april, ui_words.may, ui_words.june, ui_words.july, ui_words.august, ui_words.september, ui_words.october, ui_words.november, ui_words.december };
static const uint8_t k_mdays[12] = { 31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31 };

static int leap(int y)
{
    return y % 4 == 0 && (y % 100 || y % 400 == 0);
}

/* "Tuesday 2 December" from the wall clock (seconds since 2000-01-01, a Saturday), "" while unknown. */
static void date_text(char *b, int cap)
{
    uint32_t s, d;
    int y = 2000, m = 0;
    const char *wd;

    b[0] = 0;
    if (wallclock_now(&s) < 0)
        return;
    d = s / 86400u;
    wd = k_days[(d + 6u) % 7u];
    while (d >= (leap(y) ? 366u : 365u))
        d -= leap(y++) ? 366u : 365u;
    while (m < 11 && d >= (uint32_t)(k_mdays[m] + (m == 1 && leap(y))))
        d -= (uint32_t)(k_mdays[m] + (m == 1 && leap(y))), m++;
    snprintf(b, (unsigned)cap, "%s %u %s", wd, (unsigned)d + 1u, k_months[m]);
}

static const char *idle_words(const lay_el_t *e, char *b, int cap)
{
    b[0] = 0;
    switch (e->field) {
    case LF_CLOCK:
        wallclock_text(b, (unsigned long)cap);
        break;
    case LF_DATE:
        date_text(b, cap);
        break;
    case LF_BATTERY: {
        unsigned p = power_battery()->pct10 / 10u;

        snprintf(b, (unsigned)cap, "%u%%", p > 100u ? 100u : p);
        break;
    }
    case LF_SONG:                      /* (the last song this session; the pixel font has no middle dot) */
        if (g_np.title[0])
            snprintf(b, (unsigned)cap, g_np.artist[0] ? (e->font == LFN_PX ? "%s - %s" : "%s \xC2\xB7 %s") : "%s",
                     g_np.title, g_np.artist);
        break;
    case LF_ELAPSED:
        if (g_np.title[0])
            snprintf(b, (unsigned)cap, "%u:%02u", (unsigned)(g_np.pos / 60u), (unsigned)(g_np.pos % 60u));
        break;
    case LF_TITLE:
        if (g_np.title[0] || strcmp(T->name, THEME_GOTHIC))
            return g_np.title;
        return BSI_PORTRAIT && g_cfg.russian ? "Нет треков" : ui_words.no_recent_tracks;
    case LF_ARTIST: return g_np.artist;
    }
    return b;
}

enum { RECENT_SIZE = BSI_RECENT_SIZE };

static void recent_cover_band(const display_band_t *b)
{
    for (int y = b->ya; y <= b->yb; y++) {
        uint16_t *d = b->band + (y - b->band_y) * DISPLAY_W;
        for (int x = b->cx0; x <= b->cx1; x++) {
            uint16_t p = cover_thumbnail(g_np_cover, x - b->x0, y - b->y0, RECENT_SIZE);
            d[x] = (g_bsi_style.flags & BSI_COLOR_RECENT) ? p : display_gray(p);
        }
    }
}

/* ---- the bundle's photo behind it: GILB/PHOTOS/<the theme's name>.RGB, the splash's format (np_extra.h:
 * 320 x 170 RGB565, rows top down, no header), already faded by GILB's Land. Read from the file as each
 * band is drawn, only the band's columns: no picture in RAM, no file left open. */
static void photo_path(char *p, int cap)
{
    snprintf(p, (unsigned)cap, "/Internal/GILB/PHOTOS/%s.RGB", T->name);
}

static void photo_band(const display_band_t *b)
{
    char p[64];
    fs_file_t *f;
    long n = (long)(b->cx1 - b->cx0 + 1) * 2;

    photo_path(p, sizeof p);
    f = fs_open_read(p);
    for (int y = b->ya; y <= b->yb; y++) {
        uint16_t *row = b->band + (y - b->band_y) * DISPLAY_W + b->cx0;

        if (!f || fs_seek(f, ((long)(y - b->y0) * PANEL_WIDTH + b->cx0 + (BSI_PORTRAIT ? 75 : 0)) * 2) < 0 || fs_read(f, row, (unsigned long)n) != n)
            for (int x = 0; x < n / 2; x++)
                row[x] = T->background;
    }
    if (f)
        fs_close(f);
}

void idle_draw(void)
{
    const theme_t *t = T;
    unsigned p = power_battery()->pct10 / 10u;
    lay_ctx_t x = { idle_words, p > 100u ? 100 : (int)p, 0, 100, g_np.title[0] ? ICON_NOTE : NO_ICON, t->text_dim,
                    t->text, DISPLAY_H - 1 };
    char path[64];
    fs_file_t *f;
    long size = -1;
    static long s_logged = -2;            /* (what the log said last: a line only when it changes) */
    int gothic = !strcmp(t->name, THEME_GOTHIC);

    if (gothic && !(g_bsi_style.flags & BSI_PHOTO) && bsi_media_draw(BSI_HOME, bsi_media_frame(BSI_HOME), 0, 0))
        goto layout;
    photo_path(path, sizeof path);
    if ((f = fs_open_read(path))) {       /* (the band op stays queued until the flush: ui/nav.c draws
                                             nothing else after the idle screen, so this overlay stays in) */
        size = fs_file_size(f);
        if (size == (long)SPLASH_BYTES)
            display_custom(0, BSI_PORTRAIT ? 75 : 0, DISPLAY_W - 1, BSI_PORTRAIT ? 244 : 169, photo_band, 0, 1);
        fs_close(f);
    }
    if (gothic && size != (long)SPLASH_BYTES && (g_bsi_style.flags & BSI_PHOTO)) {
        g_bsi_style.flags &= ~BSI_PHOTO;
        bsi_media_draw(BSI_HOME, bsi_media_frame(BSI_HOME), 0, 0);
    }
    if (size != s_logged) {               /* (Nya's 512 MB player, 2026-12-02: no photo, and no way to tell why) */
        s_logged = size;
        if (size < 0)
            log_printf("idle: no photo %s", path);
        else
            log_printf("idle: photo %s, %ld B%s", path, size, size == (long)SPLASH_BYTES ? "" : " (not 108800: not shown)");
    }
layout:
    lay_screen_draw(LS_IDLE, &x, 0);
    if (gothic) {
        const power_battery_t *battery = power_battery();

        if (bt_state() == BT_CONNECTED)
            ui_icon(ICON_BT, BSI_PORTRAIT ? 8 : 205, 8, t->accent);
        if (battery->vbus && !battery->full)
            ui_icon(ICON_CHARGE, BSI_PORTRAIT ? 25 : 222, 8, t->accent);
        if (g_np.title[0] && !(g_bsi_style.flags & BSI_NO_RECENT)) {
            int rx = BSI_PORTRAIT ? 11 : g_bsi_style.x, ry = BSI_PORTRAIT ? 252 : g_bsi_style.y;
            if (BSI_PORTRAIT && g_lscr_id == LS_IDLE)
                for (int i = 0; i < g_lscr_n; i++)
                    if (g_lscr[i].kind == LK_RECENT)
                        rx = g_lscr[i].x, ry = g_lscr[i].y;
            if (g_np.cover & 1)
                display_custom(rx, ry, rx + RECENT_SIZE - 1, ry + RECENT_SIZE - 1,
                               recent_cover_band, 0, 1);
            else
                ui_icon(ICON_NOTE, rx + 10, ry + 10, t->accent);
        }
    }
    {                                     /* its seven-segment texts (Ghost's clock), the unlit ones in surface */
        int n;
        const lay_el_t *els = lay_screen_els(LS_IDLE, &n);

        for (int i = 0; i < n; i++)
            if (els[i].kind == LK_TEXT && els[i].font == LFN_SEG)
                seg_draw(els[i].x, els[i].y, SEG_W(&els[i]), SEG_H(&els[i]), SEG_T(&els[i]),
                         idle_words(&els[i], path, sizeof path), lay_color(els[i].color, t->text), t->surface);
    }
}
